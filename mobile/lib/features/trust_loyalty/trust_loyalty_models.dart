class ShopTrustPolicy {
  const ShopTrustPolicy({
    required this.shopId,
    required this.freeCancelBeforeMinutes,
    required this.rescheduleBeforeMinutes,
    required this.maxReschedulesPerBooking,
    required this.lateToleranceMinutes,
    required this.depositMode,
    required this.depositRate,
    required this.loyaltyEnabled,
  });

  final String shopId;
  final int freeCancelBeforeMinutes;
  final int rescheduleBeforeMinutes;
  final int maxReschedulesPerBooking;
  final int lateToleranceMinutes;
  final String depositMode;
  final String depositRate;
  final bool loyaltyEnabled;

  factory ShopTrustPolicy.fromJson(Map<String, dynamic> json) {
    return ShopTrustPolicy(
      shopId: json['shop_id'] as String,
      freeCancelBeforeMinutes: (json['free_cancel_before_minutes'] as num).toInt(),
      rescheduleBeforeMinutes: (json['reschedule_before_minutes'] as num).toInt(),
      maxReschedulesPerBooking: (json['max_reschedules_per_booking'] as num).toInt(),
      lateToleranceMinutes: (json['late_tolerance_minutes'] as num).toInt(),
      depositMode: json['deposit_mode'] as String,
      depositRate: json['deposit_rate'].toString(),
      loyaltyEnabled: json['loyalty_enabled'] as bool,
    );
  }
}

class BehaviorRuleItem {
  const BehaviorRuleItem({
    required this.code,
    required this.title,
    required this.description,
  });

  final String code;
  final String title;
  final String description;

  factory BehaviorRuleItem.fromJson(Map<String, dynamic> json) {
    return BehaviorRuleItem(
      code: json['code'] as String,
      title: json['title'] as String,
      description: json['description'] as String,
    );
  }
}

class TrustRiskEventItem {
  const TrustRiskEventItem({
    required this.id,
    required this.shopId,
    this.bookingId,
    required this.eventType,
    required this.purpose,
    required this.explanation,
    required this.status,
    required this.expiresAt,
    required this.canDispute,
    required this.createdAt,
  });

  final String id;
  final String shopId;
  final String? bookingId;
  final String eventType;
  final String purpose;
  final String explanation;
  final String status;
  final DateTime expiresAt;
  final bool canDispute;
  final DateTime createdAt;

  factory TrustRiskEventItem.fromJson(Map<String, dynamic> json) {
    return TrustRiskEventItem(
      id: json['id'] as String,
      shopId: json['shop_id'] as String,
      bookingId: json['booking_id'] as String?,
      eventType: json['event_type'] as String,
      purpose: json['purpose'] as String,
      explanation: json['explanation'] as String,
      status: json['status'] as String,
      expiresAt: DateTime.parse(json['expires_at'] as String),
      canDispute: json['can_dispute'] as bool,
      createdAt: DateTime.parse(json['created_at'] as String),
    );
  }
}

class CustomerTrustSummary {
  const CustomerTrustSummary({
    required this.shopId,
    required this.statusLabel,
    required this.depositRequiredForNextBooking,
    required this.depositReason,
    required this.exemptionActive,
    required this.noShowCount,
    required this.lateCancelCount,
    required this.behaviorRules,
    required this.activeRiskEvents,
  });

  final String shopId;
  final String statusLabel;
  final bool depositRequiredForNextBooking;
  final String depositReason;
  final bool exemptionActive;
  final int noShowCount;
  final int lateCancelCount;
  final List<BehaviorRuleItem> behaviorRules;
  final List<TrustRiskEventItem> activeRiskEvents;

