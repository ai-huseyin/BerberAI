"""Role/permission matrix, tenant isolation, MFA step-up, and BOLA/IDOR tests."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, status
from sqlalchemy import text

from app.core.api_standards import AppAPIError
from app.modules.identity.dependencies import AuthContext, get_auth_context
from app.modules.identity.models import PlatformRole
from app.modules.identity.security import generate_totp_code
from app.modules.shops.models import ShopMembership
from tests.identity_test_helpers import IdentityTestHarness, create_identity_test_harness


def _create_user_via_otp(
    h: IdentityTestHarness, phone: str, device_id: str = "dev"
) -> tuple[UUID, str]:
    req = h.client.post(
        "/api/v1/auth/otp/request",
        json={"phone": phone, "device_id": device_id},
    )
    assert req.status_code == 200
    code = h.sms_sender.sent_messages[-1].code
    ver = h.client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": req.json()["challenge_id"], "code": code, "device_id": device_id},
    )
    assert ver.status_code == 200
    data = ver.json()
    return UUID(data["user_id"]), str(data["access_token"])


def test_role_permission_matrix_and_tenant_isolation() -> None:
    h = create_identity_test_harness()

    customer_id, customer_tok = _create_user_via_otp(h, "+905551000001", "d-cust")
    owner_id, owner_tok = _create_user_via_otp(h, "+905551000002", "d-own")
    manager_id, manager_tok = _create_user_via_otp(h, "+905551000003", "d-mgr")
    barber_id, barber_tok = _create_user_via_otp(h, "+905551000004", "d-stf")
    support_id, support_tok = _create_user_via_otp(h, "+905551000005", "d-sup")
    admin_id, admin_tok = _create_user_via_otp(h, "+905551000006", "d-adm")

    shop_a = uuid4()
    shop_b = uuid4()

    with h.session_factory() as db:
        db.execute(
            text("INSERT INTO shops (id, owner_user_id, name, slug) VALUES (:id, :own, :n, :s)"),
            {"id": shop_a.hex, "own": owner_id.hex, "n": "Shop A", "s": "shop-a"},
        )
        db.execute(
            text("INSERT INTO shops (id, owner_user_id, name, slug) VALUES (:id, :own, :n, :s)"),
            {"id": shop_b.hex, "own": customer_id.hex, "n": "Shop B", "s": "shop-b"},
        )
        db.add_all(
            [
                ShopMembership(shop_id=shop_a, user_id=owner_id, role="owner", status="active"),
                ShopMembership(shop_id=shop_a, user_id=manager_id, role="manager", status="active"),
                ShopMembership(shop_id=shop_a, user_id=barber_id, role="staff", status="active"),
                PlatformRole(user_id=support_id, role="support"),
                PlatformRole(user_id=admin_id, role="platform_admin"),
            ]
        )
        db.commit()

    # 1. Shop staff check matrix on shop_a
    for tok, expected in [
        (customer_tok, 403),
        (owner_tok, 200),
        (manager_tok, 200),
        (barber_tok, 200),
        (support_tok, 403),
        (admin_tok, 403),
    ]:
        r = h.client.get(
            f"/api/v1/auth/rbac/shops/{shop_a}/staff-check",
            headers={"Authorization": f"Bearer {tok}"},
        )
        assert r.status_code == expected

    # 2. Cross-tenant check: owner of shop_a denied access to shop_b
    cross = h.client.get(
        f"/api/v1/auth/rbac/shops/{shop_b}/staff-check",
        headers={"Authorization": f"Bearer {owner_tok}"},
    )
    assert cross.status_code == 403
    assert cross.json()["error"]["code"] == "SHOP_ACCESS_DENIED"

    # 3. Owner sensitive action requires MFA step-up
    no_step = h.client.get(
        f"/api/v1/auth/rbac/shops/{shop_a}/owner-sensitive-check",
        headers={"Authorization": f"Bearer {owner_tok}"},
    )
    assert no_step.status_code == 403
    assert no_step.json()["error"]["code"] == "STEP_UP_REQUIRED"

    # Manager cannot call owner-sensitive-check even if authenticated
    mgr_denied = h.client.get(
        f"/api/v1/auth/rbac/shops/{shop_a}/owner-sensitive-check",
        headers={"Authorization": f"Bearer {manager_tok}"},
    )
    assert mgr_denied.status_code == 403

    # Enroll + verify MFA for owner -> step-up succeeds
    own_enroll = h.client.post(
        "/api/v1/auth/mfa/enroll", headers={"Authorization": f"Bearer {owner_tok}"}
    )
    own_code = generate_totp_code(own_enroll.json()["totp_secret"])
    own_step = h.client.post(
        "/api/v1/auth/mfa/verify",
        json={"code": own_code},
        headers={"Authorization": f"Bearer {owner_tok}"},
    )
    assert own_step.status_code == 200
    owner_ok = h.client.get(
        f"/api/v1/auth/rbac/shops/{shop_a}/owner-sensitive-check",
        headers={"Authorization": f"Bearer {own_step.json()['access_token']}"},
    )
    assert owner_ok.status_code == 200

    # 4. Support check matrix
    for tok, expected in [
        (customer_tok, 403),
        (owner_tok, 403),
        (support_tok, 200),
        (admin_tok, 200),
    ]:
        r = h.client.get(
            "/api/v1/auth/rbac/support-check",
            headers={"Authorization": f"Bearer {tok}"},
        )
        assert r.status_code == expected

    # 5. Platform admin check requires active MFA + step-up
    adm_no_mfa = h.client.get(
        "/api/v1/auth/rbac/admin-check",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert adm_no_mfa.status_code == 403
    assert adm_no_mfa.json()["error"]["code"] == "MFA_REQUIRED"

    adm_enroll = h.client.post(
        "/api/v1/auth/mfa/enroll", headers={"Authorization": f"Bearer {admin_tok}"}
    )
    adm_code = generate_totp_code(adm_enroll.json()["totp_secret"])
    adm_step = h.client.post(
        "/api/v1/auth/mfa/verify",
        json={"code": adm_code},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert adm_step.status_code == 200
    adm_ok = h.client.get(
        "/api/v1/auth/rbac/admin-check",
        headers={"Authorization": f"Bearer {adm_step.json()['access_token']}"},
    )
    assert adm_ok.status_code == 200


def test_bola_idor_isolation_across_sessions_and_domain_records() -> None:
    h = create_identity_test_harness()
    user_a_id, tok_a = _create_user_via_otp(h, "+905552000001", "dev-a")
    user_b_id, tok_b = _create_user_via_otp(h, "+905552000002", "dev-b")

    # 1. User A cannot revoke User B's session
    b_sessions = h.client.get(
        "/api/v1/auth/sessions", headers={"Authorization": f"Bearer {tok_b}"}
    ).json()
    b_session_id = b_sessions[0]["id"]
    idor_del = h.client.delete(
        f"/api/v1/auth/sessions/{b_session_id}",
        headers={"Authorization": f"Bearer {tok_a}"},
    )
    assert idor_del.status_code == 404

    # 2. User A cannot confirm User B's phone change challenge
    b_pc = h.client.post(
        "/api/v1/auth/phone/change/request",
        json={"new_phone": "+905552000099", "device_id": "dev-b"},
        headers={"Authorization": f"Bearer {tok_b}"},
    )
    assert b_pc.status_code == 200
    b_code = h.sms_sender.sent_messages[-1].code
    idor_pc = h.client.post(
        "/api/v1/auth/phone/change/confirm",
        json={"challenge_id": b_pc.json()["challenge_id"], "code": b_code},
        headers={"Authorization": f"Bearer {tok_a}"},
    )
    assert idor_pc.status_code == 403

    # 3. User A cannot execute User B's account deletion request
    b_del = h.client.post(
        "/api/v1/auth/account/delete-request",
        json={"reason": "test"},
        headers={"Authorization": f"Bearer {tok_b}"},
    )
    assert b_del.status_code == 202
    idor_acc = h.client.post(
        f"/api/v1/auth/account/delete-confirm/{b_del.json()['request_id']}",
        headers={"Authorization": f"Bearer {tok_a}"},
    )
    assert idor_acc.status_code == 404

    # 4. BOLA/IDOR checks on booking, review, and payment records
    booking_owners = {str(uuid4()): user_b_id}
    review_owners = {str(uuid4()): user_b_id}
    payment_owners = {str(uuid4()): user_b_id}
    booking_id = next(iter(booking_owners))
    review_id = next(iter(review_owners))
    payment_id = next(iter(payment_owners))

    idor_router = APIRouter(prefix="/api/v1/idor-test")

    def _assert_owner(resource_owner: UUID | None, auth: AuthContext) -> None:
        if resource_owner is None or resource_owner != auth.user.id:
            raise AppAPIError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="FORBIDDEN",
                message="You do not have access to this resource.",
            )

    @idor_router.get("/bookings/{item_id}")
    def read_booking(
        item_id: str, auth: Annotated[AuthContext, Depends(get_auth_context)]
    ) -> dict[str, str]:
        _assert_owner(booking_owners.get(item_id), auth)
        return {"id": item_id}

    @idor_router.get("/reviews/{item_id}")
    def read_review(
        item_id: str, auth: Annotated[AuthContext, Depends(get_auth_context)]
    ) -> dict[str, str]:
        _assert_owner(review_owners.get(item_id), auth)
        return {"id": item_id}

    @idor_router.get("/payments/{item_id}")
    def read_payment(
        item_id: str, auth: Annotated[AuthContext, Depends(get_auth_context)]
    ) -> dict[str, str]:
        _assert_owner(payment_owners.get(item_id), auth)
        return {"id": item_id}

    h.app.include_router(idor_router)

    # Owner B can access their own records
    for path in (
        f"/api/v1/idor-test/bookings/{booking_id}",
        f"/api/v1/idor-test/reviews/{review_id}",
        f"/api/v1/idor-test/payments/{payment_id}",
    ):
        ok_resp = h.client.get(path, headers={"Authorization": f"Bearer {tok_b}"})
        assert ok_resp.status_code == 200

        # User A changing ID to User B's record is blocked with 403
        bad_resp = h.client.get(path, headers={"Authorization": f"Bearer {tok_a}"})
        assert bad_resp.status_code == 403
        assert user_a_id != user_b_id
