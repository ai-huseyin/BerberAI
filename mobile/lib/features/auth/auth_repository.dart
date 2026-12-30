import 'package:barber_platform_mobile/core/auth/secure_token_storage.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/features/auth/auth_models.dart';

class AuthRepository {
  AuthRepository({required ApiClient apiClient}) : _apiClient = apiClient;

  final ApiClient _apiClient;

  Future<AuthTokenPair> registerWithEmail({
    required String email,
    required String password,
    required String displayName,
    required String role,
    required String deviceId,
    String deviceName = 'Barber Mobile',
  }) async {
    final json = await _apiClient.postJson(
      '/auth/register',
      authenticated: false,
      body: <String, dynamic>{
        'email': email.trim(),
        'password': password,
        'display_name': displayName.trim(),
        'role': role,
        'device_id': deviceId,
        'device_name': deviceName,
      },
    );
    return AuthTokenPair(
      accessToken: json['access_token'] as String,
      refreshToken: json['refresh_token'] as String,
      sessionId: json['session_id'] as String,
    );
  }

  Future<AuthTokenPair> loginWithEmail({
    required String email,
    required String password,
    required String deviceId,
    String deviceName = 'Barber Mobile',
  }) async {
    final json = await _apiClient.postJson(
      '/auth/login',
      authenticated: false,
      body: <String, dynamic>{
        'email': email.trim(),
        'password': password,
        'device_id': deviceId,
        'device_name': deviceName,
      },
    );
    return AuthTokenPair(
      accessToken: json['access_token'] as String,
      refreshToken: json['refresh_token'] as String,
      sessionId: json['session_id'] as String,
    );
  }

  Future<OtpChallenge> requestOtp({
    required String phone,
    required String deviceId,
    String deviceName = 'Barber Mobile',
  }) async {
    final json = await _apiClient.postJson(
      '/auth/otp/request',
      authenticated: false,
      body: <String, dynamic>{
        'phone': phone,
        'device_id': deviceId,
        'device_name': deviceName,
        'purpose': 'login',
      },
    );
    return OtpChallenge.fromJson(json);
  }

  Future<AuthTokenPair> verifyOtp({
    required String challengeId,
    required String code,
    required String deviceId,
    String deviceName = 'Barber Mobile',
    String? displayName,
  }) async {
    final json = await _apiClient.postJson(
      '/auth/otp/verify',
      authenticated: false,
      body: <String, dynamic>{
        'challenge_id': challengeId,
        'code': code,
        'device_id': deviceId,
        'device_name': deviceName,
        if (displayName != null && displayName.trim().isNotEmpty)
          'display_name': displayName.trim(),
      },
    );
    return AuthTokenPair(
      accessToken: json['access_token'] as String,
      refreshToken: json['refresh_token'] as String,
      sessionId: json['session_id'] as String,
    );
  }

  Future<AuthTokenPair?> refreshTokens(String refreshToken) async {
    try {
      final json = await _apiClient.postJson(
        '/auth/token/refresh',
        authenticated: false,
        body: <String, dynamic>{'refresh_token': refreshToken},
      );
      return AuthTokenPair(
        accessToken: json['access_token'] as String,
        refreshToken: json['refresh_token'] as String,
        sessionId: json['session_id'] as String,
      );
    } on ApiException {
      return null;
    }
  }

  Future<OidcStartResult> startOidc({
    required String provider,
    required String redirectUri,
    required String codeChallenge,
  }) async {
    final json = await _apiClient.postJson(
      '/auth/oidc/$provider/start',
      authenticated: false,
      body: <String, dynamic>{
        'redirect_uri': redirectUri,
        'code_challenge': codeChallenge,
      },
    );
    return OidcStartResult.fromJson(json);
  }

  Future<AuthTokenPair> completeOidc({
    required String provider,
    required String state,
    required String authorizationCode,
    required String codeVerifier,
    required String deviceId,
    String deviceName = 'Barber Mobile',
  }) async {
    final json = await _apiClient.postJson(
      '/auth/oidc/$provider/callback',
      authenticated: false,
      body: <String, dynamic>{
        'state': state,
        'authorization_code': authorizationCode,
        'code_verifier': codeVerifier,
        'device_id': deviceId,
        'device_name': deviceName,
      },
    );
    return AuthTokenPair(
      accessToken: json['access_token'] as String,
      refreshToken: json['refresh_token'] as String,
      sessionId: json['session_id'] as String,
    );
  }

  Future<void> logout() async {
    await _apiClient.postJson('/auth/logout', body: <String, dynamic>{});
  }

  Future<UserProfile> fetchMe() async {
    final json = await _apiClient.getJson('/auth/me');
    return UserProfile.fromJson(json);
  }

  Future<List<ShopMembershipSummary>> fetchMyMemberships() async {
    final list = await _apiClient.getJsonList('/shops/me/memberships');
    return list
        .map((e) => ShopMembershipSummary.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<AccountDeletionResult> requestAccountDeletion({String? reason}) async {
    final json = await _apiClient.postJson(
      '/auth/account/delete-request',
      body: <String, dynamic>{
        if (reason != null && reason.trim().isNotEmpty)
          'reason': reason.trim(),
      },
    );
    return AccountDeletionResult.fromJson(json);
  }

  Future<AccountDeletionResult> confirmAccountDeletion(String requestId) async {
    final json = await _apiClient.postJson(
      '/auth/account/delete-confirm/$requestId',
      body: <String, dynamic>{},
    );
    return AccountDeletionResult.fromJson(json);
  }
}
