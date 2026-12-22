import 'package:barber_platform_mobile/core/auth/secure_token_storage.dart';
import 'package:barber_platform_mobile/core/auth/session_controller.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:barber_platform_mobile/features/auth/auth_repository.dart';
import 'package:barber_platform_mobile/features/auth/context_switcher_screen.dart';
import 'package:barber_platform_mobile/features/auth/legal_and_support_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_fakes.dart';

void main() {
  testWidgets(
      'LegalAndSupportScreen shows support email, permission rationales and KVKK policy',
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
          'display_name': 'Ayşe Yılmaz',
          'status': 'active',
          'platform_roles': ['customer'],
          'mfa_enabled': false,
        });
      }
      if (uri.path.endsWith('/shops/me/memberships')) {
        return jsonResponse([]);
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

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: ContextSwitcherScreen(
          sessionController: session,
          themeController: ThemeController(),
        ),
      ),
    );

    await tester.scrollUntilVisible(
      find.byKey(const Key('legal-and-support-button')),
      200,
    );
    await tester.tap(find.byKey(const Key('legal-and-support-button')));
    await tester.pumpAndSettle();

    expect(find.byType(LegalAndSupportScreen), findsOneWidget);
    expect(find.text(LegalAndSupportScreen.supportEmail), findsOneWidget);
    expect(find.text(LegalAndSupportScreen.kvkkEmail), findsOneWidget);
    expect(
      find.byKey(const Key('permission-info-location')),
      findsOneWidget,
    );
    expect(
      find.byKey(const Key('permission-info-camera')),
      findsOneWidget,
    );
    await tester.scrollUntilVisible(
      find.byKey(const Key('permission-info-notifications')),
      200,
    );
    expect(
      find.byKey(const Key('permission-info-notifications')),
      findsOneWidget,
    );
  });

  testWidgets('In-app account deletion calls request+confirm and clears session',
      (tester) async {
    final storage = InMemorySecureTokenStorage(
      const AuthTokenPair(
        accessToken: 'acc',
        refreshToken: 'ref',
        sessionId: 'sess',
      ),
    );
    final calledPaths = <String>[];
    final transport = FakeApiTransport((method, uri, headers, body) async {
      calledPaths.add('$method ${uri.path}');
      if (uri.path.endsWith('/auth/me')) {
        return jsonResponse({
          'id': 'u-1',
          'display_name': 'Mehmet Demir',
          'status': 'active',
          'platform_roles': ['customer'],
          'mfa_enabled': false,
        });
      }
      if (uri.path.endsWith('/shops/me/memberships')) {
        return jsonResponse([]);
      }
      if (uri.path.endsWith('/auth/account/delete-request')) {
        return jsonResponse({
          'request_id': 'req-123',
          'status': 'pending',
          'anonymized_at': null,
        });
      }
      if (uri.path.endsWith('/auth/account/delete-confirm/req-123')) {
        return jsonResponse({
          'request_id': 'req-123',
          'status': 'completed',
          'anonymized_at': '2026-12-22T01:00:00Z',
        });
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
    expect(session.isAuthenticated, isTrue);

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: ContextSwitcherScreen(
          sessionController: session,
          themeController: ThemeController(),
        ),
      ),
    );

    await tester.scrollUntilVisible(
      find.byKey(const Key('delete-account-button')),
      200,
    );
    await tester.tap(find.byKey(const Key('delete-account-button')));
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const Key('delete-account-confirm')));
    await tester.pumpAndSettle();

    expect(
      calledPaths,
      containsAllInOrder([
        'POST /api/v1/auth/account/delete-request',
        'POST /api/v1/auth/account/delete-confirm/req-123',
      ]),
    );
    expect(session.isAuthenticated, isFalse);
    expect(await storage.readTokens(), isNull);
  });
}
