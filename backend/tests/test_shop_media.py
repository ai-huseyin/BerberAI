"""Unit tests for Phase 04 secure media validation, EXIF stripping, and signed URLs."""

from __future__ import annotations

import secrets
import struct
import zlib
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import pytest

from app.core.api_standards import AppAPIError
from app.modules.shops.media import (
    InMemoryObjectStorage,
    SignatureMalwareScanner,
    build_safe_storage_key,
    create_signed_media_url,
    validate_and_sanitize_media,
    verify_signed_media_url,
)


def _make_jpeg_with_exif_and_gps() -> bytes:
    # SOI + APP0 (JFIF) + APP1 (EXIF/GPS) + COM + SOF0 + SOS + scan + EOI
    app0_body = b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    app0 = b"\xff\xe0" + struct.pack(">H", len(app0_body) + 2) + app0_body

    exif_body = b"Exif\x00\x00GPSLatitude=41.0082N,GPSLongitude=28.9784E"
    app1 = b"\xff\xe1" + struct.pack(">H", len(exif_body) + 2) + exif_body

    com_body = b"CameraModel=SecretPhone"
    com = b"\xff\xfe" + struct.pack(">H", len(com_body) + 2) + com_body

    sof0_body = b"\x08\x00\x01\x00\x01\x01\x01\x11\x00"
    sof0 = b"\xff\xc0" + struct.pack(">H", len(sof0_body) + 2) + sof0_body

    sos = b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00\x7f\xff\xd9"
    return b"\xff\xd8" + app0 + app1 + com + sof0 + sos


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def _make_png_with_exif() -> bytes:
    ihdr = _png_chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
    exif = _png_chunk(b"eXIf", b"MM\x00*GPS=41.0,28.9")
    text = _png_chunk(b"tEXt", b"Author\x00PrivateUser")
    idat = _png_chunk(b"IDAT", zlib.compress(b"\x00\xff\x00\x00"))
    iend = _png_chunk(b"IEND", b"")
    return b"\x89PNG\r\n\x1a\n" + ihdr + exif + text + idat + iend


def _make_webp_with_exif() -> bytes:
    vp8 = b"VP8 " + struct.pack("<I", 4) + b"\x00\x00\x00\x00"
    exif_payload = b"GPS=41.0082,28.9784"
    padded_exif = exif_payload + (b"\x00" if len(exif_payload) % 2 else b"")
    exif = b"EXIF" + struct.pack("<I", len(exif_payload)) + padded_exif
    body = b"WEBP" + vp8 + exif
    return b"RIFF" + struct.pack("<I", len(body)) + body


def test_jpeg_png_webp_exif_and_gps_metadata_stripped() -> None:
    scanner = SignatureMalwareScanner()

    jpeg_raw = _make_jpeg_with_exif_and_gps()
    jpeg_clean, mime, ext = validate_and_sanitize_media(
        data=jpeg_raw,
        declared_mime_type="image/jpeg",
        media_type="cover",
        max_image_bytes=5_000_000,
        max_doc_bytes=10_000_000,
        scanner=scanner,
    )
    assert mime == "image/jpeg"
    assert ext == "jpg"
    assert b"GPSLatitude" not in jpeg_clean
    assert b"SecretPhone" not in jpeg_clean
    assert b"JFIF" in jpeg_clean
    assert jpeg_clean.startswith(b"\xff\xd8")
    assert jpeg_clean.endswith(b"\xff\xd9")

    png_raw = _make_png_with_exif()
    png_clean, mime_png, ext_png = validate_and_sanitize_media(
        data=png_raw,
        declared_mime_type="image/png",
        media_type="gallery",
        max_image_bytes=5_000_000,
        max_doc_bytes=10_000_000,
        scanner=scanner,
    )
    assert mime_png == "image/png"
    assert ext_png == "png"
    assert b"eXIf" not in png_clean
    assert b"PrivateUser" not in png_clean
    assert b"IHDR" in png_clean
    assert b"IDAT" in png_clean

    webp_raw = _make_webp_with_exif()
    webp_clean, mime_webp, ext_webp = validate_and_sanitize_media(
        data=webp_raw,
        declared_mime_type="image/webp",
        media_type="gallery",
        max_image_bytes=5_000_000,
        max_doc_bytes=10_000_000,
        scanner=scanner,
    )
    assert mime_webp == "image/webp"
    assert ext_webp == "webp"
    assert b"EXIF" not in webp_clean
    assert b"GPS=" not in webp_clean
    riff_size = struct.unpack("<I", webp_clean[4:8])[0]
    assert riff_size == len(webp_clean) - 8


