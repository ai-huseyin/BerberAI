"""Secure shop media validation, EXIF/GPS stripping, malware scanning, and signed URLs."""

from __future__ import annotations

import hashlib
import hmac
import struct
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol
from urllib.parse import quote
from uuid import UUID, uuid4

from fastapi import status

from app.core.api_standards import AppAPIError

IMAGE_MIME_TO_EXT: dict[str, str] = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}
DOC_MIME_TO_EXT: dict[str, str] = {
    **IMAGE_MIME_TO_EXT,
    "application/pdf": "pdf",
}

_EICAR_SIGNATURE = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
_SUSPICIOUS_MARKERS = (
    _EICAR_SIGNATURE,
    b"<?php",
    b"<script",
    b"<SCRIPT",
    b"\x7fELF",
)

# JPEG markers that carry EXIF, GPS, XMP, IPTC, or comments
_JPEG_STRIP_MARKERS = {0xE1, 0xE2, 0xEC, 0xED, 0xEE, 0xFE}
# Standalone JPEG markers without a 2-byte length field
_JPEG_STANDALONE_MARKERS = {0x00, 0x01, 0xD0, 0xD1, 0xD2, 0xD3, 0xD4, 0xD5, 0xD6, 0xD7, 0xD8, 0xD9}

# PNG chunks to strip (EXIF, text comments, timestamps)
_PNG_STRIP_CHUNKS = {b"eXIf", b"tEXt", b"zTXt", b"iTXt", b"tIME", b"pHYs"}


class MalwareScanner(Protocol):
    """Port for scanning uploaded media bytes before storage."""

    def scan(self, data: bytes, *, mime_type: str) -> None:
        """Raise AppAPIError if malware or suspicious payload is detected."""


class SignatureMalwareScanner:
    """Built-in signature scanner rejecting EICAR, executables, and embedded scripts."""

    def scan(self, data: bytes, *, mime_type: str) -> None:
        _ = mime_type
        if data.startswith(b"MZ"):
            raise AppAPIError(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                code="MEDIA_MALWARE_DETECTED",
                message="Uploaded file failed security scan.",
            )
        for marker in _SUSPICIOUS_MARKERS:
            if marker in data:
                raise AppAPIError(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    code="MEDIA_MALWARE_DETECTED",
                    message="Uploaded file failed security scan.",
                )


class ObjectStorage(Protocol):
    """Port for object storage backends (S3/MinIO in production, in-memory in tests)."""

    def put_object(self, key: str, data: bytes, *, content_type: str) -> None:
        """Persist binary object under key."""

    def get_object(self, key: str) -> tuple[bytes, str] | None:
        """Retrieve (data, content_type) for key, or None if missing."""

    def delete_object(self, key: str) -> None:
        """Delete object if it exists."""


@dataclass
class _StoredObject:
    data: bytes
    content_type: str


class InMemoryObjectStorage:
    """Thread-safe-enough in-memory object storage for local development and tests."""

    def __init__(self) -> None:
        self._objects: dict[str, _StoredObject] = {}

    def put_object(self, key: str, data: bytes, *, content_type: str) -> None:
        self._objects[key] = _StoredObject(data=data, content_type=content_type)

    def get_object(self, key: str) -> tuple[bytes, str] | None:
        obj = self._objects.get(key)
        if obj is None:
            return None
        return obj.data, obj.content_type

    def delete_object(self, key: str) -> None:
        self._objects.pop(key, None)


