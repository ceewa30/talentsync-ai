"""Create a trusted account from an interactive terminal without public signup."""

import argparse
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.database.connection import get_db
from app.models.user import User
from app.security.passwords import hash_password
from app.security.schemas import UserCreate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", choices=["user", "admin"], default="user")
    args = parser.parse_args()
    email = input("Email: ").strip()
    password = getpass("Password (12–128 characters): ")
    if password != getpass("Confirm password: "):
        raise SystemExit("Passwords do not match.")
    try:
        payload = UserCreate(email=email, password=password)
    except ValidationError:
        raise SystemExit("Invalid email or password length.") from None
    sessions = get_db()
    db = next(sessions)
    try:
        db.add(
            User(
                email=str(payload.email).casefold(),
                password_hash=hash_password(payload.password.get_secret_value()),
                role=args.role,
            )
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise SystemExit(
            "Unable to create account (possibly already registered)."
        ) from None
    finally:
        sessions.close()
    print("Account created.")


if __name__ == "__main__":
    main()