def test_media_rejects_mime_mismatch_oversize_pdf_on_cover_and_malware() -> None:
    scanner = SignatureMalwareScanner()
    png_bytes = _make_png_with_exif()

    with pytest.raises(AppAPIError) as mismatch_err:
        validate_and_sanitize_media(
            data=png_bytes,
            declared_mime_type="image/jpeg",
            media_type="cover",
            max_image_bytes=5_000_000,
            max_doc_bytes=10_000_000,
            scanner=scanner,
        )
    assert mismatch_err.value.code == "MIME_SIGNATURE_MISMATCH"

    with pytest.raises(AppAPIError) as oversize_err:
        validate_and_sanitize_media(
            data=png_bytes,
            declared_mime_type="image/png",
            media_type="cover",
            max_image_bytes=10,
            max_doc_bytes=10_000_000,
            scanner=scanner,
        )
    assert oversize_err.value.code == "MEDIA_TOO_LARGE"

    pdf_bytes = b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\n"
    with pytest.raises(AppAPIError) as pdf_cover_err:
        validate_and_sanitize_media(
            data=pdf_bytes,
            declared_mime_type="application/pdf",
            media_type="cover",
            max_image_bytes=5_000_000,
            max_doc_bytes=10_000_000,
            scanner=scanner,
        )
    assert pdf_cover_err.value.code == "UNSUPPORTED_MEDIA_TYPE"

    # PDF is allowed for verification_doc
    doc_clean, doc_mime, doc_ext = validate_and_sanitize_media(
        data=pdf_bytes,
        declared_mime_type="application/pdf",
        media_type="verification_doc",
        max_image_bytes=5_000_000,
        max_doc_bytes=10_000_000,
        scanner=scanner,
    )
    assert doc_clean == pdf_bytes
    assert doc_mime == "application/pdf"
    assert doc_ext == "pdf"

    # EICAR embedded inside JPEG fails malware scan
    malicious_jpeg = _make_jpeg_with_exif_and_gps() + (
        b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
    )
    with pytest.raises(AppAPIError) as malware_err:
        validate_and_sanitize_media(
            data=malicious_jpeg,
            declared_mime_type="image/jpeg",
            media_type="gallery",
            max_image_bytes=5_000_000,
            max_doc_bytes=10_000_000,
            scanner=scanner,
        )
    assert malware_err.value.code == "MEDIA_MALWARE_DETECTED"


def test_safe_storage_key_object_storage_and_signed_urls() -> None:
    shop_id = uuid4()
    key = build_safe_storage_key(shop_id, "cover", "jpg")
    assert key.startswith(f"shops/{shop_id}/cover/")
    assert key.endswith(".jpg")
    assert ".." not in key

    storage = InMemoryObjectStorage()
    storage.put_object(key, b"clean-bytes", content_type="image/jpeg")
    assert storage.get_object(key) == (b"clean-bytes", "image/jpeg")

    secret = secrets.token_hex(16)
    url, _ = create_signed_media_url(storage_key=key, secret=secret, ttl_seconds=300)
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    exp = int(qs["exp"][0])
    sig = qs["sig"][0]

    verify_signed_media_url(storage_key=key, expires_ts=exp, signature=sig, secret=secret)

    with pytest.raises(AppAPIError) as tampered_err:
        verify_signed_media_url(storage_key=key, expires_ts=exp, signature="0" * 64, secret=secret)
    assert tampered_err.value.code == "INVALID_MEDIA_SIGNATURE"

    expired_ts = int(datetime.now(UTC).timestamp()) - 10
    with pytest.raises(AppAPIError) as expired_err:
        verify_signed_media_url(
            storage_key=key, expires_ts=expired_ts, signature=sig, secret=secret
        )
    assert expired_err.value.code == "SIGNED_URL_EXPIRED"
