"""SMS sender abstraction for OTP delivery."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class SmsSender(Protocol):
    """Protocol for SMS provider adapters."""

    def send_otp(self, *, e164_phone: str, code: str, purpose: str) -> None:
        """Deliver an OTP code to the normalized E.164 phone number."""


@dataclass(frozen=True)
class SentOtpMessage:
    """Captured SMS message for local/test verification."""

    e164_phone: str
    code: str
    purpose: str


class InMemorySmsSender:
    """Test/dev SMS sender that captures messages in memory without logging secrets."""

    def __init__(self) -> None:
        self.sent_messages: list[SentOtpMessage] = []

    def send_otp(self, *, e164_phone: str, code: str, purpose: str) -> None:
        self.sent_messages.append(
            SentOtpMessage(e164_phone=e164_phone, code=code, purpose=purpose)
        )

    def clear(self) -> None:
        self.sent_messages.clear()
