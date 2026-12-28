from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt

from app.security.settings import SecuritySettings


def create_access_token(
    user_id: UUID,
    token_version: int,
    config: SecuritySettings,
) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user_id),
            "ver": token_version,
            "iat": now,
            "nbf": now,
            "exp": now + timedelta(minutes=config.ACCESS_TOKEN_MINUTES),
            "iss": config.JWT_ISSUER,
            "aud": config.JWT_AUDIENCE,
        },
        config.JWT_SECRET.get_secret_value(),
        algorithm="HS256",
    )


def decode_access_token(token: str, config: SecuritySettings) -> tuple[UUID, int]:
    claims = jwt.decode(
        token,
        config.JWT_SECRET.get_secret_value(),
        algorithms=["HS256"],
        issuer=config.JWT_ISSUER,
        audience=config.JWT_AUDIENCE,
        options={"require": ["sub", "ver", "exp", "iat", "nbf", "iss", "aud"]},
    )
    version = claims["ver"]
    if type(version) is not int or version < 0:
        raise jwt.InvalidTokenError("Invalid token version")
    try:
        return UUID(claims["sub"]), version
    except (TypeError, ValueError, AttributeError) as exc:
        raise jwt.InvalidTokenError("Invalid subject") from exc
