import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/features/trust_loyalty/trust_loyalty_models.dart';

class TrustLoyaltyRepository {
  TrustLoyaltyRepository(this._apiClient);

  final ApiClient _apiClient;

  Future<ShopTrustPolicy> getShopPolicy(String shopId) async {
    final json = await _apiClient.getJson(
      '/api/v1/shops/$shopId/policies/trust',
      authenticated: false,
    );
    return ShopTrustPolicy.fromJson(json);
  }

  Future<CustomerTrustSummary> getTrustSummary(String shopId) async {
    final json = await _apiClient.getJson('/api/v1/shops/$shopId/trust/me');
    return CustomerTrustSummary.fromJson(json);
  }

  Future<void> disputeRiskEvent({
    required String riskEventId,
    required String reason,
    String? evidenceNote,
  }) async {
    await _apiClient.postJson(
      '/api/v1/trust/risk-events/$riskEventId/dispute',
      body: <String, dynamic>{
        'reason': reason,
        'evidence_note': evidenceNote,
      },
    );
  }

  Future<LoyaltySummary> getLoyaltySummary(String shopId) async {
    final json = await _apiClient.getJson('/api/v1/shops/$shopId/loyalty/me');
    return LoyaltySummary.fromJson(json);
  }

  Future<void> redeemReward({
    required String rewardId,
    required String bookingId,
  }) async {
    await _apiClient.postJson(
      '/api/v1/trust/loyalty/redeem',
      body: <String, dynamic>{
        'reward_id': rewardId,
        'booking_id': bookingId,
      },
    );
  }
}
