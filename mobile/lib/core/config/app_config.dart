import 'package:flutter/foundation.dart';

/// Central API configuration for mobile and web builds.
///
/// Override at build or run time with:
/// `flutter build web --dart-define=API_BASE_URL=https://your-api.onrender.com`
class AppConfig {
  AppConfig._();

  static const String apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://localhost:8000',
  );

  static String resolveApiBaseUrl() {
    if (const bool.hasEnvironment('API_BASE_URL') && apiBaseUrl.isNotEmpty) {
      return apiBaseUrl;
    }
    if (!kIsWeb && defaultTargetPlatform == TargetPlatform.android) {
      return 'http://10.0.2.2:8000';
    }
    return apiBaseUrl;
  }
}
