import logging
import os
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

import httpx
from fastapi import Depends, FastAPI, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, Field, StringConstraints
from sqlalchemy import delete, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.auth import new_session_token, password_matches, session_digest
from app.db import (
    Deletion, EmailAlreadyRegistered, LoginSession, RegistrationBlocked, User, acknowledge_deletion,
    begin_deletion, confirm_portfolio, deletion_status, engine, get_session, initialize_database,
    register_account,
)

LOG = logging.getLogger("uvicorn.error")
DELETE_TIMEOUT = float(os.environ.get("DELETION_TIMEOUT_SECONDS", "1"))
SESSION_COOKIE = "paper_trading_session"
SESSION_SECONDS = 8 * 60 * 60
Name = Annotated[str, StringConstraints(
    strip_whitespace=True, min_length=1, max_length=80, pattern=r"^[^\x00-\x1f\x7f]+$",
)]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]


class Credentials(BaseModel):
    email: EmailStr
    password: Password = Field(repr=False)


class Registration(Credentials):
    first_name: Name
    last_name: Name


class UserInfo(BaseModel):
    user_id: UUID
    email: EmailStr


class Profile(UserInfo):
    first_name: str
    last_name: str
    deleting: bool = False


class SessionRequired(Exception):
    pass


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


def fail(status, reason):
    return JSONResponse(status_code=status, content={"reason": reason})


@app.exception_handler(RegistrationBlocked)
def registration_blocked(_request, _exc):
    return fail(409, "USER_DELETION_IN_PROGRESS")


@app.exception_handler(EmailAlreadyRegistered)
def duplicate_email(_request, _exc):
    return fail(409, "EMAIL_ALREADY_REGISTERED")


@app.exception_handler(SessionRequired)
def session_required(_request, _exc):
    return fail(401, "LOGIN_REQUIRED")


@app.exception_handler(RequestValidationError)
def validation_error(_request, exc):
    # Validation errors must never echo submitted passwords.
    return JSONResponse(status_code=422, content={"detail": [
        {key: item[key] for key in ("loc", "type", "msg")} for item in exc.errors()
    ]})


def profile(user, deleting=False):
    return Profile(user_id=user.user_id, email=user.email, first_name=user.first_name,
                   last_name=user.last_name, deleting=deleting)


def get_profile(request: Request, session: Database):
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise SessionRequired
    row = session.execute(
        select(User, Deletion.state)
        .join(LoginSession, LoginSession.user_id == User.user_id)
        .outerjoin(Deletion, Deletion.user_id == User.user_id)
        .where(LoginSession.token_digest == session_digest(token), LoginSession.expires_at > func.now())
    ).one_or_none()
    if row is None:
        raise SessionRequired
    return profile(row[0], row[1] == "DELETING")


ActiveProfile = Annotated[Profile, Depends(get_profile)]


@app.post("/users", response_model=Profile, status_code=201)
async def register(data: Registration, request: Request):
    email = data.email.lower()
    user_id = await run_in_threadpool(
        register_account, email, data.first_name, data.last_name, data.password,
    )

    # The user must be committed before portfolio calls back to verify the UUID.
    try:
        reply = await request.app.state.portfolio_client.put(f"/portfolios/{user_id}")
        reply.raise_for_status()
    except httpx.HTTPError:
        return fail(503, "DEPENDENCY_UNAVAILABLE")

    if not await run_in_threadpool(confirm_portfolio, user_id):
        raise EmailAlreadyRegistered
    return Profile(user_id=user_id, email=email, first_name=data.first_name, last_name=data.last_name)


@app.post("/session", response_model=Profile)
def login(data: Credentials, request: Request, response: Response, session: Database):
    with session.begin():
        row = session.execute(
            select(User, Deletion.state).outerjoin(Deletion, Deletion.user_id == User.user_id)
            .where(User.email == data.email.lower())
        ).one_or_none()
        user = row[0] if row else None
        if not password_matches(data.password, user.password_hash if user else None):
            return fail(401, "INVALID_CREDENTIALS")
        # Serialize session creation with deletion and recheck the account after password verification.
        user = session.get(User, user.user_id, with_for_update=True, populate_existing=True)
        if user is None:
            return fail(401, "INVALID_CREDENTIALS")
        state = session.get(Deletion, user.user_id)
        if not user.portfolio_ready and state is None:
            return fail(409, "REGISTRATION_INCOMPLETE")
        previous = request.cookies.get(SESSION_COOKIE)
        if previous:
            session.execute(delete(LoginSession).where(LoginSession.token_digest == session_digest(previous)))
        session.execute(delete(LoginSession).where(
            LoginSession.user_id == user.user_id, LoginSession.expires_at <= func.now(),
        ))
        token = new_session_token()
        session.add(LoginSession(
            token_digest=session_digest(token), user_id=user.user_id,
            expires_at=datetime.now(UTC) + timedelta(seconds=SESSION_SECONDS),
        ))
        result = profile(user, state is not None)
    response.set_cookie(SESSION_COOKIE, token, max_age=SESSION_SECONDS, httponly=True, samesite="strict")
    response.headers["Cache-Control"] = "no-store"
    return result


@app.get("/session", response_model=Profile)
def session_profile(user: ActiveProfile, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return user


def close_session():
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, httponly=True, samesite="strict")
    return response


@app.delete("/session", status_code=204)
def logout(request: Request, session: Database):
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        with session.begin():
            session.execute(delete(LoginSession).where(LoginSession.token_digest == session_digest(token)))
    return close_session()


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
async def delete_user(user_id: UUID, request: Request, user: ActiveProfile):
    if user.user_id != user_id:
        return fail(403, "PROFILE_FORBIDDEN")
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
    return close_session()