  factory CustomerTrustSummary.fromJson(Map<String, dynamic> json) {
    final rulesJson = (json['behavior_rules'] as List<dynamic>? ?? const []);
    final eventsJson = (json['active_risk_events'] as List<dynamic>? ?? const []);
    return CustomerTrustSummary(
      shopId: json['shop_id'] as String,
      statusLabel: json['status_label'] as String,
      depositRequiredForNextBooking: json['deposit_required_for_next_booking'] as bool,
      depositReason: json['deposit_reason'] as String,
      exemptionActive: json['exemption_active'] as bool,
      noShowCount: (json['no_show_count'] as num).toInt(),
      lateCancelCount: (json['late_cancel_count'] as num).toInt(),
      behaviorRules: rulesJson
          .map((e) => BehaviorRuleItem.fromJson(e as Map<String, dynamic>))
          .toList(),
      activeRiskEvents: eventsJson
          .map((e) => TrustRiskEventItem.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }
}

class LoyaltyAccount {
  const LoyaltyAccount({
    required this.id,
    required this.shopId,
    required this.customerUserId,
    required this.pointsBalance,
    required this.noShowCount,
    required this.lateCancelCount,
    required this.updatedAt,
  });

  final String id;
  final String shopId;
  final String customerUserId;
  final int pointsBalance;
  final int noShowCount;
  final int lateCancelCount;
  final DateTime updatedAt;

  factory LoyaltyAccount.fromJson(Map<String, dynamic> json) {
    return LoyaltyAccount(
      id: json['id'] as String,
      shopId: json['shop_id'] as String,
      customerUserId: json['customer_user_id'] as String,
      pointsBalance: (json['points_balance'] as num).toInt(),
      noShowCount: (json['no_show_count'] as num).toInt(),
      lateCancelCount: (json['late_cancel_count'] as num).toInt(),
      updatedAt: DateTime.parse(json['updated_at'] as String),
    );
  }
}

class LoyaltyTransaction {
  const LoyaltyTransaction({
    required this.id,
    required this.shopId,
    required this.loyaltyAccountId,
    this.bookingId,
    required this.txType,
    required this.pointsDelta,
    required this.note,
    this.expiresAt,
    required this.createdAt,
  });

  final String id;
  final String shopId;
  final String loyaltyAccountId;
  final String? bookingId;
  final String txType;
  final int pointsDelta;
  final String note;
  final DateTime? expiresAt;
  final DateTime createdAt;

  factory LoyaltyTransaction.fromJson(Map<String, dynamic> json) {
    return LoyaltyTransaction(
      id: json['id'] as String,
      shopId: json['shop_id'] as String,
      loyaltyAccountId: json['loyalty_account_id'] as String,
      bookingId: json['booking_id'] as String?,
      txType: json['tx_type'] as String,
      pointsDelta: (json['points_delta'] as num).toInt(),
      note: json['note'] as String,
      expiresAt: json['expires_at'] != null
          ? DateTime.parse(json['expires_at'] as String)
          : null,
      createdAt: DateTime.parse(json['created_at'] as String),
    );
  }
}

class LoyaltyReward {
  const LoyaltyReward({
    required this.id,
    required this.shopId,
    required this.name,
    this.description,
    required this.rewardType,
    required this.pointsCost,
    this.serviceId,
    this.discountAmount,
    this.discountPercent,
    required this.isActive,
  });

  final String id;
  final String shopId;
  final String name;
  final String? description;
  final String rewardType;
  final int pointsCost;
  final String? serviceId;
  final String? discountAmount;
  final int? discountPercent;
  final bool isActive;

  factory LoyaltyReward.fromJson(Map<String, dynamic> json) {
    return LoyaltyReward(
      id: json['id'] as String,
      shopId: json['shop_id'] as String,
      name: json['name'] as String,
      description: json['description'] as String?,
      rewardType: json['reward_type'] as String,
      pointsCost: (json['points_cost'] as num).toInt(),
      serviceId: json['service_id'] as String?,
      discountAmount: json['discount_amount']?.toString(),
      discountPercent: (json['discount_percent'] as num?)?.toInt(),
      isActive: json['is_active'] as bool,
    );
  }
}

class LoyaltySummary {
  const LoyaltySummary({
    required this.account,
    required this.transactions,
    required this.availableRewards,
  });

  final LoyaltyAccount account;
  final List<LoyaltyTransaction> transactions;
  final List<LoyaltyReward> availableRewards;

  factory LoyaltySummary.fromJson(Map<String, dynamic> json) {
    final txJson = (json['transactions'] as List<dynamic>? ?? const []);
    final rewardsJson = (json['available_rewards'] as List<dynamic>? ?? const []);
    return LoyaltySummary(
      account: LoyaltyAccount.fromJson(json['account'] as Map<String, dynamic>),
      transactions: txJson
          .map((e) => LoyaltyTransaction.fromJson(e as Map<String, dynamic>))
          .toList(),
      availableRewards: rewardsJson
          .map((e) => LoyaltyReward.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }
}
