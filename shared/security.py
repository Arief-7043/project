from datetime import datetime, timedelta, timezone
from typing import Any

import jwt

from shared.config import Settings


def create_access_token(subject: str, role: str, settings: Settings) -> str:
    now = datetime.now(tz=timezone.utc)
    payload: dict[str, Any] = {
        'sub': subject,
        'role': role,
        'iat': int(now.timestamp()),
        'exp': int((now + timedelta(minutes=settings.access_token_expiry_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
