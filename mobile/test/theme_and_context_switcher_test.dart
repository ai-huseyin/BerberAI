import 'package:barber_platform_mobile/core/auth/secure_token_storage.dart';
import 'package:barber_platform_mobile/core/auth/session_controller.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:barber_platform_mobile/features/auth/auth_models.dart';
import 'package:barber_platform_mobile/features/auth/auth_repository.dart';
import 'package:barber_platform_mobile/features/auth/context_switcher_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_fakes.dart';

void main() {
  test('ThemeController defaults to dark mode and switches to light/system', () {
    final controller = ThemeController();
    expect(controller.value, equals(ThemeMode.dark));

    controller.setThemeMode(ThemeMode.light);
    expect(controller.value, equals(ThemeMode.light));

    controller.setThemeMode(ThemeMode.system);
    expect(controller.value, equals(ThemeMode.system));
  });

  testWidgets('SessionController enforces server-verified role/shop context switching',
      (tester) async {
    final storage = InMemorySecureTokenStorage(
      const AuthTokenPair(
        accessToken: 'acc',
        refreshToken: 'ref',
        sessionId: 'sess',
      ),
    );
    final transport = FakeApiTransport((method, uri, headers, body) async {
      if (uri.path.endsWith('/auth/me')) {
        return jsonResponse({
          'id': 'u-1',
          'display_name': 'Mehmet Usta',
          'status': 'active',
          'platform_roles': ['customer'],
          'mfa_enabled': false,
        });
      }
      if (uri.path.endsWith('/shops/me/memberships')) {
        return jsonResponse([
          {
            'membership_id': 'm-1',
            'shop_id': 'shop-1',
            'shop_name': 'Kadıköy Makas',
            'shop_slug': 'kadikoy-makas',
            'role': 'owner',
            'status': 'active',
          },
          {
            'membership_id': 'm-2',
            'shop_id': 'shop-suspended',
            'shop_name': 'Askıdaki Dükkan',
            'shop_slug': 'askidaki',
            'role': 'staff',
            'status': 'suspended',
          },
        ]);
      }
      return jsonResponse({}, statusCode: 404);
    });

    final apiClient = ApiClient(
      baseUrl: 'https://staging.example.com',
      tokenStorage: storage,
      transport: transport,
    );
    final session = SessionController(
      tokenStorage: storage,
      authRepository: AuthRepository(apiClient: apiClient),
    );
    await session.bootstrap();

    // Fail-closed: suspended or unknown shop cannot be selected.
    expect(session.switchToShopMembership('shop-suspended'), isFalse);
    expect(session.switchToShopMembership('unknown-shop'), isFalse);
    expect(session.activeContext.mode, equals(ActiveRoleMode.customer));

    final themeController = ThemeController();
    await tester.pumpWidget(
      MaterialApp(
        themeMode: themeController.value,
        theme: AppTheme.light(),
        darkTheme: AppTheme.dark(),
        home: ContextSwitcherScreen(
          sessionController: session,
          themeController: themeController,
        ),
      ),
    );

    await tester.tap(find.byKey(const Key('context-shop-shop-1')));
    await tester.pump();
    expect(session.activeContext.mode, equals(ActiveRoleMode.shopMember));
    expect(session.activeContext.membership?.shopId, equals('shop-1'));

    await tester.tap(find.byKey(const Key('theme-light-radio')));
    await tester.pump();
    expect(themeController.value, equals(ThemeMode.light));
  });
}
