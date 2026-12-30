"""Cryptographic helpers: E.164 normalization, Argon2id, HMAC, HS256 JWT, and TOTP."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import struct
from datetime import UTC, datetime, timedelta
from threading import Lock
from typing import Any
from uuid import UUID, uuid4

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import status

from app.core.api_standards import AppAPIError

_E164_RE = re.compile(r"^\+[1-9]\d{6,14}$")
_TR_LOCAL_05_RE = re.compile(r"^0(5\d{9})$")
_TR_LOCAL_5_RE = re.compile(r"^(5\d{9})$")
_STRIP_PHONE_RE = re.compile(r"[\s\-\(\)\.]+")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_PASSWORD_HASHER = PasswordHasher(type=Type.ID)


def normalize_email(raw_email: str) -> str:
    """Normalize and validate an email address."""
    cleaned = raw_email.strip().lower()
    if not cleaned or len(cleaned) > 254 or not _EMAIL_RE.match(cleaned):
        raise AppAPIError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="INVALID_EMAIL",
            message="Please provide a valid email address.",
        )
    return cleaned


def mask_email(email: str) -> str:
    """Mask an email address for safe display (e.g. a***@example.com)."""
    local, _, domain = email.partition("@")
    if len(local) <= 1:
        return f"*@{domain}"
    return f"{local[0]}***@{domain}"


def normalize_e164_phone(raw_phone: str) -> str:
    """Normalize phone number into strict E.164 format (+905551234567)."""
    cleaned = _STRIP_PHONE_RE.sub("", raw_phone.strip())
    if cleaned.startswith("00"):
        cleaned = "+" + cleaned[2:]
    elif match := _TR_LOCAL_05_RE.match(cleaned):
        cleaned = "+90" + match.group(1)
    elif match := _TR_LOCAL_5_RE.match(cleaned):
        cleaned = "+90" + match.group(1)

    if not _E164_RE.match(cleaned):
        raise AppAPIError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="INVALID_PHONE",
            message="Phone number must be a valid E.164 number.",
        )
    return cleaned


def mask_phone(e164_phone: str) -> str:
    """Mask an E.164 phone number for safe display (e.g. +90555***4567)."""
    if len(e164_phone) <= 7:
        return e164_phone[:3] + "***"
    return f"{e164_phone[:6]}***{e164_phone[-4:]}"


def hmac_hash(secret: str, value: str) -> str:
    """Compute keyed HMAC-SHA256 hex digest."""
    return hmac.new(
        secret.encode("utf-8"),
        value.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    """Compare two strings in constant time."""
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def hash_password(password: str) -> str:
    """Hash a password using Argon2id."""
    if len(password) < 8:
        raise AppAPIError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="WEAK_PASSWORD",
            message="Password must be at least 8 characters long.",
        )
    return _PASSWORD_HASHER.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _PASSWORD_HASHER.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def generate_otp_code(length: int = 6) -> str:
    """Generate a cryptographically random numeric OTP code."""
    upper = 10**length
    return f"{secrets.randbelow(upper):0{length}d}"


def generate_opaque_token(nbytes: int = 48) -> str:
    """Generate a high-entropy URL-safe opaque token."""
    return secrets.token_urlsafe(nbytes)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(
    *,
    user_id: UUID,
    session_id: UUID,
    secret: str,
    ttl_minutes: int,
    mfa_verified_at: datetime | None = None,
    now: datetime | None = None,
) -> str:
    """Create a short-lived HS256 JWT access token."""
    issued_at = now or datetime.now(UTC)
    expires_at = issued_at + timedelta(minutes=ttl_minutes)
    header = {"alg": "HS256", "typ": "JWT"}
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "sid": str(session_id),
        "jti": str(uuid4()),
        "iat": int(issued_at.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    if mfa_verified_at is not None:
        payload["mfa_at"] = int(mfa_verified_at.timestamp())

    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}"


def decode_access_token(
    token: str,
    *,
    secret: str,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Decode and validate an HS256 JWT access token."""
    parts = token.split(".")
    if len(parts) != 3:
        raise AppAPIError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_TOKEN",
            message="Invalid authentication token.",
        )

    header_b64, payload_b64, sig_b64 = parts
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    try:
        actual_sig = _b64url_decode(sig_b64)
        header = json.loads(_b64url_decode(header_b64))
        payload = json.loads(_b64url_decode(payload_b64))
    except Exception as exc:
        raise AppAPIError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_TOKEN",
            message="Invalid authentication token.",
        ) from exc

    if header.get("alg") != "HS256" or not hmac.compare_digest(actual_sig, expected_sig):
        raise AppAPIError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_TOKEN",
            message="Invalid authentication token.",
        )

    current_ts = int((now or datetime.now(UTC)).timestamp())
    exp = payload.get("exp")
    if not isinstance(exp, int) or exp <= current_ts:
        raise AppAPIError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="TOKEN_EXPIRED",
            message="Authentication token has expired.",
        )

    if not isinstance(payload, dict) or "sub" not in payload or "sid" not in payload:
        raise AppAPIError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_TOKEN",
            message="Invalid authentication token.",
        )
    return payload


