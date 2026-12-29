// ignore: avoid_web_libraries_in_flutter, deprecated_member_use
import 'dart:async';
// ignore: avoid_web_libraries_in_flutter, deprecated_member_use
import 'dart:html' as html;

import 'package:barber_platform_mobile/core/network/api_client.dart';

/// Standard browser HTTP transport using `HttpRequest` for Flutter Web.
/// TLS is managed by the browser; SSL pinning bytes are not used on Web.
class BrowserHttpTransport implements ApiTransport {
  @override
  Future<ApiResponse> send({
    required String method,
    required Uri uri,
    required Map<String, String> headers,
    String? body,
  }) {
    final request = html.HttpRequest();
    request.open(method, uri.toString());
    request.timeout = 12000;
    headers.forEach(request.setRequestHeader);

    final completer = Completer<ApiResponse>();
    request.onLoad.listen((_) {
      if (completer.isCompleted) return;
      completer.complete(
        ApiResponse(
          statusCode: request.status ?? 0,
          body: request.responseText ?? '',
          headers: request.responseHeaders,
        ),
      );
    });
    request.onError.listen((_) {
      if (completer.isCompleted) return;
      completer.completeError(
        const ApiException(
          kind: ApiErrorKind.offline,
          message: 'Sunucuya ulaşılamıyor. Ağ bağlantısını kontrol edin.',
        ),
      );
    });
    request.onTimeout.listen((_) {
      if (completer.isCompleted) return;
      completer.completeError(
        const ApiException(
          kind: ApiErrorKind.offline,
          message: 'İstek zaman aşımına uğradı.',
        ),
      );
    });

    request.send(body);
    return completer.future;
  }
}

ApiTransport createDefaultHttpTransport({List<int>? pinnedCertificatePemBytes}) {
  return BrowserHttpTransport();
}

bool isNetworkOfflineError(Object error) => false;

bool isTlsHandshakeError(Object error) => false;
