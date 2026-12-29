import 'package:barber_platform_mobile/core/network/api_client.dart';

ApiTransport createDefaultHttpTransport({List<int>? pinnedCertificatePemBytes}) {
  throw UnsupportedError(
    'No default HTTP transport available for this platform.',
  );
}

bool isNetworkOfflineError(Object error) => false;

bool isTlsHandshakeError(Object error) => false;
