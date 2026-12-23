import 'dart:convert';
import 'dart:io';

import 'package:barber_platform_mobile/core/auth/secure_token_storage.dart';
import 'package:barber_platform_mobile/core/network/safe_logger.dart';

enum ApiErrorKind {
  validation,
  unauthorized,
  forbidden,
  notFound,
  conflict,
  offline,
  server,
  unknown,
}

class ApiException implements Exception {
  const ApiException({
    required this.kind,
    required this.message,
    this.statusCode,
    this.errorCode,
  });

  final ApiErrorKind kind;
  final String message;
  final int? statusCode;
  final String? errorCode;

  bool get isRetryable =>
      kind == ApiErrorKind.offline || kind == ApiErrorKind.server;

  @override
  String toString() => 'ApiException($kind, status=$statusCode, code=$errorCode): $message';
}

class ApiResponse {
  const ApiResponse({
    required this.statusCode,
    required this.body,
    this.headers = const <String, String>{},
  });

  final int statusCode;
  final String body;
  final Map<String, String> headers;
}

/// Transport abstraction so HTTP calls can be tested deterministically without network.
abstract interface class ApiTransport {
  Future<ApiResponse> send({
    required String method,
    required Uri uri,
    required Map<String, String> headers,
    String? body,
  });
}

/// Default `dart:io` HTTP transport with TLS support, optional SSL pinning, and timeout handling.
class DartHttpTransport implements ApiTransport {
  DartHttpTransport({
    HttpClient? client,
    List<int>? pinnedCertificatePemBytes,
  }) : _client = client ?? _buildClient(pinnedCertificatePemBytes);

  final HttpClient _client;

  static HttpClient _buildClient(List<int>? pinnedCertificatePemBytes) {
    if (pinnedCertificatePemBytes != null && pinnedCertificatePemBytes.isNotEmpty) {
      final context = SecurityContext(withTrustedRoots: false);
      context.setTrustedCertificatesBytes(pinnedCertificatePemBytes);
      final pinnedClient = HttpClient(context: context);
      pinnedClient.badCertificateCallback = (cert, host, port) => false;
      return pinnedClient;
    }
    return HttpClient();
  }

  @override
  Future<ApiResponse> send({
    required String method,
    required Uri uri,
    required Map<String, String> headers,
    String? body,
  }) async {
    _client.connectionTimeout = const Duration(seconds: 12);
    final request = await _client.openUrl(method, uri);
    headers.forEach(request.headers.set);
    if (body != null) {
      request.write(body);
    }
    final response = await request.close();
    final responseBody = await response.transform(utf8.decoder).join();
    final responseHeaders = <String, String>{};
    response.headers.forEach((name, values) {
      if (values.isNotEmpty) {
        responseHeaders[name] = values.join(',');
      }
    });
    return ApiResponse(
      statusCode: response.statusCode,
      body: responseBody,
      headers: responseHeaders,
    );
  }
}

typedef RefreshTokenCallback = Future<AuthTokenPair?> Function(String refreshToken);

/// Central API client for `/api/v1` endpoints.
/// Never logs tokens or PII and treats backend responses as the single source of truth.
class ApiClient {
  ApiClient({
    required String baseUrl,
    required SecureTokenStorage tokenStorage,
    ApiTransport? transport,
    SafeLogger? logger,
    RefreshTokenCallback? onRefreshToken,
  })  : _baseUrl = baseUrl.endsWith('/')
            ? baseUrl.substring(0, baseUrl.length - 1)
            : baseUrl,
        _tokenStorage = tokenStorage,
        _transport = transport ?? DartHttpTransport(),
        _logger = logger ?? SafeLogger(),
        _onRefreshToken = onRefreshToken;

  final String _baseUrl;
  final SecureTokenStorage _tokenStorage;
  final ApiTransport _transport;
  final SafeLogger _logger;
  RefreshTokenCallback? _onRefreshToken;

  void setRefreshCallback(RefreshTokenCallback callback) {
    _onRefreshToken = callback;
  }

  Future<Map<String, dynamic>> getJson(
    String path, {
    Map<String, dynamic>? queryParameters,
    bool authenticated = true,
  }) async {
    final decoded = await _request(
      method: 'GET',
      path: path,
      queryParameters: queryParameters,
      authenticated: authenticated,
    );
    return _asJsonMap(decoded);
  }

  Future<List<dynamic>> getJsonList(
    String path, {
    Map<String, dynamic>? queryParameters,
    bool authenticated = true,
  }) async {
    final decoded = await _request(
      method: 'GET',
      path: path,
      queryParameters: queryParameters,
      authenticated: authenticated,
    );
    if (decoded is List<dynamic>) {
      return decoded;
    }
    throw const ApiException(
      kind: ApiErrorKind.unknown,
      message: 'Beklenen liste yanıtı alınamadı.',
    );
  }

  Future<Map<String, dynamic>> postJson(
    String path, {
    Map<String, dynamic>? body,
    Map<String, String>? extraHeaders,
    bool authenticated = true,
  }) async {
    final decoded = await _request(
      method: 'POST',
      path: path,
      body: body,
      extraHeaders: extraHeaders,
      authenticated: authenticated,
    );
    return _asJsonMap(decoded);
  }

