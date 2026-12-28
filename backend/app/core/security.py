import secrets
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError

from app.core.config import Settings

hasher = PasswordHasher()
_dummy_hash = hasher.hash(secrets.token_urlsafe())


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        hasher.verify(password_hash or _dummy_hash, password)
    except VerificationError:
        return False
    return password_hash is not None


def create_token(user_id: int) -> str:
    settings = Settings()
    expires = datetime.now(UTC) + timedelta(minutes=settings.access_token_minutes)
    return jwt.encode(
        {"sub": str(user_id), "exp": expires},
        settings.secret_key.get_secret_value(),
        algorithm="HS256",
    )


def token_user_id(token: str) -> int:
    claims = jwt.decode(
        token,
        Settings().secret_key.get_secret_value(),
        algorithms=["HS256"],
        options={"require": ["sub", "exp"]},
    )
    user_id = int(claims["sub"])
    if not 0 < user_id <= 2147483647:
        raise jwt.InvalidTokenError
    return user_id
