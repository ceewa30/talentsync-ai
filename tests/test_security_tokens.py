from uuid import uuid4

import jwt
import pytest
from pydantic import ValidationError

from app.security.settings import SecuritySettings
from app.security.tokens import create_access_token, decode_access_token


@pytest.fixture
def config() -> SecuritySettings:
    return SecuritySettings(
        JWT_SECRET="ci-only-fake-key-not-for-production-123", _env_file=None
    )


def test_token_roundtrip(config: SecuritySettings) -> None:
    user_id = uuid4()
    assert decode_access_token(create_access_token(user_id, 3, config), config) == (
        user_id,
        3,
    )


def test_wrong_signing_key_is_rejected(config: SecuritySettings) -> None:
    token = create_access_token(uuid4(), 0, config)
    other = SecuritySettings(
        JWT_SECRET="other-fake-signing-key-for-testing-123", _env_file=None
    )
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(token, other)


def test_expired_token_is_rejected(config: SecuritySettings) -> None:
    data = jwt.decode(
        create_access_token(uuid4(), 0, config),
        config.JWT_SECRET.get_secret_value(),
        algorithms=["HS256"],
        audience=config.JWT_AUDIENCE,
        issuer=config.JWT_ISSUER,
    )
    data["exp"] = 1
    expired = jwt.encode(data, config.JWT_SECRET.get_secret_value(), algorithm="HS256")
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(expired, config)


def test_invalid_audience_is_rejected(config: SecuritySettings) -> None:
    token = create_access_token(uuid4(), 0, config)
    other = config.model_copy(update={"JWT_AUDIENCE": "other-api"})
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(token, other)


def test_short_secret_is_rejected() -> None:
    with pytest.raises(ValidationError):
        SecuritySettings(JWT_SECRET="short", _env_file=None)
