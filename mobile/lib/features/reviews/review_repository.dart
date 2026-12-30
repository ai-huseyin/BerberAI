import 'package:barber_platform_mobile/core/demo/demo_data_store.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/features/reviews/review_models.dart';

class ReviewRepository {
  ReviewRepository(
    this._apiClient, {
    bool Function()? isDemoMode,
  }) : _isDemoMode = isDemoMode ?? (() => false);

  final ApiClient _apiClient;
  final bool Function() _isDemoMode;

  Future<ReviewPolicy> getPolicy() async {
    final json = await _apiClient.getJson('/reviews/policy', authenticated: false);
    return ReviewPolicy.fromJson(json);
  }

  Future<ReviewAuthorRecord> createReview({
    required String bookingId,
    required int rating,
    String? commentText,
    bool isAnonymous = false,
    String shopId = 'demo-shop-1',
  }) async {
    if (_isDemoMode()) {
      final item = DemoDataStore.instance.addReview(
        shopId: shopId,
        rating: rating,
        comment: commentText ?? '',
        isAnonymous: isAnonymous,
      );
      return ReviewAuthorRecord(
        id: item.id,
        shopId: shopId,
        bookingId: bookingId,
        staffProfileId: 'demo-staff-1',
        rating: rating,
        commentText: commentText,
        authorPseudonym: item.authorName,
        status: 'published',
        moderationDecision: 'approved',
        createdAt: item.createdAt,
        updatedAt: item.createdAt,
      );
    }
    final json = await _apiClient.postJson(
      '/reviews',
      body: <String, dynamic>{
        'booking_id': bookingId,
        'rating': rating,
        'comment_text': commentText,
        'is_anonymous': isAnonymous,
      },
    );
    return ReviewAuthorRecord.fromJson(json);
  }

  Future<ReviewAuthorRecord> editReviewComment({
    required String reviewId,
    String? commentText,
  }) async {
    final json = await _apiClient.patchJson(
      '/reviews/$reviewId/comment',
      body: <String, dynamic>{'comment_text': commentText},
    );
    return ReviewAuthorRecord.fromJson(json);
  }

  Future<List<PublicReviewItem>> listShopReviews(String shopId) async {
    if (_isDemoMode()) {
      return DemoDataStore.instance
          .reviewsForShop(shopId)
          .map(
            (r) => PublicReviewItem(
              id: r.id,
              shopId: r.shopId,
              staffProfileId: 'demo-staff-1',
              rating: r.rating,
              commentText: r.comment,
              authorPseudonym: r.authorName,
              createdAt: r.createdAt,
            ),
          )
          .toList();
    }
    final json = await _apiClient.getJson('/shops/$shopId/reviews', authenticated: false);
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
      '/reviews/$reviewId/reports',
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
      '/reviews/$reviewId/block-author',
      body: <String, dynamic>{'reason': reason},
    );
  }

  Future<void> appealReview({
    required String reviewId,
    required String reason,
  }) async {
    await _apiClient.postJson(
      '/reviews/$reviewId/appeals',
      body: <String, dynamic>{'reason': reason},
    );
  }
}