def generate_totp_secret() -> str:
    """Generate a Base32-encoded 160-bit TOTP secret."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def generate_totp_code(secret: str, timestamp: int | None = None, step: int = 30) -> str:
    """Compute a 6-digit RFC 6238 TOTP code for the given secret and Unix timestamp."""
    ts = timestamp if timestamp is not None else int(datetime.now(UTC).timestamp())
    counter = ts // step
    padding = "=" * (-len(secret) % 8)
    key = base64.b32decode(secret.upper() + padding, casefold=True)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{code_int % 1_000_000:06d}"


def verify_totp_code(
    secret: str,
    code: str,
    *,
    now: datetime | None = None,
    window: int = 1,
    step: int = 30,
) -> bool:
    """Verify a 6-digit TOTP code within +/- window time steps."""
    if not code.isdigit() or len(code) != 6:
        return False
    ts = int((now or datetime.now(UTC)).timestamp())
    for offset in range(-window, window + 1):
        expected = generate_totp_code(secret, timestamp=ts + offset * step, step=step)
        if constant_time_equals(code, expected):
            return True
    return False


def compute_pkce_s256(code_verifier: str) -> str:
    """Compute S256 PKCE code_challenge from code_verifier."""
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    return _b64url_encode(digest)


class TokenBlacklist:
    """Thread-safe JWT JTI and session revocation blacklist (Redis-compatible interface)."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._revoked_jtis: dict[str, int] = {}
        self._revoked_sessions: dict[str, int] = {}

    def _prune_locked(self, now_ts: int) -> None:
        expired_jtis = [k for k, exp in self._revoked_jtis.items() if exp <= now_ts]
        for k in expired_jtis:
            self._revoked_jtis.pop(k, None)
        expired_sessions = [k for k, exp in self._revoked_sessions.items() if exp <= now_ts]
        for k in expired_sessions:
            self._revoked_sessions.pop(k, None)

    def blacklist_token(
        self,
        *,
        jti: str,
        expires_at_ts: int | None = None,
        ttl_seconds: int = 900,
    ) -> None:
        """Add a JWT JTI to the blacklist until its expiration."""
        now_ts = int(datetime.now(UTC).timestamp())
        exp_ts = expires_at_ts if expires_at_ts is not None else now_ts + ttl_seconds
        if exp_ts <= now_ts:
            return
        with self._lock:
            self._prune_locked(now_ts)
            self._revoked_jtis[jti] = exp_ts

    def blacklist_session(
        self,
        *,
        session_id: str | UUID,
        ttl_seconds: int = 900,
    ) -> None:
        """Blacklist all access tokens belonging to a revoked session."""
        now_ts = int(datetime.now(UTC).timestamp())
        with self._lock:
            self._prune_locked(now_ts)
            self._revoked_sessions[str(session_id)] = now_ts + ttl_seconds

    def is_blacklisted(
        self,
        *,
        jti: str | None = None,
        session_id: str | UUID | None = None,
    ) -> bool:
        """Return True if either the token JTI or its session is blacklisted."""
        now_ts = int(datetime.now(UTC).timestamp())
        with self._lock:
            self._prune_locked(now_ts)
            if jti and self._revoked_jtis.get(jti, 0) > now_ts:
                return True
            if session_id and self._revoked_sessions.get(str(session_id), 0) > now_ts:
                return True
            return False

    def reset(self) -> None:
        """Clear all blacklisted entries (used in tests)."""
        with self._lock:
            self._revoked_jtis.clear()
            self._revoked_sessions.clear()
