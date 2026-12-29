import 'dart:convert';
import 'dart:io';

import 'package:barber_platform_mobile/core/network/api_client.dart';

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

ApiTransport createDefaultHttpTransport({List<int>? pinnedCertificatePemBytes}) {
  return DartHttpTransport(
    pinnedCertificatePemBytes: pinnedCertificatePemBytes,
  );
}

bool isNetworkOfflineError(Object error) => error is SocketException;

bool isTlsHandshakeError(Object error) => error is HandshakeException;
