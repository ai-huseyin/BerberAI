"""AES-256-GCM field-level encryption at rest for sensitive PII (phone, IBAN, address)."""

from __future__ import annotations

import base64
import hashlib
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_KEY_VERSION_PREFIX = "v1:"
_NONCE_BYTES = 12


def _derive_aes256_key(master_secret: str) -> bytes:
    """Derive a 256-bit (32-byte) AES key deterministically from the configured secret."""
    return hashlib.sha256(master_secret.encode("utf-8")).digest()


def encrypt_pii_value(plaintext: str, *, secret: str, aad: str | None = None) -> str:
    """Encrypt a sensitive string using AES-256-GCM with a random 96-bit nonce."""
    key = _derive_aes256_key(secret)
    nonce = os.urandom(_NONCE_BYTES)
    aad_bytes = aad.encode("utf-8") if aad else None
    ciphertext = AESGCM(key).encrypt(nonce, plaintext.encode("utf-8"), aad_bytes)
    payload = base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")
    return f"{_KEY_VERSION_PREFIX}{payload}"


def decrypt_pii_value(token: str, *, secret: str, aad: str | None = None) -> str:
    """Decrypt an AES-256-GCM encrypted PII value."""
    if not token.startswith(_KEY_VERSION_PREFIX):
        raise ValueError("Unsupported encrypted PII version prefix.")
    raw = base64.urlsafe_b64decode(token[len(_KEY_VERSION_PREFIX) :].encode("ascii"))
    if len(raw) <= _NONCE_BYTES:
        raise ValueError("Malformed encrypted PII payload.")
    nonce, ciphertext = raw[:_NONCE_BYTES], raw[_NONCE_BYTES:]
    key = _derive_aes256_key(secret)
    aad_bytes = aad.encode("utf-8") if aad else None
    plaintext = AESGCM(key).decrypt(nonce, ciphertext, aad_bytes)
    return plaintext.decode("utf-8")
