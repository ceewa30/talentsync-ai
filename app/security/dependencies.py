from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.user import User
from app.security.settings import SecuritySettings, get_security_settings
from app.security.tokens import decode_access_token

DBSession = Annotated[Session, Depends(get_db)]

SecurityConfig = Annotated[SecuritySettings, Depends(get_security_settings)]
bearer_scheme = HTTPBearer(auto_error=False)
BearerCredentials = Annotated[
    HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
]


def unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: BearerCredentials, db: DBSession, config: SecurityConfig
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized()
    try:
        user_id, version = decode_access_token(credentials.credentials, config)
    except jwt.InvalidTokenError as exc:
        raise unauthorized() from exc
    user = db.get(User, user_id)
    if user is None or not user.is_active or user.token_version != version:
        raise unauthorized()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator required.")
    return user


AdminUser = Annotated[User, Depends(require_admin)]