  Future<Map<String, dynamic>> patchJson(
    String path, {
    Map<String, dynamic>? body,
    bool authenticated = true,
  }) async {
    final decoded = await _request(
      method: 'PATCH',
      path: path,
      body: body,
      authenticated: authenticated,
    );
    return _asJsonMap(decoded);
  }

  Future<dynamic> _request({
    required String method,
    required String path,
    Map<String, dynamic>? queryParameters,
    Map<String, dynamic>? body,
    Map<String, String>? extraHeaders,
    required bool authenticated,
    bool allowRefresh = true,
  }) async {
    final uri = _buildUri(path, queryParameters);
    final headers = <String, String>{
      'Accept': 'application/json',
      'Content-Type': 'application/json',
      ...?extraHeaders,
    };

    if (authenticated) {
      final tokens = await _tokenStorage.readTokens();
      if (tokens != null) {
        headers['Authorization'] = 'Bearer ${tokens.accessToken}';
      }
    }

    _logger.info(
      'API request',
      context: <String, Object?>{'method': method, 'path': path},
    );

    ApiResponse response;
    try {
      response = await _transport.send(
        method: method,
        uri: uri,
        headers: headers,
        body: body == null ? null : jsonEncode(body),
      );
    } on SocketException {
      throw const ApiException(
        kind: ApiErrorKind.offline,
        message: 'İnternet bağlantısı yok. Bağlantınızı kontrol edip tekrar deneyin.',
      );
    } on HandshakeException {
      throw const ApiException(
        kind: ApiErrorKind.offline,
        message: 'Güvenli bağlantı kurulamadı.',
      );
    } catch (err) {
      _logger.warn('Transport error', context: <String, Object?>{'path': path});
      throw ApiException(
        kind: ApiErrorKind.offline,
        message: 'Sunucuya ulaşılamıyor: ${SafeLogger.sanitizeString(err.toString())}',
      );
    }

    if (response.statusCode == 401 && authenticated && allowRefresh && _onRefreshToken != null) {
      final current = await _tokenStorage.readTokens();
      if (current != null) {
        final refreshed = await _onRefreshToken!(current.refreshToken);
        if (refreshed != null) {
          await _tokenStorage.saveTokens(refreshed);
          return _request(
            method: method,
            path: path,
            queryParameters: queryParameters,
            body: body,
            extraHeaders: extraHeaders,
            authenticated: authenticated,
            allowRefresh: false,
          );
        }
      }
    }

    if (response.statusCode >= 200 && response.statusCode < 300) {
      if (response.body.trim().isEmpty) {
        return <String, dynamic>{};
      }
      return jsonDecode(response.body);
    }

    throw _mapError(response);
  }

  Uri _buildUri(String path, Map<String, dynamic>? queryParameters) {
    final normalizedPath = path.startsWith('/') ? path : '/$path';
    final rawUri = Uri.parse('$_baseUrl/api/v1$normalizedPath');
    if (queryParameters == null || queryParameters.isEmpty) {
      return rawUri;
    }

    final queryParts = <String>[];
    for (final entry in queryParameters.entries) {
      final value = entry.value;
      if (value == null) continue;
      if (value is List) {
        for (final item in value) {
          queryParts.add(
            '${Uri.encodeQueryComponent(entry.key)}=${Uri.encodeQueryComponent(item.toString())}',
          );
        }
      } else {
        queryParts.add(
          '${Uri.encodeQueryComponent(entry.key)}=${Uri.encodeQueryComponent(value.toString())}',
        );
      }
    }
    if (queryParts.isEmpty) return rawUri;
    return rawUri.replace(query: queryParts.join('&'));
  }

  Map<String, dynamic> _asJsonMap(dynamic decoded) {
    if (decoded is Map<String, dynamic>) {
      return decoded;
    }
    throw const ApiException(
      kind: ApiErrorKind.unknown,
      message: 'Beklenen JSON nesnesi alınamadı.',
    );
  }

  ApiException _mapError(ApiResponse response) {
    String message = 'İşlem tamamlanamadı (${response.statusCode}).';
    String? errorCode;
    try {
      final decoded = jsonDecode(response.body);
      if (decoded is Map<String, dynamic>) {
        final detail = decoded['detail'];
        if (detail is String && detail.isNotEmpty) {
          message = detail;
        } else if (decoded['message'] is String) {
          message = decoded['message'] as String;
        }
        if (decoded['code'] is String) {
          errorCode = decoded['code'] as String;
        }
      }
    } catch (_) {
      // Keep default sanitized message.
    }

    final kind = switch (response.statusCode) {
      400 || 422 => ApiErrorKind.validation,
      401 => ApiErrorKind.unauthorized,
      403 => ApiErrorKind.forbidden,
      404 => ApiErrorKind.notFound,
      409 => ApiErrorKind.conflict,
      >= 500 => ApiErrorKind.server,
      _ => ApiErrorKind.unknown,
    };

    return ApiException(
      kind: kind,
      message: SafeLogger.sanitizeString(message),
      statusCode: response.statusCode,
      errorCode: errorCode,
    );
  }
}
