import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/features/reviews/review_models.dart';

class ReviewRepository {
  ReviewRepository(this._apiClient);

  final ApiClient _apiClient;

  Future<ReviewPolicy> getPolicy() async {
    final json = await _apiClient.getJson('/api/v1/reviews/policy', authenticated: false);
    return ReviewPolicy.fromJson(json);
  }

  Future<ReviewAuthorRecord> createReview({
    required String bookingId,
    required int rating,
    String? commentText,
  }) async {
    final json = await _apiClient.postJson(
      '/api/v1/reviews',
      body: <String, dynamic>{
        'booking_id': bookingId,
        'rating': rating,
        'comment_text': commentText,
      },
    );
    return ReviewAuthorRecord.fromJson(json);
  }

  Future<ReviewAuthorRecord> editReviewComment({
    required String reviewId,
    String? commentText,
  }) async {
    final json = await _apiClient.patchJson(
      '/api/v1/reviews/$reviewId/comment',
      body: <String, dynamic>{'comment_text': commentText},
    );
    return ReviewAuthorRecord.fromJson(json);
  }

  Future<List<PublicReviewItem>> listShopReviews(String shopId) async {
    final json = await _apiClient.getJson('/api/v1/shops/$shopId/reviews');
    final items = (json['items'] as List<dynamic>? ?? const []);
    return items
        .map((e) => PublicReviewItem.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<void> reportReview({
    required String reviewId,
    required String reason,
    String? details,
  }) async {
    await _apiClient.postJson(
      '/api/v1/reviews/$reviewId/reports',
      body: <String, dynamic>{
        'reason': reason,
        'details': details,
      },
    );
  }

  Future<void> blockAuthor({
    required String reviewId,
    String? reason,
  }) async {
    await _apiClient.postJson(
      '/api/v1/reviews/$reviewId/block-author',
      body: <String, dynamic>{'reason': reason},
    );
  }

  Future<void> appealReview({
    required String reviewId,
    required String reason,
  }) async {
    await _apiClient.postJson(
      '/api/v1/reviews/$reviewId/appeals',
      body: <String, dynamic>{'reason': reason},
    );
  }
}
