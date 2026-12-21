import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:barber_platform_mobile/features/reviews/review_repository.dart';
import 'package:flutter/material.dart';

class ReportBlockAppealScreen extends StatefulWidget {
  const ReportBlockAppealScreen({
    super.key,
    required this.repository,
    required this.reviewId,
    this.canAppeal = false,
  });

  final ReviewRepository repository;
  final String reviewId;
  final bool canAppeal;

  @override
  State<ReportBlockAppealScreen> createState() =>
      _ReportBlockAppealScreenState();
}

class _ReportBlockAppealScreenState extends State<ReportBlockAppealScreen> {
  String _reportReason = 'profanity';
  final TextEditingController _detailsController = TextEditingController();
  final TextEditingController _appealController = TextEditingController();
  String? _statusMessage;
  bool _busy = false;

  @override
  void dispose() {
    _detailsController.dispose();
    _appealController.dispose();
    super.dispose();
  }

  Future<void> _submitReport() async {
    setState(() {
      _busy = true;
      _statusMessage = null;
    });
    try {
      await widget.repository.reportReview(
        reviewId: widget.reviewId,
        reason: _reportReason,
        details: _detailsController.text.trim().isEmpty
            ? null
            : _detailsController.text.trim(),
      );
      if (!mounted) return;
      setState(() {
        _busy = false;
        _statusMessage = 'Şikâyetiniz moderasyon ekibine iletildi (SLA: 24 saat).';
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _busy = false;
        _statusMessage = e.message;
      });
    }
  }

  Future<void> _blockAuthor() async {
    setState(() {
      _busy = true;
      _statusMessage = null;
    });
    try {
      await widget.repository.blockAuthor(
        reviewId: widget.reviewId,
        reason: 'Kullanıcı tarafından engellendi',
      );
      if (!mounted) return;
      setState(() {
        _busy = false;
        _statusMessage = 'Bu kullanıcının yorumları artık sizin için gizlenecek.';
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _busy = false;
        _statusMessage = e.message;
      });
    }
  }

  Future<void> _submitAppeal() async {
    setState(() {
      _busy = true;
      _statusMessage = null;
    });
    try {
      await widget.repository.appealReview(
        reviewId: widget.reviewId,
        reason: _appealController.text.trim(),
      );
      if (!mounted) return;
      setState(() {
        _busy = false;
        _statusMessage = 'İtirazınız alındı (SLA: 48 saat).';
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _busy = false;
        _statusMessage = e.message;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Güvenlik, Şikâyet ve İtiraz')),
      body: ListView(
        padding: const EdgeInsets.all(AppSpacing.md),
        children: [
          if (_statusMessage != null)
            Padding(
              padding: const EdgeInsets.only(bottom: AppSpacing.md),
              child: Text(_statusMessage!, key: const Key('moderation-feedback')),
            ),
          Text('Yorumu Şikâyet Et', style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: AppSpacing.xs),
          DropdownButtonFormField<String>(
            initialValue: _reportReason,
            items: const [
              DropdownMenuItem(value: 'profanity', child: Text('Küfür / Argo')),
              DropdownMenuItem(value: 'harassment', child: Text('Taciz / Hakaret')),
              DropdownMenuItem(value: 'spam', child: Text('Spam / Reklam')),
              DropdownMenuItem(value: 'fake_review', child: Text('Sahte Yorum')),
              DropdownMenuItem(value: 'pii_leak', child: Text('Kişisel Veri İfşası')),
            ],
            onChanged: (val) {
              if (val != null) setState(() => _reportReason = val);
            },
          ),
          const SizedBox(height: AppSpacing.sm),
          TextField(
            key: const Key('report-details-input'),
            controller: _detailsController,
            decoration: const InputDecoration(
              labelText: 'Ek açıklama (isteğe bağlı)',
              border: OutlineInputBorder(),
            ),
          ),
          const SizedBox(height: AppSpacing.sm),
          FilledButton(
            key: const Key('submit-report-button'),
            onPressed: _busy ? null : _submitReport,
            child: const Text('Şikâyeti Gönder'),
          ),
          const SizedBox(height: AppSpacing.md),
          OutlinedButton.icon(
            key: const Key('block-author-button'),
            onPressed: _busy ? null : _blockAuthor,
            icon: const Icon(Icons.block),
            label: const Text('Yorum Sahibini Engelle'),
          ),
          if (widget.canAppeal) ...[
            const Divider(height: AppSpacing.lg),
            Text('Moderasyon Kararına İtiraz',
                style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: AppSpacing.sm),
            TextField(
              key: const Key('appeal-reason-input'),
              controller: _appealController,
              decoration: const InputDecoration(
                labelText: 'İtiraz gerekçeniz',
                border: OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: AppSpacing.sm),
            FilledButton(
              key: const Key('submit-appeal-button'),
              onPressed: _busy ? null : _submitAppeal,
              child: const Text('İtiraz Gönder'),
            ),
          ],
          const Divider(height: AppSpacing.lg),
          const Text(
            'Destek: destek@barberplatform.local • Yüksek öncelikli şikâyet SLA: 4 saat',
          ),
        ],
      ),
    );
  }
}
