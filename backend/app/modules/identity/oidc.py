"""Google & Apple OIDC state, nonce, PKCE, and ID token verification primitives."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class VerifiedOidcClaims:
    """Verified identity claims extracted from a Google or Apple OIDC ID token."""

    provider: str
    subject: str
    nonce: str
    email: str | None
    email_verified: bool
    display_name: str | None = None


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
