import 'package:barber_platform_mobile/core/auth/secure_token_storage.dart';
import 'package:flutter_test/flutter_test.dart';

class _InMemorySecureTokenStorage implements SecureTokenStorage {
  AuthTokenPair? _pair;

  @override
  Future<void> saveTokens(AuthTokenPair tokens) async {
    _pair = tokens;
  }

  @override
  Future<AuthTokenPair?> readTokens() async => _pair;

  @override
  Future<void> clearTokens() async {
    _pair = null;
  }
}

void main() {
  test('SecureTokenStorage saves, reads, and clears token pairs', () async {
    final storage = _InMemorySecureTokenStorage();
    expect(await storage.readTokens(), isNull);

    const pair = AuthTokenPair(
      accessToken: 'access-123',
      refreshToken: 'refresh-456',
      sessionId: 'session-789',
    );
    await storage.saveTokens(pair);

    final loaded = await storage.readTokens();
    expect(loaded?.accessToken, equals('access-123'));
    expect(loaded?.refreshToken, equals('refresh-456'));
    expect(loaded?.sessionId, equals('session-789'));

    await storage.clearTokens();
    expect(await storage.readTokens(), isNull);
  });
}
