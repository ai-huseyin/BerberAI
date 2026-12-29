import 'package:flutter_secure_storage/flutter_secure_storage.dart';

export 'package:barber_platform_mobile/core/auth/token_storage_stub.dart'
    if (dart.library.io) 'package:barber_platform_mobile/core/auth/token_storage_io.dart'
    if (dart.library.html) 'package:barber_platform_mobile/core/auth/token_storage_web.dart';

/// Immutable pair of authentication tokens persisted on-device.
class AuthTokenPair {
  const AuthTokenPair({
    required this.accessToken,
    required this.refreshToken,
    required this.sessionId,
  });

  final String accessToken;
  final String refreshToken;
  final String sessionId;
}

/// Abstract contract for secure on-device token persistence.
abstract interface class SecureTokenStorage {
  Future<void> saveTokens(AuthTokenPair tokens);
  Future<AuthTokenPair?> readTokens();
  Future<void> clearTokens();
}

/// Keychain (iOS) and Keystore/EncryptedSharedPreferences (Android) token storage.
class KeychainKeystoreTokenStorage implements SecureTokenStorage {
  KeychainKeystoreTokenStorage({FlutterSecureStorage? storage})
      : _storage = storage ??
            const FlutterSecureStorage(
              iOptions: IOSOptions(
                accessibility: KeychainAccessibility.first_unlock_this_device,
              ),
              aOptions: AndroidOptions(
                encryptedSharedPreferences: true,
              ),
            );

  static const _accessTokenKey = 'bp_access_token';
  static const _refreshTokenKey = 'bp_refresh_token';
  static const _sessionIdKey = 'bp_session_id';

  final FlutterSecureStorage _storage;

  @override
  Future<void> saveTokens(AuthTokenPair tokens) async {
    await _storage.write(key: _accessTokenKey, value: tokens.accessToken);
    await _storage.write(key: _refreshTokenKey, value: tokens.refreshToken);
    await _storage.write(key: _sessionIdKey, value: tokens.sessionId);
  }

  @override
  Future<AuthTokenPair?> readTokens() async {
    final accessToken = await _storage.read(key: _accessTokenKey);
    final refreshToken = await _storage.read(key: _refreshTokenKey);
    final sessionId = await _storage.read(key: _sessionIdKey);

    if (accessToken == null || refreshToken == null || sessionId == null) {
      return null;
    }

    return AuthTokenPair(
      accessToken: accessToken,
      refreshToken: refreshToken,
      sessionId: sessionId,
    );
  }

  @override
  Future<void> clearTokens() async {
    await _storage.delete(key: _accessTokenKey);
    await _storage.delete(key: _refreshTokenKey);
    await _storage.delete(key: _sessionIdKey);
  }
}
