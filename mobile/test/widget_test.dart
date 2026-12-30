import 'package:barber_platform_mobile/core/auth/session_controller.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/features/auth/auth_repository.dart';
import 'package:barber_platform_mobile/main.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_fakes.dart';

void main() {
  testWidgets('BarberPlatformApp defaults to dark mode and renders login screen when unauthenticated',
      (WidgetTester tester) async {
    final storage = InMemorySecureTokenStorage();
    final apiClient = ApiClient(
      baseUrl: 'https://staging.example.com',
      tokenStorage: storage,
      transport: FakeApiTransport((_, __, ___, ____) async => jsonResponse({})),
    );
    final authRepo = AuthRepository(apiClient: apiClient);
    final session = SessionController(
      tokenStorage: storage,
      authRepository: authRepo,
    );

    await tester.pumpWidget(
      BarberPlatformApp(
        apiClient: apiClient,
        authRepository: authRepo,
        sessionController: session,
        skipBootstrap: true,
      ),
    );

    final materialApp = tester.widget<MaterialApp>(find.byType(MaterialApp));
    expect(materialApp.themeMode, equals(ThemeMode.dark));
    expect(find.text('Barber Platform'), findsOneWidget);
    expect(find.byKey(const Key('login-email-field')), findsOneWidget);
    expect(find.byKey(const Key('login-password-field')), findsOneWidget);
    expect(find.byKey(const Key('login-role-selector')), findsOneWidget);
  });
}
