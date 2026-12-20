import 'package:barber_platform_mobile/core/auth/secure_token_storage.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/features/auth/auth_models.dart';
import 'package:barber_platform_mobile/features/barber/barber_calendar_screen.dart';
import 'package:barber_platform_mobile/features/barber/barber_management_hub_screen.dart';
import 'package:barber_platform_mobile/features/barber/barber_repository.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_fakes.dart';

void main() {
  testWidgets(
      'BarberCalendarScreen displays status badges with text+icon and confirms/completes bookings',
      (tester) async {
    var status = 'pending_confirmation';
    final storage = InMemorySecureTokenStorage(
      const AuthTokenPair(
        accessToken: 'barber-tok',
        refreshToken: 'barber-ref',
        sessionId: 'barber-sess',
      ),
    );
    final transport = FakeApiTransport((method, uri, headers, body) async {
      if (method == 'GET' && uri.path == '/api/v1/shops/shop-1/members') {
        return jsonResponse([
          {
            'membership_id': 'm-1',
            'user_id': 'u-1',
            'role': 'owner',
            'status': 'active',
            'staff_profile_id': 'staff-1',
            'display_name': 'Kemal Usta',
          },
        ]);
      }
      if (method == 'GET' && uri.path == '/api/v1/shops/shop-1/bookings') {
        return jsonResponse({
          'items': [
            {
              'id': 'bk-10',
              'shop_id': 'shop-1',
              'staff_profile_id': 'staff-1',
              'staff_display_name_snapshot': 'Kemal Usta',
              'status': status,
              'start_at': '2026-12-21T09:00:00Z',
              'end_at': '2026-12-21T09:30:00Z',
              'shop_timezone': 'Europe/Istanbul',
              'total_service_minutes': 30,
              'subtotal': {'amount': '250.00', 'currency': 'TRY'},
              'items': [],
            },
          ],
        });
      }
      if (method == 'POST' && uri.path == '/api/v1/bookings/bk-10/confirm') {
        status = 'confirmed';
        return jsonResponse({
          'id': 'bk-10',
          'shop_id': 'shop-1',
          'staff_profile_id': 'staff-1',
          'status': status,
          'start_at': '2026-12-21T09:00:00Z',
          'end_at': '2026-12-21T09:30:00Z',
          'shop_timezone': 'Europe/Istanbul',
          'total_service_minutes': 30,
          'subtotal': {'amount': '250.00', 'currency': 'TRY'},
          'items': [],
        });
      }
      if (method == 'POST' && uri.path == '/api/v1/bookings/bk-10/complete') {
        status = 'completed';
        return jsonResponse({
          'id': 'bk-10',
          'shop_id': 'shop-1',
          'staff_profile_id': 'staff-1',
          'status': status,
          'start_at': '2026-12-21T09:00:00Z',
          'end_at': '2026-12-21T09:30:00Z',
          'shop_timezone': 'Europe/Istanbul',
          'total_service_minutes': 30,
          'subtotal': {'amount': '250.00', 'currency': 'TRY'},
          'items': [],
        });
      }
      return jsonResponse({}, statusCode: 404);
    });

    final repo = BarberRepository(
      apiClient: ApiClient(
        baseUrl: 'https://staging.example.com',
        tokenStorage: storage,
        transport: transport,
      ),
    );
    const ownerMembership = ShopMembershipSummary(
      membershipId: 'm-1',
      shopId: 'shop-1',
      shopName: 'Kadıköy Makas',
      shopSlug: 'kadikoy-makas',
      role: 'owner',
      status: 'active',
    );

    await tester.pumpWidget(
      MaterialApp(
        home: BarberCalendarScreen(
          membership: ownerMembership,
          repository: repo,
          targetDate: DateTime(2026, 12, 21),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('barber-staff-filter')), findsOneWidget);
    expect(find.byKey(const Key('confirm-btn-bk-10')), findsOneWidget);

    await tester.tap(find.byKey(const Key('confirm-btn-bk-10')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('complete-btn-bk-10')), findsOneWidget);

    await tester.tap(find.byKey(const Key('complete-btn-bk-10')));
    await tester.pumpAndSettle();
    expect(find.text('Tamamlandı'), findsOneWidget);

    // Role gating in management hub: staff cannot see shop/service management.
    const staffMembership = ShopMembershipSummary(
      membershipId: 'm-2',
      shopId: 'shop-1',
      shopName: 'Kadıköy Makas',
      shopSlug: 'kadikoy-makas',
      role: 'staff',
      status: 'active',
    );
    await tester.pumpWidget(
      const MaterialApp(
        home: BarberManagementHubScreen(membership: staffMembership),
      ),
    );
    expect(find.byKey(const Key('hub-shop-management')), findsNothing);
    expect(find.byKey(const Key('hub-schedule-management')), findsOneWidget);
  });
}
