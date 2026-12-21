import 'dart:convert';

import 'package:barber_platform_mobile/core/auth/secure_token_storage.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';

class InMemorySecureTokenStorage implements SecureTokenStorage {
  InMemorySecureTokenStorage([this._pair]);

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

typedef TransportHandler = Future<ApiResponse> Function(
  String method,
  Uri uri,
  Map<String, String> headers,
  String? body,
);

class FakeApiTransport implements ApiTransport {
  FakeApiTransport(this._handler);

  final TransportHandler _handler;
  final List<({String method, Uri uri, Map<String, String> headers, String? body})>
      requests = [];

  @override
  Future<ApiResponse> send({
    required String method,
    required Uri uri,
    required Map<String, String> headers,
    String? body,
  }) async {
    requests.add((method: method, uri: uri, headers: headers, body: body));
    return _handler(method, uri, headers, body);
  }
}

ApiResponse jsonResponse(Object data, {int statusCode = 200}) {
  return ApiResponse(
    statusCode: statusCode,
    body: jsonEncode(data),
    headers: const {'content-type': 'application/json'},
  );
}
