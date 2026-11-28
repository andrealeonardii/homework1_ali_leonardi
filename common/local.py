import os
import re
from uuid import UUID

import httpx
from fastapi.responses import JSONResponse
from sqlalchemy import Boolean, Column, Table, URL, Uuid, create_engine, false, select
from sqlalchemy.dialects.postgresql import insert


def database(service):
    return create_engine(URL.create(
        "postgresql+psycopg", username=service, password=os.environ["DB_PASSWORD"],
        host=os.environ["DB_HOST"], database=service,
    ), pool_pre_ping=True)


def user_controls(metadata):
    return Table(
        "user_controls", metadata,
        Column("user_id", Uuid, primary_key=True),
        Column("deleted", Boolean, nullable=False, server_default=false()),
    )


def user_deleted(session, controls, user_id: UUID) -> bool:
    # All local writes and cleanup for the UUID acquire this same row first.
    session.execute(insert(controls).values(user_id=user_id).on_conflict_do_nothing())
    return session.scalar(
        select(controls.c.deleted).where(controls.c.user_id == user_id).with_for_update()
    )


def error(status, reason):
    return JSONResponse(status_code=status, content={"reason": reason})


def check_user(client, user_id, timeout):
    try:
        reply = client.get(f"/users/{user_id}", timeout=timeout)
    except httpx.TransportError:
        return error(503, "DEPENDENCY_UNAVAILABLE")
    if reply.status_code == 200:
        return None
    if reply.status_code == 404:
        return error(404, "USER_NOT_FOUND")
    if reply.status_code == 409:
        return error(409, "USER_DELETION_IN_PROGRESS")
    return error(503, "DEPENDENCY_UNAVAILABLE")


def symbol_code(value: str) -> str:
    symbol = value.strip().upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9.\-]{0,19}", symbol):
        raise ValueError("Invalid ticker symbol")
    return symbol
