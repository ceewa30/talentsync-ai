import logging
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.models.ai_usage import AIUsageDaily
from app.models.user import User
from app.security.dependencies import (
    AdminUser,
    CurrentUser,
    DBSession,
    SecurityConfig,
    unauthorized,
)
from app.security.passwords import (
    DUMMY_PASSWORD_HASH,
    hash_password,
    verify_password,
)
from app.security.schemas import (
    LoginRequest,
    TokenResponse,
    UsageResponse,
    UserCreate,
    UserResponse,
)
from app.security.tokens import create_access_token

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.post("/register", response_model=UserResponse, status_code=201)
def register(
    payload: UserCreate, response: Response, db: DBSession, config: SecurityConfig
) -> User:
    response.headers["Cache-Control"] = "no-store"
    if not config.ALLOW_SIGNUP:
        raise HTTPException(status_code=403, detail="Registration is disabled.")
    user = User(
        email=str(payload.email).casefold(),
        password_hash=hash_password(payload.password.get_secret_value()),
        role="user",
    )
    try:
        db.add(user)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Unable to register account."
        ) from exc
    db.refresh(user)
    logger.info("auth_registration_success")
    return user


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest, response: Response, db: DBSession, config: SecurityConfig
) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == str(payload.email).casefold()))
    encoded = user.password_hash if user is not None else DUMMY_PASSWORD_HASH
    valid = verify_password(payload.password.get_secret_value(), encoded)
    if not valid or user is None or not user.is_active:
        logger.warning("auth_login_denied")
        raise unauthorized()
    response.headers["Cache-Control"] = "no-store"
    logger.info("auth_login_success")
    return TokenResponse(
        access_token=create_access_token(user.id, user.token_version, config),
        expires_in=config.ACCESS_TOKEN_MINUTES * 60,
    )


@router.get("/me", response_model=UserResponse)
def me(user: CurrentUser, response: Response) -> User:
    response.headers["Cache-Control"] = "no-store"
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(user: CurrentUser, db: DBSession) -> Response:
    # This intentionally signs out ALL existing sessions for this account.
    db.execute(
        update(User)
        .where(User.id == user.id)
        .values(token_version=User.token_version + 1)
    )
    db.commit()
    logger.info("auth_logout_all_sessions")
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.get("/usage", response_model=UsageResponse)
def usage(user: CurrentUser, db: DBSession, config: SecurityConfig) -> UsageResponse:
    today = datetime.now(UTC).date()
    counter = db.get(AIUsageDaily, (user.id, today))
    return UsageResponse(
        requests_used=counter.request_count if counter is not None else 0,
        daily_limit=config.AI_DAILY_REQUEST_LIMIT,
    )


@router.get("/admin/stats")
def admin_stats(_admin: AdminUser, db: DBSession) -> dict[str, int]:
    # Administrative metadata only; admins cannot read other users' resumes.
    return {"users": db.scalar(select(func.count()).select_from(User)) or 0}
