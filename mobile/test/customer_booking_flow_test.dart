import 'package:barber_platform_mobile/core/auth/secure_token_storage.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/core/permissions/permission_handler.dart';
import 'package:barber_platform_mobile/features/customer/customer_models.dart';
import 'package:barber_platform_mobile/features/customer/customer_repository.dart';
import 'package:barber_platform_mobile/features/customer/my_bookings_screen.dart';
import 'package:barber_platform_mobile/features/customer/shop_detail_booking_screen.dart';
import 'package:barber_platform_mobile/features/customer/shop_discovery_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_fakes.dart';

class _DeniedLocationGateway implements PermissionGateway {
  @override
  Future<PermissionOutcome> request(PermissionType type) async {
    return PermissionOutcome.denied;
  }
}

void main() {
  testWidgets(
      'Customer discovery handles denied location fallback, manual search, slot selection, booking creation, and cancellation',
      (tester) async {
    var cancelled = false;
    final storage = InMemorySecureTokenStorage(
      const AuthTokenPair(
        accessToken: 'cust-token',
        refreshToken: 'cust-ref',
        sessionId: 'cust-sess',
      ),
    );
    final transport = FakeApiTransport((method, uri, headers, body) async {
      if (method == 'GET' && uri.path == '/api/v1/shops') {
        return jsonResponse({
          'items': [
            {
              'id': 'shop-1',
              'name': 'Moda Barber',
              'slug': 'moda-barber',
              'city': 'İstanbul',
              'district': 'Kadıköy',
              'timezone': 'Europe/Istanbul',
            },
          ],
        });
      }
      if (method == 'GET' && uri.path == '/api/v1/shops/shop-1') {
        return jsonResponse({
          'id': 'shop-1',
          'name': 'Moda Barber',
          'slug': 'moda-barber',
          'city': 'İstanbul',
          'district': 'Kadıköy',
          'timezone': 'Europe/Istanbul',
          'address_line': 'Moda Cad. No: 10',
          'staff': [
            {'id': 'staff-1', 'display_name': 'Kemal Usta'},
          ],
        });
      }
      if (method == 'GET' && uri.path == '/api/v1/shops/shop-1/services') {
        return jsonResponse([
          {
            'id': 'srv-1',
            'shop_id': 'shop-1',
            'name': 'Saç Kesimi',
            'category': 'hair',
            'duration_minutes': 30,
            'buffer_minutes': 5,
            'price_amount': '300.00',
            'currency': 'TRY',
            'is_active': true,
          },
        ]);
      }
      if (method == 'GET' && uri.path == '/api/v1/shops/shop-1/availability/slots') {
        return jsonResponse({
          'shop_id': 'shop-1',
          'date': '2026-12-21',
          'shop_timezone': 'Europe/Istanbul',
          'total_service_minutes': 30,
          'buffer_minutes': 5,
          'subtotal': {'amount': '300.00', 'currency': 'TRY'},
          'slots': [
            {
              'staff_profile_id': 'staff-1',
              'staff_display_name': 'Kemal Usta',
              'start_at_utc': '2026-12-21T07:00:00Z',
              'end_at_utc': '2026-12-21T07:30:00Z',
              'blocked_end_at_utc': '2026-12-21T07:35:00Z',
              'local_start': '2026-12-21T10:00:00+03:00',
              'local_end': '2026-12-21T10:30:00+03:00',
            },
          ],
        });
      }
      if (method == 'POST' && uri.path == '/api/v1/bookings') {
        expect(headers['Idempotency-Key'], isNotNull);
        return jsonResponse({
          'id': 'bk-1',
          'shop_id': 'shop-1',
          'staff_profile_id': 'staff-1',
          'staff_display_name_snapshot': 'Kemal Usta',
          'status': 'pending_confirmation',
          'start_at': '2026-12-21T07:00:00Z',
          'end_at': '2026-12-21T07:30:00Z',
          'shop_timezone': 'Europe/Istanbul',
          'total_service_minutes': 30,
          'subtotal': {'amount': '300.00', 'currency': 'TRY'},
          'items': [
            {
              'id': 'item-1',
              'service_id': 'srv-1',
              'service_name_snapshot': 'Saç Kesimi',
              'duration_minutes_snapshot': 30,
              'unit_price': {'amount': '300.00', 'currency': 'TRY'},
            },
          ],
        }, statusCode: 201);
      }
      if (method == 'GET' && uri.path == '/api/v1/bookings/me') {
        return jsonResponse({
          'items': [
            {
              'id': 'bk-1',
              'shop_id': 'shop-1',
              'staff_profile_id': 'staff-1',
              'staff_display_name_snapshot': 'Kemal Usta',
              'status': cancelled ? 'cancelled_by_customer' : 'pending_confirmation',
              'start_at': '2026-12-21T07:00:00Z',
              'end_at': '2026-12-21T07:30:00Z',
              'shop_timezone': 'Europe/Istanbul',
              'total_service_minutes': 30,
              'subtotal': {'amount': '300.00', 'currency': 'TRY'},
              'items': [],
            },
          ],
        });
      }
      if (method == 'POST' && uri.path == '/api/v1/bookings/bk-1/cancel') {
        cancelled = true;
        return jsonResponse({
          'id': 'bk-1',
          'shop_id': 'shop-1',
          'staff_profile_id': 'staff-1',
          'status': 'cancelled_by_customer',
          'start_at': '2026-12-21T07:00:00Z',
          'end_at': '2026-12-21T07:30:00Z',
          'shop_timezone': 'Europe/Istanbul',
          'total_service_minutes': 30,
          'subtotal': {'amount': '300.00', 'currency': 'TRY'},
          'items': [],
        });
      }
      return jsonResponse({}, statusCode: 404);
    });

    final repo = CustomerRepository(
      apiClient: ApiClient(
        baseUrl: 'https://staging.example.com',
        tokenStorage: storage,
        transport: transport,
      ),
    );

    ShopSummary? selectedShop;
    await tester.pumpWidget(
      MaterialApp(
        home: ShopDiscoveryScreen(
          repository: repo,
          permissionGateway: _DeniedLocationGateway(),
          onSelectShop: (shop) => selectedShop = shop,
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Location permission denied shows manual fallback banner.
    await tester.tap(find.byKey(const Key('use-location-button')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('location-denied-banner')), findsOneWidget);

    await tester.enterText(find.byKey(const Key('search-city-field')), 'İstanbul');
    await tester.tap(find.byKey(const Key('manual-search-button')));
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const Key('shop-card-shop-1')));
    await tester.pump();
    expect(selectedShop?.id, equals('shop-1'));

    BookingRecord? created;
    await tester.pumpWidget(
      MaterialApp(
        home: ShopDetailBookingScreen(
          shopId: 'shop-1',
          repository: repo,
          initialDate: DateTime(2026, 12, 21),
          onBookingCreated: (b) => created = b,
        ),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const Key('service-checkbox-srv-1')));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('server-quote-summary')), findsOneWidget);
    expect(find.textContaining('300.00 TRY'), findsWidgets);

    final slotFinder = find.textContaining('Kemal Usta').last;
    await tester.tap(slotFinder);
    await tester.pump();

    await tester.tap(find.byKey(const Key('confirm-booking-button')));
    await tester.pumpAndSettle();
    expect(created?.id, equals('bk-1'));

    await tester.pumpWidget(
      MaterialApp(home: MyBookingsScreen(repository: repo)),
    );
    await tester.pumpAndSettle();
    expect(find.text('Beklemede'), findsOneWidget);

    await tester.tap(find.byKey(const Key('cancel-booking-bk-1')));
    await tester.pumpAndSettle();
    expect(find.text('İptal Edildi'), findsOneWidget);
  });
}
