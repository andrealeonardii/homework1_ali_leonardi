from datetime import date
from decimal import Decimal, InvalidOperation
from uuid import UUID

import grpc
from sqlalchemy import Numeric, cast, literal, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

import portfolio_pb2 as pb
import portfolio_pb2_grpc as rpc
from common.local import symbol_code, user_deleted
from app.db import AppliedOrder, Portfolio, Position, controls, engine


class PortfolioService(rpc.PortfolioServiceServicer):
    def PrepareOrder(self, request, context):
        return self.process(request, context, apply=False)

    def ApplyOrder(self, request, context):
        return self.process(request, context, apply=True)

    def process(self, request, context, *, apply):
        try:
            order_id = UUID(request.order_id)
            user_id = UUID(request.user_id)
            symbol = symbol_code(request.symbol)
            price = Decimal(request.price)
            price_date = date.fromisoformat(request.price_date)
            if not price.is_finite() or price <= 0 or not -100 <= price.adjusted() <= 100:
                raise ValueError("Invalid price")
            if price_date.isoformat() != request.price_date:
                raise ValueError("Invalid price date")
            if request.side not in (pb.BUY, pb.SELL) or request.quantity <= 0:
                raise ValueError("Invalid side or quantity")
        except (InvalidOperation, ValueError):
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "Invalid order fields")

        fields = dict(user_id=user_id, symbol=symbol, side=request.side,
                      quantity=request.quantity, price=price, price_date=price_date)
        with Session(engine) as session, session.begin():
            if user_deleted(session, controls, user_id):
                context.abort(grpc.StatusCode.FAILED_PRECONDITION, "USER_WRITE_BLOCKED")
            if not apply:
                session.execute(
                    insert(AppliedOrder).values(order_id=order_id, status=pb.PREPARED, **fields)
                    .on_conflict_do_nothing(index_elements=[AppliedOrder.order_id])
                )
            order = session.get(AppliedOrder, order_id, with_for_update=True)
            if order is None:
                context.abort(grpc.StatusCode.NOT_FOUND, "ORDER_NOT_PREPARED")
            if any(getattr(order, key) != value for key, value in fields.items()):
                context.abort(grpc.StatusCode.ALREADY_EXISTS, "ORDER_ID_CONFLICT")
            if apply and order.status == pb.PREPARED:
                self.apply(session, order)
            result = pb.ApplyOrderResponse(order_id=str(order_id), status=order.status, reason=order.reason)
        return result

    @staticmethod
    def apply(session, order):
        wallet = session.scalar(
            select(Portfolio).where(Portfolio.user_id == order.user_id).with_for_update()
        )
        order.status = pb.REJECTED
        if wallet is None:
            order.reason = pb.PORTFOLIO_NOT_FOUND
            return

        position = session.get(Position, (order.user_id, order.symbol))
        quantity = int(position.quantity) if position else 0
        # Use PostgreSQL numeric arithmetic so the Decimal context cannot round a trade.
        amount = cast(literal(order.price), Numeric) * order.quantity
        change = -amount if order.side == pb.BUY else amount
        new_cash = session.scalar(
            select(Portfolio.cash + change).where(Portfolio.user_id == order.user_id)
        )
        if new_cash < 0:
            order.reason = pb.INSUFFICIENT_CASH
            return
        next_quantity = quantity + (order.quantity if order.side == pb.BUY else -order.quantity)
        if next_quantity < 0:
            order.reason = pb.INSUFFICIENT_QUANTITY
            return
        wallet.cash = new_cash
        if position is None:
            session.add(Position(user_id=order.user_id, symbol=order.symbol, quantity=next_quantity))
        elif next_quantity == 0:
            session.delete(position)
        else:
            position.quantity = next_quantity
        order.status = pb.EXECUTED
        order.reason = pb.REASON_UNSPECIFIED
