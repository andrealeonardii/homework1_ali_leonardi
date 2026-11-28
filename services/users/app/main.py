import logging
import os
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import UUID

import httpx
from fastapi import Depends, FastAPI, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db import (
    Deletion, RegistrationBlocked, User, acknowledge_deletion, begin_deletion, confirm_portfolio,
    deletion_status, engine, get_session, initialize_database, register_email,
)

LOG = logging.getLogger("uvicorn.error")
DELETE_TIMEOUT = float(os.environ.get("DELETION_TIMEOUT_SECONDS", "1"))


class Registration(BaseModel):
    email: EmailStr


class UserInfo(Registration):
    user_id: UUID


@asynccontextmanager
async def lifespan(app):
    initialize_database()
    try:
        async with httpx.AsyncClient(
            base_url=os.environ["PORTFOLIO_URL"],
            timeout=float(os.environ.get("PORTFOLIO_TIMEOUT_SECONDS", "3")),
        ) as portfolio_client:
            app.state.portfolio_client = portfolio_client
            app.state.cleanup_targets = (
                (os.environ["PORTFOLIO_URL"], "portfolio"),
                (os.environ["ORDERS_URL"], "orders"),
                (os.environ["MARKET_DATA_URL"], "watchlist"),
            )
            yield
    finally:
        engine.dispose()


app = FastAPI(title="users", lifespan=lifespan)
Database = Annotated[Session, Depends(get_session)]


@app.exception_handler(RegistrationBlocked)
def registration_blocked(_request, _exc):
    return JSONResponse(status_code=409, content={"reason": "USER_DELETION_IN_PROGRESS"})


@app.post("/users", response_model=UserInfo, status_code=201)
async def register(data: Registration, request: Request, response: Response):
    user_id, portfolio_ready = await run_in_threadpool(register_email, data.email)
    user = UserInfo(user_id=user_id, email=data.email)
    if portfolio_ready:
        response.status_code = 200
        return user

    # The user must be committed before portfolio calls back to verify the UUID.
    try:
        reply = await request.app.state.portfolio_client.put(f"/portfolios/{user_id}")
        reply.raise_for_status()
    except httpx.HTTPError:
        return JSONResponse(status_code=503, content={"reason": "DEPENDENCY_UNAVAILABLE"})

    first_confirmation = await run_in_threadpool(confirm_portfolio, user_id)
    response.status_code = 201 if first_confirmation else 200
    return user


@app.get("/users/{user_id}", response_model=UserInfo)
def get_user(user_id: UUID, session: Database):
    row = session.execute(
        select(User, Deletion.state).outerjoin(Deletion, Deletion.user_id == User.user_id)
        .where(User.user_id == user_id)
    ).one_or_none()
    if row is None:
        return JSONResponse(status_code=404, content={"reason": "USER_NOT_FOUND"})
    user, state = row
    if state == "DELETING":
        return JSONResponse(status_code=409, content={"reason": "USER_DELETION_IN_PROGRESS"})
    return UserInfo(user_id=user.user_id, email=user.email)


@app.get("/users/{user_id}/deletion")
def get_deletion(user_id: UUID):
    state = deletion_status(user_id)
    if state is None:
        return JSONResponse(status_code=404, content={"reason": "DELETION_NOT_FOUND"})
    return {"user_id": user_id, "state": state}


def deletion_pending(user_id):
    return JSONResponse(
        status_code=202, content={"state": "DELETING"},
        headers={"Location": f"/users/{user_id}/deletion"},
    )


@app.delete("/users/{user_id}", status_code=204)
async def delete_user(user_id: UUID, request: Request):
    try:
        state, step = await run_in_threadpool(begin_deletion, user_id)
    except OperationalError:
        return JSONResponse(status_code=503, content={"reason": "DEPENDENCY_UNAVAILABLE"})
    if state is None:
        return JSONResponse(status_code=404, content={"reason": "USER_NOT_FOUND"})

    while state == "DELETING":
        base_url, resource = request.app.state.cleanup_targets[step]
        try:
            reply = await request.app.state.portfolio_client.delete(
                f"{base_url}/internal/users/{user_id}/{resource}", timeout=DELETE_TIMEOUT,
            )
            if reply.status_code != 204:
                LOG.warning("Deletion %s waiting for %s: HTTP %s", user_id, resource, reply.status_code)
                return deletion_pending(user_id)
            state, step = await run_in_threadpool(acknowledge_deletion, user_id, step)
        except (httpx.TransportError, OperationalError):
            LOG.warning("Deletion %s waiting for %s", user_id, resource)
            return deletion_pending(user_id)
    return Response(status_code=204)
