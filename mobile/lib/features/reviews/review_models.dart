class ReviewAuthorRecord {
  const ReviewAuthorRecord({
    required this.id,
    required this.shopId,
    required this.bookingId,
    required this.staffProfileId,
    required this.rating,
    required this.commentText,
    required this.authorPseudonym,
    required this.status,
    required this.moderationDecision,
    this.moderationReasonCode,
    required this.createdAt,
    required this.updatedAt,
  });

  final String id;
  final String shopId;
  final String bookingId;
  final String staffProfileId;
  final int rating;
  final String? commentText;
  final String authorPseudonym;
  final String status;
  final String moderationDecision;
  final String? moderationReasonCode;
  final DateTime createdAt;
  final DateTime updatedAt;

  bool get canEditOrAppeal =>
      status == 'flagged_for_review' || status == 'rejected' || status == 'hidden';

  factory ReviewAuthorRecord.fromJson(Map<String, dynamic> json) {
    return ReviewAuthorRecord(
      id: json['id'] as String,
      shopId: json['shop_id'] as String,
      bookingId: json['booking_id'] as String,
      staffProfileId: json['staff_profile_id'] as String,
      rating: (json['rating'] as num).toInt(),
      commentText: json['comment_text'] as String?,
      authorPseudonym: json['author_pseudonym'] as String,
      status: json['status'] as String,
      moderationDecision: json['moderation_decision'] as String,
      moderationReasonCode: json['moderation_reason_code'] as String?,
      createdAt: DateTime.parse(json['created_at'] as String),
      updatedAt: DateTime.parse(json['updated_at'] as String),
    );
  }
}

class PublicReviewItem {
  const PublicReviewItem({
    required this.id,
    required this.shopId,
    required this.staffProfileId,
    required this.rating,
    required this.commentText,
    required this.authorPseudonym,
    required this.createdAt,
  });

  final String id;
  final String shopId;
  final String staffProfileId;
  final int rating;
  final String? commentText;
  final String authorPseudonym;
  final DateTime createdAt;

  factory PublicReviewItem.fromJson(Map<String, dynamic> json) {
    return PublicReviewItem(
      id: json['id'] as String,
      shopId: json['shop_id'] as String,
      staffProfileId: json['staff_profile_id'] as String,
      rating: (json['rating'] as num).toInt(),
      commentText: json['comment_text'] as String?,
      authorPseudonym: json['author_pseudonym'] as String,
      createdAt: DateTime.parse(json['created_at'] as String),
    );
  }
}

class ReviewPolicy {
  const ReviewPolicy({
    required this.anonymityNotice,
    required this.supportContact,
    required this.moderationSlaHours,
  });

  final String anonymityNotice;
  final String supportContact;
  final Map<String, int> moderationSlaHours;

  factory ReviewPolicy.fromJson(Map<String, dynamic> json) {
    final rawSla = (json['moderation_sla_hours'] as Map<String, dynamic>?) ?? const {};
    return ReviewPolicy(
      anonymityNotice: json['anonymity_notice'] as String,
      supportContact: json['support_contact'] as String,
      moderationSlaHours: rawSla.map(
        (key, value) => MapEntry(key, (value as num).toInt()),
      ),
    );
  }
}
