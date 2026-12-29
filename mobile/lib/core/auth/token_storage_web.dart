// ignore: avoid_web_libraries_in_flutter, deprecated_member_use
import 'dart:html' as html;

import 'package:barber_platform_mobile/core/auth/secure_token_storage.dart';

/// Web token storage backed by `window.localStorage` with an in-memory fallback
/// when browser storage is unavailable or restricted.
class WebTokenStorage implements SecureTokenStorage {
  static const _accessTokenKey = 'bp_access_token';
  static const _refreshTokenKey = 'bp_refresh_token';
  static const _sessionIdKey = 'bp_session_id';

  final Map<String, String> _memoryFallback = <String, String>{};

  void _write(String key, String value) {
    _memoryFallback[key] = value;
    try {
      html.window.localStorage[key] = value;
    } catch (_) {
      // Fall back to in-memory map if localStorage is blocked.
    }
  }

  String? _read(String key) {
    try {
      return html.window.localStorage[key] ?? _memoryFallback[key];
    } catch (_) {
      return _memoryFallback[key];
    }
  }

  void _delete(String key) {
    _memoryFallback.remove(key);
    try {
      html.window.localStorage.remove(key);
    } catch (_) {
      // Ignore storage errors on clear.
    }
  }

  @override
  Future<void> saveTokens(AuthTokenPair tokens) async {
    _write(_accessTokenKey, tokens.accessToken);
    _write(_refreshTokenKey, tokens.refreshToken);
    _write(_sessionIdKey, tokens.sessionId);
  }

  @override
  Future<AuthTokenPair?> readTokens() async {
    final accessToken = _read(_accessTokenKey);
    final refreshToken = _read(_refreshTokenKey);
    final sessionId = _read(_sessionIdKey);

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
    _delete(_accessTokenKey);
    _delete(_refreshTokenKey);
    _delete(_sessionIdKey);
  }
}

SecureTokenStorage createPlatformTokenStorage() {
  return WebTokenStorage();
}
