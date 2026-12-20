"""Lightweight HMAC-SHA256 bearer auth with PBKDF2 password hashing and RBAC.

Uses only Python stdlib so there are no cross-platform binary issues.
Provides demo accounts (commuter & authority) clearly labelled for hackathon use.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, HTTPException, Request, status

from app.config import Settings, get_settings
from app.models import AuthUser, UserRole


def hash_password(password: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, expected_hex = stored_hash.split("$", 1)
    except ValueError:
        return False
    candidate = hash_password(password, salt).split("$", 1)[1]
    return hmac.compare_digest(candidate, expected_hex)


def _b64_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_token(user: AuthUser, secret: str, ttl_minutes: int) -> tuple[str, str]:
    exp_dt = datetime.now(timezone.utc) + timedelta(minutes=ttl_minutes)
    payload = {
        "sub": user.email,
        "name": user.name,
        "role": user.role.value,
        "exp": int(exp_dt.timestamp()),
    }
    header = _b64_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    body = _b64_encode(json.dumps(payload).encode("utf-8"))
    signing_input = f"{header}.{body}".encode("ascii")
    sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    token = f"{header}.{body}.{_b64_encode(sig)}"
    return token, exp_dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def decode_token(token: str, secret: str) -> AuthUser:
    try:
        header_b64, body_b64, sig_b64 = token.split(".")
        signing_input = f"{header_b64}.{body_b64}".encode("ascii")
        expected_sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
        provided_sig = _b64_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            raise ValueError("Signature mismatch")
        payload = json.loads(_b64_decode(body_b64).decode("utf-8"))
        if int(payload["exp"]) < int(datetime.now(timezone.utc).timestamp()):
            raise ValueError("Token expired")
        return AuthUser(
            email=payload["sub"],
            name=payload["name"],
            role=UserRole(payload["role"]),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired session token ({exc})",
        )


def get_demo_users(settings: Settings) -> dict[str, dict]:
    """Return configured hackathon demo accounts keyed by lowercase email."""
    return {
        "authority@fogguard.demo": {
            "email": "authority@fogguard.demo",
            "name": "Highway Control Desk",
            "role": UserRole.AUTHORITY,
            "password_hash": hash_password(settings.demo_authority_password),
        },
        "commuter@fogguard.demo": {
            "email": "commuter@fogguard.demo",
            "name": "Daily Commuter",
            "role": UserRole.COMMUTER,
            "password_hash": hash_password(settings.demo_commuter_password),
        },
    }


def get_optional_user(request: Request) -> Optional[AuthUser]:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None
    token = auth_header.split(" ", 1)[1].strip()
    if not token:
        return None
    settings = get_settings()
    return decode_token(token, settings.auth_secret_key)


def require_user(request: Request) -> AuthUser:
    user = get_optional_user(request)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Sign in with a commuter or authority account.",
        )
    return user


def require_authority(user: AuthUser = Depends(require_user)) -> AuthUser:
    if user.role != UserRole.AUTHORITY:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authority role required for this action.",
        )
    return user
