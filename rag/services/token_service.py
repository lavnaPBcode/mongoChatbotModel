"""Single source of truth for chat JWT issuance and validation.

Every chat token (from the upstream issuer or from ``/auth/login/``) is an HS256
token signed with ``settings.CHAT_JWT_SECRET``. The subject is always the
MongoDB ``users._id`` string, which is what authorization resolves against.
"""
from datetime import datetime, timedelta, timezone

import jwt
from django.conf import settings

from .exceptions import AuthError


def _secret() -> str:
    secret = (getattr(settings, "CHAT_JWT_SECRET", "") or "").strip()
    if not secret:
        raise AuthError("Account-scoped chat requires JWT_SECRET to be configured.")
    return secret


def decode_chat_token(token: str) -> dict:
    """Decode and verify a chat token, or raise AuthError."""
    try:
        claims = jwt.decode(token, _secret(), algorithms=[settings.CHAT_JWT_ALGORITHM])
    except jwt.InvalidTokenError as exc:
        raise AuthError("The account token is invalid or expired.") from exc
    if not isinstance(claims, dict):
        raise AuthError("The account token is invalid or expired.")
    return claims


def user_id_from_claims(claims: dict) -> str:
    user_id = claims.get("id") or claims.get("_id") or claims.get("sub")
    if not user_id:
        raise AuthError("The account token does not contain a user ID.")
    return str(user_id)


def issue_chat_token(mongo_user: dict, ttl_seconds: int = None, token_type: str = "access") -> str:
    """Issue a chat token whose subject is the Mongo user's ``_id``."""
    secret = _secret()
    now = datetime.now(timezone.utc)
    if ttl_seconds is None:
        ttl_seconds = (settings.CHAT_JWT_TTL_SECONDS if token_type == "access"
                       else settings.CHAT_JWT_REFRESH_TTL_SECONDS)
    claims = {
        "id": str(mongo_user["_id"]),
        "email": mongo_user.get("email") or "",
        "role": mongo_user.get("role") or "",
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=int(ttl_seconds))).timestamp()),
    }
    return jwt.encode(claims, secret, algorithm=settings.CHAT_JWT_ALGORITHM)
