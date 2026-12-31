"""Account settings; never accept an account ID, role, hash or token version from clients."""

import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import case, or_, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.user import User
from app.security.account_schemas import PasswordChange, ProfileUpdate
from app.security.dependencies import CurrentUser, DBSession, unauthorized
from app.security.passwords import hash_password, verify_password
from app.security.schemas import UserResponse

router = APIRouter(prefix="/api/v1/auth", tags=["Account settings"])
logger = logging.getLogger(__name__)

PASSWORD_CHANGE_LIMIT = 5
PASSWORD_CHANGE_WINDOW = timedelta(minutes=15)


def _account_unavailable() -> HTTPException:
    return HTTPException(status_code=503, detail="Account service is unavailable.")


def _reserve_password_attempt(db: Session, user_id: UUID, version: int) -> None:
    """Atomically consume a persistent per-account attempt before password verification."""
    now = datetime.now(UTC)
    expired = or_(
        User.password_change_window_started_at.is_(None),
        User.password_change_window_started_at <= now - PASSWORD_CHANGE_WINDOW,
    )
    stmt = (
        update(User)
        .where(
            User.id == user_id,
            User.token_version == version,
            User.is_active.is_(True),
            or_(expired, User.password_change_attempts < PASSWORD_CHANGE_LIMIT),
        )
        .values(
            password_change_attempts=case(
                (expired, 1), else_=User.password_change_attempts + 1
            ),
            password_change_window_started_at=case(
                (expired, now), else_=User.password_change_window_started_at
            ),
        )
        .returning(User.id)
        .execution_options(synchronize_session=False)
    )
    try:
        reserved = db.scalar(stmt)
        if reserved is None:
            db.rollback()
            current = db.execute(
                select(User.token_version, User.is_active).where(User.id == user_id)
            ).one_or_none()
            if current is None or current.token_version != version or not current.is_active:
                raise unauthorized()
            raise HTTPException(
                status_code=429,
                detail="Password change attempt limit reached. Try again later.",
                headers={"Retry-After": str(int(PASSWORD_CHANGE_WINDOW.total_seconds()))},
            )
        # Commit separately from the eventual password update, even on a wrong password.
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.error("password_change_attempt_store_unavailable")
        raise _account_unavailable() from None


@router.patch("/me", response_model=UserResponse)
def update_profile(
    payload: ProfileUpdate, response: Response, user: CurrentUser, db: DBSession
) -> UserResponse:
    """Only the authenticated account may change its display name."""
    stmt = (
        update(User)
        .where(
            User.id == user.id,
            User.is_active.is_(True),
            User.token_version == user.token_version,
        )
        .values(display_name=payload.display_name)
        .returning(User)
        .execution_options(populate_existing=True, synchronize_session=False)
    )
    try:
        record = db.scalar(stmt)
        if record is None:
            db.rollback()
            raise unauthorized()
        result = UserResponse.model_validate(record)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.error("profile_update_unavailable")
        raise _account_unavailable() from None
    response.headers["Cache-Control"] = "no-store"
    logger.info("profile_update_success")
    return result


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    payload: PasswordChange, user: CurrentUser, db: DBSession
) -> Response:
    # Snapshot the authenticated identity before committing the attempt reservation.
    user_id, version, encoded = user.id, user.token_version, user.password_hash
    _reserve_password_attempt(db, user_id, version)

    current = payload.current_password.get_secret_value()
    new = payload.new_password.get_secret_value()
    try:
        verified = verify_password(current, encoded)
    except Exception:  # noqa: BLE001  
        logger.error("password_change_verification_unavailable")
        raise _account_unavailable() from None
    if not verified:
        logger.warning("password_change_denied")
        # Wrong current password is not an invalid bearer token. Keep the session.
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    if current == new:
        raise HTTPException(
            status_code=400, detail="New password must differ from the current password."
        )

    # No SQL transaction or row lock is held during expensive password hashing.
    try:
        replacement = hash_password(new)
    except Exception:  # noqa: BLE001  
        logger.error("password_change_hashing_unavailable")
        raise _account_unavailable() from None
    stmt = (
        update(User)
        .where(
            User.id == user_id,
            User.is_active.is_(True),
            User.token_version == version,
            User.password_hash == encoded,
        )
        .values(password_hash=replacement, token_version=User.token_version + 1)
        .returning(User.id)
        .execution_options(synchronize_session=False)
    )
    try:
        changed = db.scalar(stmt)
        if changed is None:
            db.rollback()
            raise unauthorized()
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.error("password_change_write_unavailable")
        raise _account_unavailable() from None

    logger.info("password_change_success_all_tokens_revoked")
    return Response(status_code=204, headers={"Cache-Control": "no-store"})
