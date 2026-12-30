"""Account commands for the person who runs the server.

    python -m app.manage create-admin
    python -m app.manage reset-password

They ask for everything, so that no password appears in a command or its history.
"""

import argparse
import sys
from getpass import getpass

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.permissions import Role
from app.db.models import User
from app.db.session import create_database_engine
from app.schemas.accounts import FullName, Username
from app.services.accounts import check_new_password
from app.services.audit import SYSTEM
from app.services.users import create_user, reset_password


def ask_username() -> str:
    try:
        username: str = TypeAdapter(Username).validate_python(input("User name: "))
    except ValidationError:
        raise SystemExit(
            "A user name has 3 to 50 lowercase letters, digits, dots, hyphens or underscores"
        ) from None
    return username


def ask_password(username: str) -> str:
    password = getpass("New password (stays invisible): ")
    check_new_password(password, username)
    if getpass("Repeat the password: ") != password:
        raise SystemExit("The passwords are different. Nothing was changed")
    return password


def create_admin(session: Session) -> None:
    username = ask_username()
    try:
        full_name: str = TypeAdapter(FullName).validate_python(input("Full name: "))
    except ValidationError:
        raise SystemExit("The full name must have 1 to 100 characters") from None
    every_role = input("Also allow inspections, reviews and reports? [y/N]: ")
    roles = frozenset(Role) if every_role.strip().lower() == "y" else {Role.ADMINISTRATOR}
    password = ask_password(username)
    create_user(session, SYSTEM, username, full_name, frozenset(roles), password)
    print(f"The administrator {username} was created")


def reset(session: Session) -> None:
    username = ask_username()
    user = session.scalar(select(User).where(User.username == username))
    if user is None:
        raise SystemExit("This user name does not exist")
    session.commit()
    reset_password(session, SYSTEM, user.id, ask_password(username))
    print(f"The password of {username} was changed")


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m app.manage")
    commands = {"create-admin": create_admin, "reset-password": reset}
    parser.add_argument("command", choices=commands)
    command = commands[parser.parse_args(arguments).command]

    engine = create_database_engine(get_settings().database_url)
    try:
        with Session(engine, expire_on_commit=False) as session:
            command(session)
    except ApiError as error:
        raise SystemExit(error.detail) from None
    except OperationalError:
        raise SystemExit("The database is not available") from None
    except ProgrammingError:
        raise SystemExit("The tables are missing. Run: python -m alembic upgrade head") from None
    finally:
        engine.dispose()


if __name__ == "__main__":
    main(sys.argv[1:])
