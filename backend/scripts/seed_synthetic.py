"""Deterministic synthetic seed generator for local development and testing.

Never uses real user data or production PII. Refuses to run in production.
"""

import json
from dataclasses import asdict, dataclass

from app.core.config import AppEnv, get_settings


@dataclass(frozen=True)
class SyntheticShop:
    """Synthetic barber shop seed record."""

    slug: str
    name: str
    district: str
    timezone: str


@dataclass(frozen=True)
class SyntheticUser:
    """Synthetic user seed record using reserved test phone numbers."""

    role: str
    display_name: str
    phone_e164: str


def build_synthetic_dataset() -> dict[str, list[dict[str, str]]]:
    """Return a deterministic, PII-free synthetic dataset."""
    shops = [
        SyntheticShop(
            slug="demo-berber-kadikoy",
            name="Demo Berber Kadikoy",
            district="Kadikoy",
            timezone="Europe/Istanbul",
        ),
        SyntheticShop(
            slug="demo-berber-besiktas",
            name="Demo Berber Besiktas",
            district="Besiktas",
            timezone="Europe/Istanbul",
        ),
    ]
    users = [
        SyntheticUser(
            role="shop_owner",
            display_name="Ornek Isletme Sahibi",
            phone_e164="+905550000001",
        ),
        SyntheticUser(
            role="barber",
            display_name="Ornek Berber 1",
            phone_e164="+905550000002",
        ),
        SyntheticUser(
            role="customer",
            display_name="Ornek Musteri 1",
            phone_e164="+905550000003",
        ),
    ]
    return {
        "shops": [asdict(shop) for shop in shops],
        "users": [asdict(user) for user in users],
    }


def main() -> None:
    """Validate environment safety and print synthetic seed dataset."""
    settings = get_settings()
    if settings.app_env == AppEnv.PRODUCTION:
        raise RuntimeError("Synthetic seeding is forbidden in production")
    dataset = build_synthetic_dataset()
    print(json.dumps(dataset, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
