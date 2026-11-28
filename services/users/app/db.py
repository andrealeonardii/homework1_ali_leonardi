import os
from uuid import UUID, uuid4

from sqlalchemy import URL, Index, String, Uuid, create_engine, false, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(254))
    portfolio_ready: Mapped[bool] = mapped_column(server_default=false())


unique_email = Index("users_email_unique", User.email, unique=True)


engine = create_engine(
    URL.create(
        "postgresql+psycopg",
        username="users",
        password=os.environ["DB_PASSWORD"],
        host=os.environ["DB_HOST"],
        database="users",
    ),
    pool_pre_ping=True,
)


def get_session():
    with Session(engine) as session:
        yield session


def initialize_database():
    with engine.begin() as connection:
        Base.metadata.create_all(connection)
        # Upgrade databases from the first increment without replacing existing UUIDs.
        connection.execute(text(
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS "
            "portfolio_ready boolean NOT NULL DEFAULT false"
        ))
        try:
            unique_email.create(connection, checkfirst=True)
        except IntegrityError as error:
            raise RuntimeError("Resolve duplicate emails in the users table before upgrading") from error


class RegistrationBlocked(Exception):
    pass


def register_email(email: str) -> tuple[UUID, bool]:
    statement = insert(User).values(email=email).on_conflict_do_update(
        index_elements=[User.email], set_={"email": email}
    ).returning(User)
    with Session(engine) as session, session.begin():
        user = session.scalars(statement).one()
        if session.get(Deletion, user.user_id) is not None:
            raise RegistrationBlocked
        return user.user_id, user.portfolio_ready


def confirm_portfolio(user_id: UUID) -> bool:
    statement = (
        update(User)
        .where(User.user_id == user_id, User.portfolio_ready.is_(False))
        .values(portfolio_ready=True)
        .returning(User.user_id)
    )
    with Session(engine) as session, session.begin():
        if session.get(User, user_id, with_for_update=True) is None or session.get(Deletion, user_id):
            raise RegistrationBlocked
        return session.execute(statement).scalar_one_or_none() is not None


class Deletion(Base):
    __tablename__ = "user_deletions"

    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    completed_steps: Mapped[int] = mapped_column(default=0)
    state: Mapped[str] = mapped_column(String(8), default="DELETING")


def deletion_status(user_id):
    with Session(engine) as session:
        row = session.get(Deletion, user_id)
        return row.state if row else None


def begin_deletion(user_id):
    with Session(engine) as session, session.begin():
        user = session.get(User, user_id, with_for_update=True)
        operation = session.get(Deletion, user_id, with_for_update=True)
        if operation is not None:
            return operation.state, operation.completed_steps
        if user is None:
            return None, 0
        session.add(Deletion(user_id=user_id))
        return "DELETING", 0


def acknowledge_deletion(user_id, step):
    with Session(engine) as session, session.begin():
        user = session.get(User, user_id, with_for_update=True)
        operation = session.get(Deletion, user_id, with_for_update=True)
        if operation.state == "DELETING" and operation.completed_steps == step:
            operation.completed_steps += 1
            if operation.completed_steps == 3:
                session.delete(user)
                operation.state = "DELETED"
        return operation.state, operation.completed_steps