def detect_mime_from_signature(data: bytes) -> str | None:
    """Detect actual MIME type from file magic bytes."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    return None


def strip_jpeg_metadata(data: bytes) -> bytes:
    """Strip APP1/APP2/APP12-14/COM (EXIF, GPS, XMP, comments) segments from JPEG bytes."""
    if not data.startswith(b"\xff\xd8"):
        raise ValueError("Invalid JPEG header")
    out = bytearray(b"\xff\xd8")
    pos = 2
    length = len(data)
    while pos < length:
        if data[pos] != 0xFF:
            # Unexpected non-marker byte; copy remainder safely
            out.extend(data[pos:])
            break
        while pos < length and data[pos] == 0xFF:
            pos += 1
        if pos >= length:
            break
        marker = data[pos]
        pos += 1
        if marker in _JPEG_STANDALONE_MARKERS:
            out.extend((0xFF, marker))
            if marker == 0xD9:  # EOI
                break
            continue
        if marker == 0xDA:  # SOS: copy header + entropy-coded scan data to end
            out.extend((0xFF, marker))
            out.extend(data[pos:])
            break
        if pos + 2 > length:
            break
        seg_len = struct.unpack(">H", data[pos : pos + 2])[0]
        if seg_len < 2 or pos + seg_len > length:
            raise ValueError("Malformed JPEG segment length")
        if marker not in _JPEG_STRIP_MARKERS:
            out.extend((0xFF, marker))
            out.extend(data[pos : pos + seg_len])
        pos += seg_len
    return bytes(out)


def strip_png_metadata(data: bytes) -> bytes:
    """Strip eXIf, tEXt, zTXt, iTXt, tIME, and pHYs chunks from PNG bytes."""
    sig = b"\x89PNG\r\n\x1a\n"
    if not data.startswith(sig):
        raise ValueError("Invalid PNG header")
    out = bytearray(sig)
    pos = len(sig)
    total = len(data)
    while pos + 8 <= total:
        chunk_len = struct.unpack(">I", data[pos : pos + 4])[0]
        chunk_type = data[pos + 4 : pos + 8]
        chunk_end = pos + 12 + chunk_len
        if chunk_end > total:
            raise ValueError("Malformed PNG chunk length")
        if chunk_type not in _PNG_STRIP_CHUNKS:
            out.extend(data[pos:chunk_end])
        pos = chunk_end
        if chunk_type == b"IEND":
            break
    return bytes(out)


def strip_webp_metadata(data: bytes) -> bytes:
    """Strip EXIF and XMP chunks from WebP RIFF container."""
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        raise ValueError("Invalid WebP header")
    body = bytearray(b"WEBP")
    pos = 12
    total = len(data)
    while pos + 8 <= total:
        chunk_id = data[pos : pos + 4]
        chunk_size = struct.unpack("<I", data[pos + 4 : pos + 8])[0]
        padded_size = chunk_size + (chunk_size % 2)
        chunk_end = pos + 8 + padded_size
        if chunk_end > total:
            raise ValueError("Malformed WebP chunk")
        if chunk_id not in (b"EXIF", b"XMP "):
            body.extend(data[pos:chunk_end])
        pos = chunk_end
    return b"RIFF" + struct.pack("<I", len(body)) + bytes(body)


def strip_image_metadata(data: bytes, mime_type: str) -> bytes:
    """Remove EXIF, GPS, XMP, and text metadata from supported image formats."""
    try:
        if mime_type == "image/jpeg":
            return strip_jpeg_metadata(data)
        if mime_type == "image/png":
            return strip_png_metadata(data)
        if mime_type == "image/webp":
            return strip_webp_metadata(data)
    except ValueError as exc:
        raise AppAPIError(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="INVALID_MEDIA_FILE",
            message="Uploaded image container is malformed.",
        ) from exc
    return data


def validate_and_sanitize_media(
    *,
    data: bytes,
    declared_mime_type: str,
    media_type: str,
    max_image_bytes: int,
    max_doc_bytes: int,
    scanner: MalwareScanner,
) -> tuple[bytes, str, str]:
    """Validate signature, MIME, size, malware, and strip EXIF/GPS metadata.

    Returns (sanitized_bytes, verified_mime_type, file_extension).
    """
    if not data:
        raise AppAPIError(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="EMPTY_MEDIA_FILE",
            message="Uploaded file cannot be empty.",
        )

    allowed_map = DOC_MIME_TO_EXT if media_type == "verification_doc" else IMAGE_MIME_TO_EXT
    normalized_declared = declared_mime_type.split(";")[0].strip().lower()
    if normalized_declared not in allowed_map:
        raise AppAPIError(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="UNSUPPORTED_MEDIA_TYPE",
            message=f"MIME type '{normalized_declared}' is not allowed for {media_type}.",
        )

    max_size = max_doc_bytes if media_type == "verification_doc" else max_image_bytes
    if len(data) > max_size:
        raise AppAPIError(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            code="MEDIA_TOO_LARGE",
            message=f"Uploaded file exceeds maximum allowed size of {max_size} bytes.",
        )

    detected_mime = detect_mime_from_signature(data)
    if detected_mime is None or detected_mime != normalized_declared:
        raise AppAPIError(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="MIME_SIGNATURE_MISMATCH",
            message="File signature does not match declared MIME type.",
        )

    scanner.scan(data, mime_type=detected_mime)
    sanitized = strip_image_metadata(data, detected_mime)
    return sanitized, detected_mime, allowed_map[detected_mime]


def build_safe_storage_key(shop_id: UUID, media_type: str, ext: str) -> str:
    """Generate an opaque, path-traversal-safe object storage key."""
    return f"shops/{shop_id}/{media_type}/{uuid4().hex}.{ext}"


def _sign_media_payload(storage_key: str, expires_ts: int, secret: str) -> str:
    msg = f"{storage_key}:{expires_ts}".encode()
    return hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def create_signed_media_url(
    *,
    storage_key: str,
    secret: str,
    ttl_seconds: int,
    base_path: str = "/api/v1/media/signed",
) -> tuple[str, datetime]:
    """Create a time-limited HMAC-SHA256 signed URL for object storage access."""
    expires_at = datetime.now(UTC) + timedelta(seconds=ttl_seconds)
    expires_ts = int(expires_at.timestamp())
    sig = _sign_media_payload(storage_key, expires_ts, secret)
    encoded_key = quote(storage_key, safe="/")
    return f"{base_path}/{encoded_key}?exp={expires_ts}&sig={sig}", expires_at


def verify_signed_media_url(
    *,
    storage_key: str,
    expires_ts: int,
    signature: str,
    secret: str,
) -> None:
    """Verify signed URL signature and expiry in constant time."""
    if expires_ts < int(datetime.now(UTC).timestamp()):
        raise AppAPIError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="SIGNED_URL_EXPIRED",
            message="Media access URL has expired.",
        )
    expected = _sign_media_payload(storage_key, expires_ts, secret)
    if not hmac.compare_digest(expected, signature):
        raise AppAPIError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="INVALID_MEDIA_SIGNATURE",
            message="Media access signature is invalid.",
        )
