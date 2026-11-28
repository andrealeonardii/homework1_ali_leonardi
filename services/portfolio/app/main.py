import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from decimal import Decimal
from typing import Annotated
from uuid import UUID

import grpc
import httpx
from fastapi import Depends, FastAPI, Response
from pydantic import BaseModel
from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from portfolio_pb2_grpc import add_PortfolioServiceServicer_to_server
from app.db import AppliedOrder, Base, Portfolio, Position, controls, engine, get_session
from app.trades import PortfolioService
from common.local import check_user, error, user_deleted

INITIAL_CASH = Decimal("10000.00")
USERS_TIMEOUT = float(os.environ.get("USERS_TIMEOUT_SECONDS", "1"))


class PortfolioInfo(BaseModel):
    user_id: UUID
    cash: Decimal
    positions: dict[str, int]


@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)
    with ThreadPoolExecutor(max_workers=16) as workers, httpx.Client(
        base_url=os.environ["USERS_URL"]
    ) as users:
        app.state.users = users
        server = grpc.server(workers)
        add_PortfolioServiceServicer_to_server(PortfolioService(), server)
        server.add_insecure_port("[::]:50051")
        server.start()
        try:
            yield
        finally:
            server.stop(grace=2).wait()
            engine.dispose()


app = FastAPI(title="portfolio", lifespan=lifespan)
Database = Annotated[Session, Depends(get_session)]


def snapshot(session, user_id):
    rows = session.execute(
        select(Portfolio.cash, Position.symbol, Position.quantity)
        .outerjoin(Position, Position.user_id == Portfolio.user_id)
        .where(Portfolio.user_id == user_id)
    ).all()
    if not rows:
        return error(404, "PORTFOLIO_NOT_FOUND")
    return PortfolioInfo(user_id=user_id, cash=rows[0].cash, positions={
        row.symbol: int(row.quantity) for row in rows if row.symbol is not None
    })


@app.put("/portfolios/{user_id}", response_model=PortfolioInfo)
def open_portfolio(user_id: UUID, session: Database):
    if (failure := check_user(app.state.users, user_id, USERS_TIMEOUT)) is not None:
        return failure
    with session.begin():
        if user_deleted(session, controls, user_id):
            return error(409, "USER_WRITE_BLOCKED")
        session.execute(
            insert(Portfolio).values(user_id=user_id, cash=INITIAL_CASH)
            .on_conflict_do_nothing(index_elements=[Portfolio.user_id])
        )
        return snapshot(session, user_id)


@app.get("/portfolios/{user_id}", response_model=PortfolioInfo)
def get_portfolio(user_id: UUID, session: Database):
    return snapshot(session, user_id)


@app.delete("/internal/users/{user_id}/portfolio", status_code=204)
def delete_portfolio(user_id: UUID, session: Database):
    with session.begin():
        user_deleted(session, controls, user_id)
        session.execute(update(controls).where(controls.c.user_id == user_id).values(deleted=True))
        for table in (AppliedOrder, Position, Portfolio):
            session.execute(delete(table).where(table.user_id == user_id))
    return Response(status_code=204)
