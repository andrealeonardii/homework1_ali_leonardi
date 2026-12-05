import logging
import os
import threading
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from time import monotonic
from typing import Literal
from uuid import UUID

import grpc
import httpx
from fastapi import FastAPI, Response
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert

import portfolio_pb2 as pb
from portfolio_pb2_grpc import PortfolioServiceStub
from app.db import Order, OrderDeadlineExceeded, controls, engine, initialize_database, order_transaction, transaction
from common.local import check_user, error, symbol_code, user_deleted

CALL_TIMEOUT = float(os.environ.get("ORDER_CALL_TIMEOUT_SECONDS", "1"))
ORDER_TIMEOUT = float(os.environ.get("ORDER_TIMEOUT_SECONDS", "5"))
PENDING_POLL = float(os.environ.get("PENDING_ORDER_POLL_SECONDS", "5"))
FINAL = {"EXECUTED", "REJECTED", "FAILED"}
LOG = logging.getLogger("uvicorn.error")


class OrderInput(BaseModel):
    order_id: UUID
    user_id: UUID
    symbol: str
    side: Literal["BUY", "SELL"]
    quantity: int = Field(gt=0, le=2**63 - 1, strict=True)

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value):
        return symbol_code(value)


class OrderInfo(OrderInput):
    status: Literal["IN_PROGRESS", "PENDING", "COMMITTING", "RECOVERING", "EXECUTED", "REJECTED", "FAILED"]
    price: Decimal | None
    price_date: date | None
    pending_price_date: date | None
    reason: str | None


class WriteBlocked(Exception):
    pass


def lookup(order_id, deadline):
    with order_transaction(deadline) as session:
        return session.get(Order, order_id)


def insert_order(data, deadline):
    with order_transaction(deadline) as session:
        if user_deleted(session, controls, data.user_id):
            raise WriteBlocked
        created = session.scalar(
            insert(Order).values(**data.model_dump(), status="IN_PROGRESS", received_at=datetime.now(UTC))
            .on_conflict_do_nothing(index_elements=[Order.order_id])
            .returning(Order.order_id)
        ) is not None
        return session.get(Order, data.order_id), created


def change_order(order, deadline, apply_change):
    with order_transaction(deadline) as session:
        if user_deleted(session, controls, order.user_id):
            raise WriteBlocked
        current = session.get(Order, order.order_id, with_for_update=True)
        if current is None:
            raise WriteBlocked
        if current.status not in FINAL:
            apply_change(current)
        return current


def store_quote(current, price, price_date):
    if current.price is not None:
        return
    if current.pending_price_date is not None and (
        price_date is None or price_date < current.pending_price_date
    ):
        return
    if price is not None:
        current.price, current.price_date = price, price_date
        current.pending_price_date = None
        current.status, current.reason = "IN_PROGRESS", None
    elif price_date is not None:
        current.pending_price_date = price_date
        current.status, current.reason = "PENDING", "PRICE_PENDING"
    else:
        current.pending_price_date = None
        current.status, current.reason = "REJECTED", "NO_PRICE"


def store_outcome(current, status, reason=None):
    current.status, current.reason = status, reason


def reject_unpriced_sale(current, reason):
    if current.price is None and current.status in ("IN_PROGRESS", "PENDING"):
        current.pending_price_date = None
        store_outcome(current, "REJECTED", reason)


def time_left(deadline):
    return max(0, min(CALL_TIMEOUT, deadline - monotonic()))


def sale_rejection(order, deadline):
    if order.side != "SELL" or order.status not in ("IN_PROGRESS", "PENDING"):
        return None
    timeout = time_left(deadline)
    if not timeout:
        raise httpx.TimeoutException("Order time budget exhausted")
    reply = app.state.wallets.get(f"/portfolios/{order.user_id}", timeout=timeout)
    if reply.status_code == 404 and reply.json().get("reason") == "PORTFOLIO_NOT_FOUND":
        return "PORTFOLIO_NOT_FOUND"
    reply.raise_for_status()
    positions = reply.json()["positions"]
    if not isinstance(positions, dict):
        raise ValueError("Invalid portfolio positions")
    quantity = positions.get(order.symbol, 0)
    if type(quantity) is not int or quantity < 0:
        raise ValueError("Invalid portfolio quantity")
    return "INSUFFICIENT_QUANTITY" if quantity < order.quantity else None


