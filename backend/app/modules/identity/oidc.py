"""Google & Apple OIDC state, nonce, PKCE, and ID token verification primitives."""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

import httpx


@dataclass(frozen=True)
class VerifiedOidcClaims:
    """Verified identity claims extracted from a Google or Apple OIDC ID token."""

    provider: str
    subject: str
    nonce: str
    email: str | None
    email_verified: bool
    display_name: str | None = None
    intended_role: str | None = None


class OidcTokenVerifier(Protocol):
    """Protocol for exchanging an OIDC auth code + PKCE verifier and verifying the ID token."""

    def exchange_and_verify(
        self,
        *,
        provider: str,
        authorization_code: str,
        code_verifier: str,
        redirect_uri: str,
        expected_nonce: str,
    ) -> VerifiedOidcClaims:
        """Exchange authorization code and return verified OIDC claims."""


class StubOidcTokenVerifier:
    """Deterministic OIDC verifier for local/test environments using registered test tokens."""

    def __init__(self) -> None:
        self._tokens: dict[str, VerifiedOidcClaims] = {}

    def register_test_code(self, code: str, claims: VerifiedOidcClaims) -> None:
        self._tokens[code] = claims

    def clear(self) -> None:
        self._tokens.clear()

    def exchange_and_verify(
        self,
        *,
        provider: str,
        authorization_code: str,
        code_verifier: str,
        redirect_uri: str,
        expected_nonce: str,
    ) -> VerifiedOidcClaims:
        _ = (code_verifier, redirect_uri)
        claims = self._tokens.get(authorization_code)
        if claims is None or claims.provider != provider or claims.nonce != expected_nonce:
            raise ValueError("Invalid OIDC authorization code or nonce mismatch.")
        return claims


class DevAwareOidcTokenVerifier(StubOidcTokenVerifier):
    """Development-only OIDC verifier supporting interactive dev login codes."""

    def exchange_and_verify(
        self,
        *,
        provider: str,
        authorization_code: str,
        code_verifier: str,
        redirect_uri: str,
        expected_nonce: str,
    ) -> VerifiedOidcClaims:
        if authorization_code.startswith("dev_oidc:"):
            # Format: dev_oidc:<nonce>:<role>:<email>:<display_name>
            parts = authorization_code.split(":", 4)
            if len(parts) < 5:
                raise ValueError("Malformed dev OIDC authorization code.")
            _, code_nonce, role, email, display_name = parts
            if code_nonce != expected_nonce:
                raise ValueError("OIDC nonce mismatch.")
            clean_email = email.strip() or f"{role}@dev.barber.local"
            clean_name = display_name.strip() or (
                "Geliştirici Berber" if role == "barber" else "Geliştirici Müşteri"
            )
            return VerifiedOidcClaims(
                provider=provider,
                subject=f"dev-{provider}-{clean_email}",
                nonce=expected_nonce,
                email=clean_email,
                email_verified=True,
                display_name=clean_name,
                intended_role=role if role in ("customer", "barber") else "customer",
            )
        return super().exchange_and_verify(
            provider=provider,
            authorization_code=authorization_code,
            code_verifier=code_verifier,
            redirect_uri=redirect_uri,
            expected_nonce=expected_nonce,
        )


def _decode_jwt_payload_unverified(id_token: str) -> dict[str, Any]:
    """Decode JWT payload segment after server-to-server token exchange over TLS."""
    parts = id_token.split(".")
    if len(parts) != 3:
        raise ValueError("Malformed OIDC ID token.")
    padding = "=" * (-len(parts[1]) % 4)
    raw = base64.urlsafe_b64decode(parts[1] + padding)
    payload = json.loads(raw.decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Invalid OIDC ID token payload.")
    return payload


class HttpOidcTokenVerifier:
    """Backend OIDC verifier exchanging auth codes directly with Google/Apple servers."""

    _PROVIDER_ENDPOINTS: dict[str, dict[str, Any]] = {
        "google": {
            "token_url": "https://oauth2.googleapis.com/token",
            "issuers": {"https://accounts.google.com", "accounts.google.com"},
        },
        "apple": {
            "token_url": "https://appleid.apple.com/auth/token",
            "issuers": {"https://appleid.apple.com"},
        },
    }

    def __init__(
        self,
        *,
        google_client_id: str,
        apple_client_id: str,
        timeout_seconds: float = 5.0,
    ) -> None:
        self._client_ids = {
            "google": google_client_id,
            "apple": apple_client_id,
        }
        self._timeout = timeout_seconds

    def exchange_and_verify(
        self,
        *,
        provider: str,
        authorization_code: str,
        code_verifier: str,
        redirect_uri: str,
        expected_nonce: str,
    ) -> VerifiedOidcClaims:
        cfg = self._PROVIDER_ENDPOINTS.get(provider)
        client_id = self._client_ids.get(provider)
        if cfg is None or not client_id:
            raise ValueError(f"Unsupported OIDC provider: {provider}")

        with httpx.Client(timeout=self._timeout) as client:
            resp = client.post(
                str(cfg["token_url"]),
                data={
                    "grant_type": "authorization_code",
                    "code": authorization_code,
                    "code_verifier": code_verifier,
                    "redirect_uri": redirect_uri,
                    "client_id": client_id,
                },
            )
        if resp.status_code != 200:
            raise ValueError("OIDC token exchange rejected by provider.")

        token_data = resp.json()
        id_token = token_data.get("id_token")
        if not isinstance(id_token, str) or not id_token:
            raise ValueError("OIDC provider response missing id_token.")

        claims = _decode_jwt_payload_unverified(id_token)
        now_ts = int(datetime.now(UTC).timestamp())
        if claims.get("iss") not in cfg["issuers"]:
            raise ValueError("OIDC issuer mismatch.")
        if claims.get("aud") != client_id:
            raise ValueError("OIDC audience mismatch.")
        exp = claims.get("exp")
        if not isinstance(exp, int) or exp <= now_ts:
            raise ValueError("OIDC ID token expired.")
        if claims.get("nonce") != expected_nonce:
            raise ValueError("OIDC nonce mismatch.")
        sub = claims.get("sub")
        if not isinstance(sub, str) or not sub:
            raise ValueError("OIDC subject missing.")

        email_verified_raw = claims.get("email_verified", False)
        email_verified = email_verified_raw is True or str(email_verified_raw).lower() == "true"
        return VerifiedOidcClaims(
            provider=provider,
            subject=sub,
            nonce=expected_nonce,
            email=claims.get("email") if isinstance(claims.get("email"), str) else None,
            email_verified=email_verified,
            display_name=(claims.get("name") if isinstance(claims.get("name"), str) else None),
        )
