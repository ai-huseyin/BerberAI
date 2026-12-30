class OtpChallenge {
  const OtpChallenge({
    required this.challengeId,
    required this.maskedPhone,
    required this.expiresAt,
    this.devOtpCode,
  });

  factory OtpChallenge.fromJson(Map<String, dynamic> json) {
    return OtpChallenge(
      challengeId: json['challenge_id'] as String,
      maskedPhone: json['masked_phone'] as String,
      expiresAt: DateTime.parse(json['expires_at'] as String),
      devOtpCode: json['dev_otp_code'] as String?,
    );
  }

  final String challengeId;
  final String maskedPhone;
  final DateTime expiresAt;
  final String? devOtpCode;
}

class OidcStartResult {
  const OidcStartResult({
    required this.provider,
    required this.state,
    required this.nonce,
    required this.authorizationUrl,
  });

  factory OidcStartResult.fromJson(Map<String, dynamic> json) {
    return OidcStartResult(
      provider: json['provider'] as String,
      state: json['state'] as String,
      nonce: json['nonce'] as String,
      authorizationUrl: json['authorization_url'] as String,
    );
  }

  final String provider;
  final String state;
  final String nonce;
  final String authorizationUrl;
}

class UserProfile {
  const UserProfile({
    required this.id,
    required this.displayName,
    required this.status,
    required this.platformRoles,
    required this.mfaEnabled,
  });

  factory UserProfile.fromJson(Map<String, dynamic> json) {
    final rawRoles = (json['platform_roles'] as List<dynamic>? ?? const [])
        .map((e) => e.toString())
        .toList();
    return UserProfile(
      id: json['id'] as String,
      displayName: json['display_name'] as String,
      status: json['status'] as String,
      platformRoles: List.unmodifiable(rawRoles),
      mfaEnabled: json['mfa_enabled'] as bool? ?? false,
    );
  }

  final String id;
  final String displayName;
  final String status;
  final List<String> platformRoles;
  final bool mfaEnabled;
}

class AccountDeletionResult {
  const AccountDeletionResult({
    required this.requestId,
    required this.status,
    this.anonymizedAt,
  });

  factory AccountDeletionResult.fromJson(Map<String, dynamic> json) {
    final rawAnonymized = json['anonymized_at'] as String?;
    return AccountDeletionResult(
      requestId: json['request_id'] as String,
      status: json['status'] as String,
      anonymizedAt:
          rawAnonymized != null ? DateTime.parse(rawAnonymized) : null,
    );
  }

  final String requestId;
  final String status;
  final DateTime? anonymizedAt;
}

class ShopMembershipSummary {
  const ShopMembershipSummary({
    required this.membershipId,
    required this.shopId,
    required this.shopName,
    required this.shopSlug,
    required this.role,
    required this.status,
  });

  factory ShopMembershipSummary.fromJson(Map<String, dynamic> json) {
    return ShopMembershipSummary(
      membershipId: json['membership_id'] as String,
      shopId: json['shop_id'] as String,
      shopName: json['shop_name'] as String,
      shopSlug: json['shop_slug'] as String,
      role: json['role'] as String,
      status: json['status'] as String,
    );
  }

  final String membershipId;
  final String shopId;
  final String shopName;
  final String shopSlug;
  final String role;
  final String status;

  bool get isActive => status == 'active';
  bool get canManageShop => role == 'owner' || role == 'manager';
}

enum ActiveRoleMode { customer, shopMember }

/// Active role & tenant context validated against server-returned memberships.
class ActiveRoleContext {
  const ActiveRoleContext.customer()
      : mode = ActiveRoleMode.customer,
        membership = null;

  const ActiveRoleContext.shopMember(ShopMembershipSummary this.membership)
      : mode = ActiveRoleMode.shopMember;

  final ActiveRoleMode mode;
  final ShopMembershipSummary? membership;

  String get displayLabel => mode == ActiveRoleMode.customer
      ? 'Müşteri Modu'
      : '${membership!.shopName} (${_roleLabel(membership!.role)})';

  static String _roleLabel(String role) => switch (role) {
        'owner' => 'İşletme Sahibi',
        'manager' => 'Yönetici',
        'staff' => 'Berber',
        _ => role,
      };
}
