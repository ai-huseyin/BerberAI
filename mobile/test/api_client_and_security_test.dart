import 'dart:io';

import 'package:barber_platform_mobile/core/auth/secure_token_storage.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/core/network/safe_logger.dart';
import 'package:barber_platform_mobile/features/auth/auth_repository.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_fakes.dart';

void main() {
  test('SafeLogger redacts tokens, phone numbers, and sensitive keys', () {
    final logger = SafeLogger();
    logger.info(
      'Auth header Bearer tok_abc123 and phone +905551112233',
      context: <String, Object?>{
        'access_token': 'secret-access',
        'refresh_token': 'secret-refresh',
        'otp': '654321',
        'phone': '+905551112233',
        'path': '/auth/me',
      },
    );

    final line = logger.recordedLogs.single;
    expect(line, contains('Bearer [REDACTED]'));
    expect(line, contains('[REDACTED_PHONE]'));
    expect(line, isNot(contains('tok_abc123')));
    expect(line, isNot(contains('secret-access')));
    expect(line, isNot(contains('secret-refresh')));
    expect(line, isNot(contains('654321')));
    expect(line, isNot(contains('+905551112233')));
    expect(line, contains('/auth/me'));
  });

  test('ApiClient retries once on 401 after refreshing token', () async {
    final storage = InMemorySecureTokenStorage(
      const AuthTokenPair(
        accessToken: 'expired-access',
        refreshToken: 'valid-refresh',
        sessionId: 'sess-1',
      ),
    );
    var callCount = 0;
    final transport = FakeApiTransport((method, uri, headers, body) async {
      callCount += 1;
      if (callCount == 1) {
        expect(headers['Authorization'], equals('Bearer expired-access'));
        return jsonResponse({'detail': 'Token expired'}, statusCode: 401);
      }
      expect(headers['Authorization'], equals('Bearer fresh-access'));
      return jsonResponse({'id': 'user-1', 'display_name': 'Ali'});
    });

    final client = ApiClient(
      baseUrl: 'https://staging.example.com',
      tokenStorage: storage,
      transport: transport,
      onRefreshToken: (refresh) async {
        expect(refresh, equals('valid-refresh'));
        return const AuthTokenPair(
          accessToken: 'fresh-access',
          refreshToken: 'fresh-refresh',
          sessionId: 'sess-1',
        );
      },
    );

    final data = await client.getJson('/auth/me');
    expect(data['id'], equals('user-1'));
    expect(callCount, equals(2));
    expect((await storage.readTokens())?.accessToken, equals('fresh-access'));
  });

  test('ApiClient maps SocketException to offline ApiException', () async {
    final storage = InMemorySecureTokenStorage();
    final transport = FakeApiTransport((_, __, ___, ____) async {
      throw const SocketException('No internet');
    });

    final client = ApiClient(
      baseUrl: 'https://staging.example.com',
      tokenStorage: storage,
      transport: transport,
    );

    expect(
      () => client.getJson('/shops', authenticated: false),
      throwsA(
        isA<ApiException>().having((e) => e.kind, 'kind', ApiErrorKind.offline),
      ),
    );
  });

  test('AuthRepository.refreshTokens calls /api/v1/auth/token/refresh', () async {
    final storage = InMemorySecureTokenStorage();
    final transport = FakeApiTransport((method, uri, headers, body) async {
      expect(method, equals('POST'));
      expect(uri.path, equals('/api/v1/auth/token/refresh'));
      return jsonResponse({
        'access_token': 'new-access',
        'refresh_token': 'new-refresh',
        'session_id': 'sess-2',
      });
    });

    final client = ApiClient(
      baseUrl: 'https://staging.example.com',
      tokenStorage: storage,
      transport: transport,
    );
    final authRepo = AuthRepository(apiClient: client);

    final pair = await authRepo.refreshTokens('old-refresh-token');
    expect(pair, isNotNull);
    expect(pair!.accessToken, equals('new-access'));
    expect(pair.refreshToken, equals('new-refresh'));
    expect(pair.sessionId, equals('sess-2'));
  });
}
