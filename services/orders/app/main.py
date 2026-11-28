import logging
import os
import threading
from contextlib import asynccontextmanager
from datetime import date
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
from app.db import Base, Order, controls, engine, transaction
from common.local import check_user, error, symbol_code, user_deleted

CALL_TIMEOUT = float(os.environ.get("ORDER_CALL_TIMEOUT_SECONDS", "1"))
ORDER_TIMEOUT = float(os.environ.get("ORDER_TIMEOUT_SECONDS", "5"))
FINAL = {"EXECUTED", "REJECTED"}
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
    status: str
    price: Decimal | None
    price_date: date | None
    reason: str | None


class WriteBlocked(Exception):
    pass


def lookup(order_id):
    with transaction() as session:
        return session.get(Order, order_id)


def insert_order(data):
    with transaction() as session, session.begin():
        if user_deleted(session, controls, data.user_id):
            raise WriteBlocked
        created = session.scalar(
            insert(Order).values(**data.model_dump(), status="IN_PROGRESS")
            .on_conflict_do_nothing(index_elements=[Order.order_id])
            .returning(Order.order_id)
        ) is not None
        return session.get(Order, data.order_id), created


def change_order(order, apply_change):
    with transaction() as session, session.begin():
        if user_deleted(session, controls, order.user_id):
            raise WriteBlocked
        current = session.get(Order, order.order_id, with_for_update=True)
        if current is None:
            raise WriteBlocked
        if current.status not in FINAL:
            apply_change(current)
        return current


def store_quote(current, price, price_date):
    if current.price is None:
        if price is None:
            current.status, current.reason = "REJECTED", "NO_PRICE"
        else:
            current.price, current.price_date = price, price_date


def store_outcome(current, status, reason=None):
    current.status, current.reason = status, reason


def time_left(deadline):
    return max(0, min(CALL_TIMEOUT, deadline - monotonic()))


def quote(symbol, deadline):
    timeout = time_left(deadline)
    if not timeout:
        raise httpx.TimeoutException("Order time budget exhausted")
    reply = app.state.market.get(f"/quotes/{symbol}/latest", params={"refresh": "true"}, timeout=timeout)
    if reply.status_code == 404:
        return None, None
    reply.raise_for_status()
    payload = reply.json()
    price = Decimal(payload["close"])
    if not price.is_finite() or price <= 0:
        raise ValueError("Invalid market price")
    return price, date.fromisoformat(payload["price_date"])


def apply_remote(order, deadline):
    request = pb.ApplyOrderRequest(
        order_id=str(order.order_id), user_id=str(order.user_id), symbol=order.symbol,
        side=pb.Side.Value(order.side), quantity=order.quantity,
        price=format(order.price, "f"), price_date=order.price_date.isoformat(),
    )
    for attempt in range(2):
        timeout = time_left(deadline)
        if not timeout:
            break
        try:
            result = app.state.portfolio.ApplyOrder(request, timeout=timeout)
        except grpc.RpcError as exc:
            code = exc.code()
            if code == grpc.StatusCode.DEADLINE_EXCEEDED and attempt == 0:
                LOG.info("Order %s deadline elapsed, retrying with persisted quote", order.order_id)
                continue
            if code in (grpc.StatusCode.INVALID_ARGUMENT, grpc.StatusCode.ALREADY_EXISTS):
                return error(502, "PORTFOLIO_CONTRACT_ERROR")
            if code == grpc.StatusCode.FAILED_PRECONDITION:
                raise WriteBlocked
            LOG.warning("Order %s: portfolio returned %s", order.order_id, code)
            break
        if result.status not in (pb.EXECUTED, pb.REJECTED) or result.order_id != str(order.order_id):
            return error(502, "PORTFOLIO_CONTRACT_ERROR")
        reason = pb.Reason.Name(result.reason) if result.status == pb.REJECTED and result.reason in (
            pb.INSUFFICIENT_CASH, pb.INSUFFICIENT_QUANTITY, pb.PORTFOLIO_NOT_FOUND
        ) else None
        if result.status == pb.REJECTED and reason is None:
            return error(502, "PORTFOLIO_CONTRACT_ERROR")
        return change_order(order, lambda current: store_outcome(current, pb.Status.Name(result.status), reason))
    return change_order(order, lambda current: store_outcome(current, "UNCERTAIN"))


def process_order(order, deadline):
    if order.status in FINAL:
        return order
    if order.price is None:
        try:
            price, price_date = quote(order.symbol, deadline)
        except (httpx.HTTPError, KeyError, ValueError, InvalidOperation):
            LOG.warning("Order %s: quote unavailable", order.order_id)
            return error(503, "DEPENDENCY_UNAVAILABLE")
        order = change_order(order, lambda current: store_quote(current, price, price_date))
    if order.status in FINAL:
        return order
    order = change_order(order, lambda current: store_outcome(current, "IN_PROGRESS"))
    if order.status in FINAL:
        return order
    return apply_remote(order, deadline)


def recover(stop):
    with transaction() as session:
        ids = list(session.scalars(select(Order.order_id).where(Order.status == "IN_PROGRESS")))
    for order_id in ids:
        if stop.is_set():
            return
        order = lookup(order_id)
        if order is None or order.status != "IN_PROGRESS":
            continue
        try:
            LOG.info("Resuming order %s after startup", order_id)
            process_order(order, monotonic() + ORDER_TIMEOUT)
        except WriteBlocked:
            continue
        except Exception:
            LOG.exception("Recovery failed for order %s", order_id)


@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)
    with (
        httpx.Client(base_url=os.environ["USERS_URL"]) as users,
        httpx.Client(base_url=os.environ["MARKET_DATA_URL"]) as market,
        grpc.insecure_channel(os.environ["PORTFOLIO_GRPC_TARGET"]) as channel,
    ):
        app.state.users = users
        app.state.market = market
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
    order, created = lookup(data.order_id), False
    if order is None:
        timeout = time_left(deadline)
        if not timeout:
            return error(503, "DEPENDENCY_UNAVAILABLE")
        if (failure := check_user(app.state.users, data.user_id, timeout)) is not None:
            return failure
        order, created = insert_order(data)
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
    order = lookup(order_id)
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
