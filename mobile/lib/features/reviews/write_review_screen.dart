import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:barber_platform_mobile/features/reviews/review_models.dart';
import 'package:barber_platform_mobile/features/reviews/review_repository.dart';
import 'package:flutter/material.dart';

class WriteReviewScreen extends StatefulWidget {
  const WriteReviewScreen({
    super.key,
    required this.repository,
    required this.bookingId,
    this.existingReview,
  });

  final ReviewRepository repository;
  final String bookingId;
  final ReviewAuthorRecord? existingReview;

  @override
  State<WriteReviewScreen> createState() => _WriteReviewScreenState();
}

class _WriteReviewScreenState extends State<WriteReviewScreen> {
  late int _rating;
  late final TextEditingController _commentController;
  bool _submitting = false;
  ReviewAuthorRecord? _saved;
  String? _error;

  @override
  void initState() {
    super.initState();
    _saved = widget.existingReview;
    _rating = widget.existingReview?.rating ?? 5;
    _commentController = TextEditingController(
      text: widget.existingReview?.commentText ?? '',
    );
  }

  @override
  void dispose() {
    _commentController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      final text = _commentController.text.trim();
      final result = _saved == null
          ? await widget.repository.createReview(
              bookingId: widget.bookingId,
              rating: _rating,
              commentText: text.isEmpty ? null : text,
            )
          : await widget.repository.editReviewComment(
              reviewId: _saved!.id,
              commentText: text.isEmpty ? null : text,
            );
      if (!mounted) return;
      setState(() {
        _saved = result;
        _submitting = false;
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.message;
        _submitting = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Randevuyu Değerlendir')),
      body: ListView(
        padding: const EdgeInsets.all(AppSpacing.md),
        children: [
          const Card(
            child: Padding(
              padding: EdgeInsets.all(AppSpacing.md),
              child: Text(
                'Herkese açık alanda adınız yerine takma ad (pseudonym) gösterilir. '
                'Güvenlik ve yasal uyumluluk amacıyla yetkili moderatörler denetim '
                'kayıtlarına erişebilir; tam anonimlik vaat edilmez.',
              ),
            ),
          ),
          const SizedBox(height: AppSpacing.md),
          Text('Puanınız: $_rating / 5'),
          Row(
            children: List.generate(5, (index) {
              final star = index + 1;
              return IconButton(
                key: Key('review-star-$star'),
                onPressed: _saved != null
                    ? null
                    : () => setState(() => _rating = star),
                icon: Icon(
                  star <= _rating ? Icons.star : Icons.star_border,
                  color: Colors.amber,
                ),
              );
            }),
          ),
          const SizedBox(height: AppSpacing.sm),
          TextField(
            key: const Key('review-comment-input'),
            controller: _commentController,
            maxLines: 4,
            maxLength: 1000,
            decoration: const InputDecoration(
              labelText: 'Yorumunuz (isteğe bağlı)',
              border: OutlineInputBorder(),
            ),
          ),
          if (_error != null) ...[
            const SizedBox(height: AppSpacing.sm),
            Text(_error!, style: const TextStyle(color: Colors.red)),
          ],
          if (_saved != null) ...[
            const SizedBox(height: AppSpacing.sm),
            Text(
              'Durum: ${_saved!.status} (${_saved!.moderationDecision})',
              key: const Key('review-moderation-status'),
            ),
          ],
          const SizedBox(height: AppSpacing.md),
          FilledButton(
            key: const Key('submit-review-button'),
            onPressed: _submitting ? null : _submit,
            child: Text(
              _saved == null ? 'Yorumu Gönder' : 'Yorumu Düzenle ve Yeniden Gönder',
            ),
          ),
        ],
      ),
    );
  }
}