def quote(order, deadline):
    timeout = time_left(deadline)
    if not timeout:
        raise httpx.TimeoutException("Order time budget exhausted")
    params = {"for_order": "true"}
    if order.received_at is not None:
        params["received_at"] = order.received_at.isoformat()
    pending_price_date = order.pending_price_date
    if pending_price_date is not None:
        params["price_date"] = pending_price_date.isoformat()
    reply = app.state.market.get(f"/quotes/{order.symbol}/latest", params=params, timeout=timeout)
    if reply.status_code == 404 and reply.json().get("reason") == "NO_PRICE":
        return None, None
    reply.raise_for_status()
    payload = reply.json()
    price_date = date.fromisoformat(payload["price_date"])
    if pending_price_date is not None and price_date < pending_price_date:
        raise ValueError("Quote returned for a session before the order's pending date")
    if reply.status_code == 202:
        return None, price_date
    price = Decimal(payload["close"])
    if not price.is_finite() or price <= 0:
        raise ValueError("Invalid market price")
    return price, price_date


def grpc_request(order):
    return pb.ApplyOrderRequest(
        order_id=str(order.order_id), user_id=str(order.user_id), symbol=order.symbol,
        side=pb.Side.Value(order.side), quantity=order.quantity,
        price=format(order.price, "f"), price_date=order.price_date.isoformat(),
    )


def call_portfolio(rpc, order, deadline):
    timeout = time_left(deadline)
    if not timeout:
        return None
    try:
        return rpc(grpc_request(order), timeout=timeout)
    except grpc.RpcError as exc:
        code = exc.code()
        if code in (grpc.StatusCode.INVALID_ARGUMENT, grpc.StatusCode.ALREADY_EXISTS, grpc.StatusCode.NOT_FOUND):
            return error(502, "PORTFOLIO_CONTRACT_ERROR")
        if code == grpc.StatusCode.FAILED_PRECONDITION:
            raise WriteBlocked
        LOG.warning("Order %s: portfolio returned %s", order.order_id, code)
        return None


def save_portfolio_result(order, result):
    if result.order_id != str(order.order_id):
        return error(502, "PORTFOLIO_CONTRACT_ERROR")
    if result.status == pb.EXECUTED:
        store_outcome(order, "EXECUTED")
    elif result.status == pb.REJECTED and result.reason in (
        pb.INSUFFICIENT_CASH, pb.INSUFFICIENT_QUANTITY, pb.PORTFOLIO_NOT_FOUND
    ):
        store_outcome(order, "REJECTED", pb.Reason.Name(result.reason))
    else:
        return error(502, "PORTFOLIO_CONTRACT_ERROR")
    return order


def decide_order(order, deadline):
    # Serialize the preparation and the decision for one UUID, including concurrent HTTP requests.
    with order_transaction(deadline) as session:
        current = session.get(Order, order.order_id, with_for_update=True)
        if current is None:
            raise WriteBlocked
        if current.status not in ("IN_PROGRESS", "RECOVERING") or not time_left(deadline):
            return current
        for _ in range(2):
            result = call_portfolio(app.state.portfolio.PrepareOrder, current, deadline)
            if isinstance(result, JSONResponse):
                return result
            if result is not None:
                if result.order_id == str(current.order_id) and result.status == pb.PREPARED:
                    store_outcome(current, "COMMITTING")
                    return current
                # Orders written by the previous version may already have a cached outcome.
                if current.status == "RECOVERING":
                    return save_portfolio_result(current, result)
                return error(502, "PORTFOLIO_CONTRACT_ERROR")
        if current.status == "IN_PROGRESS":
            store_outcome(current, "FAILED", "PORTFOLIO_NO_RESPONSE")
        return current


def confirm_order(order, deadline):
    result = call_portfolio(app.state.portfolio.ApplyOrder, order, deadline)
    if result is None or isinstance(result, JSONResponse):
        return order if result is None else result
    with order_transaction(deadline) as session:
        if user_deleted(session, controls, order.user_id):
            raise WriteBlocked
        current = session.get(Order, order.order_id, with_for_update=True)
        if current is None:
            raise WriteBlocked
        return save_portfolio_result(current, result) if current.status == "COMMITTING" else current


def process_order(order, deadline):
    if order.status in FINAL:
        return order
    if order.price is None:
        try:
            rejection = sale_rejection(order, deadline)
            if rejection is None:
                price, price_date = quote(order, deadline)
        except (httpx.HTTPError, KeyError, TypeError, ValueError, InvalidOperation):
            LOG.warning("Order %s: position or quote unavailable", order.order_id)
            return error(503, "DEPENDENCY_UNAVAILABLE")
        if rejection is not None:
            order = change_order(order, deadline, lambda current: reject_unpriced_sale(current, rejection))
        else:
            order = change_order(order, deadline, lambda current: store_quote(current, price, price_date))
    if order.status in FINAL or order.price is None:
        return order
    decision = decide_order(order, deadline) if order.status in ("IN_PROGRESS", "RECOVERING") else order
    if isinstance(decision, JSONResponse) or decision.status != "COMMITTING":
        return decision
    return confirm_order(decision, deadline)


