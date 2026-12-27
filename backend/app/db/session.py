"""Database engine and sessions."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from pydantic import SecretStr
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker


def create_database_engine(database_url: SecretStr) -> Engine:
    """Create the connection pool. No connection is opened until the first query."""
    return create_engine(
        database_url.get_secret_value(),
        pool_pre_ping=True,  # replaces connections that broke, for example after a restart
        pool_timeout=10,
        connect_args={
            "connect_timeout": 5,
            "options": "-c timezone=UTC",  # the same times on every computer
        },
        hide_parameters=True,  # keeps stored values out of error logs
    )


def get_session(request: Request) -> Iterator[Session]:
    """Give a request its own session. Work that was not committed is rolled back."""
    session_factory: sessionmaker[Session] = request.app.state.session_factory
    with session_factory() as session:
        yield session


SessionDependency = Annotated[Session, Depends(get_session)]
