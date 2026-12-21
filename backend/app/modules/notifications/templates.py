"""Notification message templates for transactional and marketing messages."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

NotificationCategory = Literal["transactional", "marketing"]


@dataclass(frozen=True)
class NotificationTemplate:
    """Definition of a notification template with category and SMS fallback policy."""

    key: str
    category: NotificationCategory
    sms_fallback_eligible: bool
    title_template: str
    body_template: str
    sms_template: str

    def render(self, context: dict[str, Any] | None = None) -> RenderedTemplate:
        ctx = _SafeDict(context or {})
        return RenderedTemplate(
            key=self.key,
            category=self.category,
            sms_fallback_eligible=self.sms_fallback_eligible,
            title=self.title_template.format_map(ctx),
            body=self.body_template.format_map(ctx),
            sms_body=self.sms_template.format_map(ctx),
        )


@dataclass(frozen=True)
class RenderedTemplate:
    """Rendered notification copy ready for push or SMS delivery."""

    key: str
    category: NotificationCategory
    sms_fallback_eligible: bool
    title: str
    body: str
    sms_body: str


class _SafeDict(dict[str, Any]):
    def __missing__(self, key: str) -> str:
        return ""


TEMPLATES: dict[str, NotificationTemplate] = {
    "booking_created": NotificationTemplate(
        key="booking_created",
        category="transactional",
        sms_fallback_eligible=False,
        title_template="Randevu talebiniz alındı",
        body_template="{shop_name} için {local_time} saatli randevu talebiniz oluşturuldu.",
        sms_template="{shop_name} randevu talebiniz alindi ({local_time}).",
    ),
    "booking_confirmed": NotificationTemplate(
        key="booking_confirmed",
        category="transactional",
        sms_fallback_eligible=True,
        title_template="Randevunuz onaylandı",
        body_template="{shop_name} randevunuz {local_time} için onaylandı.",
        sms_template="{shop_name} randevunuz {local_time} icin onaylandi.",
    ),
    "booking_rejected": NotificationTemplate(
        key="booking_rejected",
        category="transactional",
        sms_fallback_eligible=True,
        title_template="Randevu talebi reddedildi",
        body_template="{shop_name} randevu talebiniz onaylanamadı. {reason}",
        sms_template="{shop_name} randevu talebiniz reddedildi.",
    ),
    "booking_cancelled_by_customer": NotificationTemplate(
        key="booking_cancelled_by_customer",
        category="transactional",
        sms_fallback_eligible=True,
        title_template="Randevu iptal edildi",
        body_template="{shop_name} {local_time} randevusu müşteri tarafından iptal edildi.",
        sms_template="{shop_name} {local_time} randevusu iptal edildi.",
    ),
    "booking_cancelled_by_shop": NotificationTemplate(
        key="booking_cancelled_by_shop",
        category="transactional",
        sms_fallback_eligible=True,
        title_template="İşletme randevuyu iptal etti",
        body_template="{shop_name} {local_time} randevunuz işletme tarafından iptal edildi.",
        sms_template="{shop_name} {local_time} randevunuz isletme tarafindan iptal edildi.",
    ),
    "booking_expired": NotificationTemplate(
        key="booking_expired",
        category="transactional",
        sms_fallback_eligible=False,
        title_template="Randevu onay süresi doldu",
        body_template="{shop_name} randevu talebinizin onay süresi dolduğu için iptal edildi.",
        sms_template="{shop_name} randevu talebinizin suresi doldu.",
    ),
    "booking_rescheduled": NotificationTemplate(
        key="booking_rescheduled",
        category="transactional",
        sms_fallback_eligible=True,
        title_template="Randevunuz güncellendi",
        body_template="{shop_name} randevunuz yeni saate taşındı: {local_time}.",
        sms_template="{shop_name} randevunuz {local_time} olarak guncellendi.",
    ),
    "booking_reminder_2h": NotificationTemplate(
        key="booking_reminder_2h",
        category="transactional",
        sms_fallback_eligible=True,
        title_template="Yaklaşan randevu hatırlatması",
        body_template="{shop_name} randevunuza 2 saat kaldı ({local_time} {timezone}).",
        sms_template="Hatirlatma: {shop_name} randevunuz {local_time} ({timezone}).",
    ),
    "waitlist_offered": NotificationTemplate(
        key="waitlist_offered",
        category="transactional",
        sms_fallback_eligible=True,
        title_template="Bekleme listesi boşluğu açıldı",
        body_template=(
            "{shop_name} için {local_time} saatinde yer açıldı! {expires_at} kadar onaylayın."
        ),
        sms_template="{shop_name} icin {local_time} saatinde yer acildi! Hemen onaylayin.",
    ),
    "waitlist_offer_expired": NotificationTemplate(
        key="waitlist_offer_expired",
        category="transactional",
        sms_fallback_eligible=False,
        title_template="Bekleme listesi teklif süresi doldu",
        body_template="{shop_name} için {local_time} teklifinin süresi doldu.",
        sms_template="{shop_name} bekleme listesi teklif suresi doldu.",
    ),
    "payment_captured": NotificationTemplate(
        key="payment_captured",
        category="transactional",
        sms_fallback_eligible=False,
        title_template="Ödemeniz alındı",
        body_template="{amount} tutarındaki ödemeniz başarıyla alındı.",
        sms_template="{amount} tutarindaki odemeniz alindi.",
    ),
    "payment_refunded": NotificationTemplate(
        key="payment_refunded",
        category="transactional",
        sms_fallback_eligible=True,
        title_template="İadeniz işleme alındı",
        body_template="{amount} tutarındaki iadeniz başlatıldı.",
        sms_template="{amount} tutarindaki iadeniz baslatildi.",
    ),
    "marketing_campaign": NotificationTemplate(
        key="marketing_campaign",
        category="marketing",
        sms_fallback_eligible=False,
        title_template="{title}",
        body_template="{body}",
        sms_template="{body}",
    ),
}


def render_template(template_key: str, context: dict[str, Any] | None = None) -> RenderedTemplate:
    """Render a registered notification template by key."""
    template = TEMPLATES.get(template_key)
    if template is None:
        raise ValueError(f"Unknown notification template: {template_key}")
    return template.render(context)