def resume(stop, status):
    with transaction() as session:
        ids = list(session.scalars(select(Order.order_id).where(Order.status == status)))
    for order_id in ids:
        if stop.is_set():
            return
        deadline = monotonic() + ORDER_TIMEOUT
        try:
            order = lookup(order_id, deadline)
            if order is not None and order.status == status:
                process_order(order, deadline)
        except (WriteBlocked, OrderDeadlineExceeded):
            continue
        except Exception:
            LOG.exception("Recovery failed for order %s", order_id)


def recover(stop):
    while not stop.is_set():
        for status in ("COMMITTING", "RECOVERING", "PENDING", "IN_PROGRESS"):
            try:
                resume(stop, status)
            except Exception:
                LOG.exception("Order recovery interrupted for %s", status)
        stop.wait(PENDING_POLL)


@asynccontextmanager
async def lifespan(app):
    initialize_database()
    with (
        httpx.Client(base_url=os.environ["USERS_URL"]) as users,
        httpx.Client(base_url=os.environ["MARKET_DATA_URL"]) as market,
        httpx.Client(base_url=os.environ.get("PORTFOLIO_URL", "http://portfolio:8002")) as wallets,
        grpc.insecure_channel(os.environ["PORTFOLIO_GRPC_TARGET"]) as channel,
    ):
        app.state.users = users
        app.state.market = market
        app.state.wallets = wallets
        app.state.portfolio = PortfolioServiceStub(channel)
        stop = threading.Event()
        recovery = threading.Thread(target=recover, args=(stop,), name="order-recovery", daemon=True)
        recovery.start()
        try:
            yield
        finally:
            stop.set()
            recovery.join(timeout=ORDER_TIMEOUT + 1)
            engine.dispose()


app = FastAPI(title="orders", lifespan=lifespan)


@app.exception_handler(WriteBlocked)
def blocked(_request, _exc):
    return error(409, "USER_WRITE_BLOCKED")


@app.exception_handler(OrderDeadlineExceeded)
def deadline_exceeded(_request, _exc):
    return error(503, "DEPENDENCY_UNAVAILABLE")


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    if any(item["type"] == "json_invalid" for item in exc.errors()):
        return error(400, "INVALID_JSON")
    return await request_validation_exception_handler(request, exc)


def info(order):
    return OrderInfo.model_validate(order, from_attributes=True)


@app.post("/orders", response_model=OrderInfo, response_model_exclude_none=True, status_code=201)
def place_order(data: OrderInput, response: Response):
    deadline = monotonic() + ORDER_TIMEOUT
    order, created = lookup(data.order_id, deadline), False
    if order is None:
        timeout = time_left(deadline)
        if not timeout:
            return error(503, "DEPENDENCY_UNAVAILABLE")
        if (failure := check_user(app.state.users, data.user_id, timeout)) is not None:
            return failure
        order, created = insert_order(data, deadline)
    if any(getattr(order, key) != value for key, value in data.model_dump().items()):
        return error(409, "ORDER_ID_CONFLICT")
    result = process_order(order, deadline)
    if isinstance(result, JSONResponse):
        LOG.info("Order %s: HTTP %s", data.order_id, result.status_code)
        return result
    response.status_code = (201 if created else 200) if result.status in FINAL else 202
    LOG.info("Order %s: %s", data.order_id, result.status)
    if response.status_code in (201, 202):
        response.headers["Location"] = f"/orders/{data.order_id}"
    return info(result)


@app.get("/orders/{order_id}", response_model=OrderInfo, response_model_exclude_none=True)
def get_order(order_id: UUID):
    order = lookup(order_id, monotonic() + ORDER_TIMEOUT)
    return info(order) if order is not None else error(404, "ORDER_NOT_FOUND")


@app.get("/users/{user_id}/orders", response_model=list[OrderInfo], response_model_exclude_none=True)
def list_orders(user_id: UUID):
    with transaction() as session:
        return [info(row) for row in session.scalars(
            select(Order).where(Order.user_id == user_id).order_by(Order.order_id)
        )]


@app.delete("/internal/users/{user_id}/orders", status_code=204)
def delete_orders(user_id: UUID):
    with transaction() as session, session.begin():
        user_deleted(session, controls, user_id)
        session.execute(update(controls).where(controls.c.user_id == user_id).values(deleted=True))
        session.execute(delete(Order).where(Order.user_id == user_id))
    return Response(status_code=204)
