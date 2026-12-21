"""Push and SMS provider abstractions with failure simulation for testing."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol
from uuid import uuid4


class InvalidPushTokenError(Exception):
    """Raised when a push provider reports an unregistered or invalid device token."""


class ProviderUnavailableError(Exception):
    """Raised when a notification provider is temporarily unavailable."""


class PushProvider(Protocol):
    """Protocol for mobile/web push notification providers (FCM/APNs)."""

    def send_push(
        self,
        *,
        token: str,
        platform: str,
        title: str,
        body: str,
        data: dict[str, Any] | None = None,
    ) -> str:
        """Deliver a push notification and return provider message ID."""


class NotificationSmsProvider(Protocol):
    """Protocol for transactional/marketing SMS notification providers."""

    def is_available(self) -> bool:
        """Return whether the SMS provider is currently healthy and enabled."""

    def send_sms(self, *, e164_phone: str, message: str) -> str:
        """Deliver an SMS message and return provider message ID."""


@dataclass(frozen=True)
class SentPushRecord:
    """Captured push notification for local/test verification."""

    token: str
    platform: str
    title: str
    body: str
    data: dict[str, Any]
    message_id: str


@dataclass(frozen=True)
class SentSmsRecord:
    """Captured SMS notification for local/test verification (no raw phone in logs)."""

    masked_phone: str
    message: str
    message_id: str


class InMemoryPushProvider:
    """Test/dev push provider supporting invalid-token and outage simulation."""

    def __init__(self) -> None:
        self.sent_messages: list[SentPushRecord] = []
        self.invalid_tokens: set[str] = set()
        self.unavailable: bool = False

    def send_push(
        self,
        *,
        token: str,
        platform: str,
        title: str,
        body: str,
        data: dict[str, Any] | None = None,
    ) -> str:
        if self.unavailable:
            raise ProviderUnavailableError("Push provider temporarily unavailable")
        if token in self.invalid_tokens:
            raise InvalidPushTokenError("Push token is unregistered or invalid")
        message_id = f"push-{uuid4()}"
        self.sent_messages.append(
            SentPushRecord(
                token=token,
                platform=platform,
                title=title,
                body=body,
                data=dict(data or {}),
                message_id=message_id,
            )
        )
        return message_id

    def clear(self) -> None:
        self.sent_messages.clear()
        self.invalid_tokens.clear()
        self.unavailable = False


class InMemoryNotificationSmsProvider:
    """Test/dev SMS provider supporting outage simulation."""

    def __init__(self) -> None:
        self.sent_messages: list[SentSmsRecord] = []
        self.available: bool = True

    def is_available(self) -> bool:
        return self.available

    def send_sms(self, *, e164_phone: str, message: str) -> str:
        if not self.available:
            raise ProviderUnavailableError("SMS provider temporarily unavailable")
        message_id = f"sms-{uuid4()}"
        masked = f"***{e164_phone[-4:]}" if len(e164_phone) >= 4 else "***"
        self.sent_messages.append(
            SentSmsRecord(
                masked_phone=masked,
                message=message,
                message_id=message_id,
            )
        )
        return message_id

    def clear(self) -> None:
        self.sent_messages.clear()
        self.available = True
