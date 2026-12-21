"""Central registry importing all module ORM models for Alembic metadata discovery."""

from app.modules.admin.models import AuditLog
from app.modules.bookings.models import (
    Booking,
    BookingIdempotencyKey,
    BookingItem,
    OutboxEvent,
)
from app.modules.identity.models import (
    AccountDeletionRequest,
    Consent,
    MfaEnrollment,
    OidcAuthState,
    OtpChallenge,
    PlatformRole,
    RotatedRefreshToken,
    User,
    UserCredential,
    UserIdentity,
    UserSession,
)
from app.modules.notifications.models import (
    DevicePushToken,
    Notification,
    NotificationPreference,
    WaitlistEntry,
    WaitlistOffer,
)
from app.modules.payments.models import LedgerEntry, Payment, Refund
from app.modules.reviews.models import (
    Review,
    ReviewAppeal,
    ReviewModeration,
    ReviewReport,
    UserBlock,
)
from app.modules.scheduling.models import Break, ScheduleException, TimeOff, WorkingHour
from app.modules.services.models import (
    Service,
    ServiceCombination,
    ServiceCombinationItem,
    StaffService,
)
from app.modules.shops.models import (
    Shop,
    ShopMedia,
    ShopMembership,
    ShopReport,
    StaffInvitation,
    StaffProfile,
)
from app.modules.trust_loyalty.models import LoyaltyAccount, LoyaltyTransaction

__all__ = [
    "AccountDeletionRequest",
    "AuditLog",
    "Booking",
    "BookingIdempotencyKey",
    "BookingItem",
    "OutboxEvent",
    "Break",
    "Consent",
    "DevicePushToken",
    "LedgerEntry",
    "LoyaltyAccount",
    "LoyaltyTransaction",
    "MfaEnrollment",
    "Notification",
    "NotificationPreference",
    "OidcAuthState",
    "OtpChallenge",
    "Payment",
    "PlatformRole",
    "Refund",
    "Review",
    "ReviewAppeal",
    "ReviewModeration",
    "ReviewReport",
    "UserBlock",
    "RotatedRefreshToken",
    "ScheduleException",
    "Service",
    "ServiceCombination",
    "ServiceCombinationItem",
    "Shop",
    "ShopMedia",
    "ShopMembership",
    "ShopReport",
    "StaffInvitation",
    "StaffProfile",
    "StaffService",
    "TimeOff",
    "User",
    "UserCredential",
    "UserIdentity",
    "UserSession",
    "WaitlistEntry",
    "WaitlistOffer",
    "WorkingHour",
]
