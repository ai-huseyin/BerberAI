import 'package:barber_platform_mobile/core/auth/secure_token_storage.dart';

SecureTokenStorage createPlatformTokenStorage() {
  return KeychainKeystoreTokenStorage();
}
