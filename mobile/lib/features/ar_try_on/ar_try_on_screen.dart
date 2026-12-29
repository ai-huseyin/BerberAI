import 'package:barber_platform_mobile/core/permissions/permission_handler.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:barber_platform_mobile/core/widgets/async_state_view.dart';
import 'package:barber_platform_mobile/features/ar_try_on/ar_try_on_engine.dart';
import 'package:barber_platform_mobile/features/ar_try_on/ar_try_on_models.dart';
import 'package:barber_platform_mobile/features/ar_try_on/ar_try_on_repository.dart';
import 'package:barber_platform_mobile/features/style_assistant/style_assistant_models.dart';
import 'package:flutter/material.dart';

class ArTryOnScreen extends StatefulWidget {
  const ArTryOnScreen({
    super.key,
    required this.repository,
    required this.onTransferToBooking,
    this.initialStyleCode,
    this.permissionGateway,
    this.frameSampler = const DefaultSyntheticArFrameSampler(),
    this.deviceCapabilities = ArDeviceCapabilities.defaultSupported,
    this.engine = const ArTryOnEngine(),
  });

  final ArTryOnRepository repository;
  final ValueChanged<HairModelBookingDraft> onTransferToBooking;
  final String? initialStyleCode;
  final PermissionGateway? permissionGateway;
  final ArFrameSampler frameSampler;
  final ArDeviceCapabilities deviceCapabilities;
  final ArTryOnEngine engine;

  @override
  State<ArTryOnScreen> createState() => _ArTryOnScreenState();
}

class _ArTryOnScreenState extends State<ArTryOnScreen> {
  AsyncViewState _viewState = AsyncViewState.loading;
  List<ArHairAsset> _assets = const [];
  ArPrivacyNotice _privacyNotice = ArPrivacyNotice.defaultNotice;
  ArHairAsset? _selectedAsset;

  bool _consentAccepted = false;
  bool _hasCameraPermission = false;
  bool _previewStarted = false;
  bool _savedWithExplicitConfirmation = false;

  ArPreviewTransform? _transform;

  @override
  void initState() {
    super.initState();
    _loadAssets();
  }

  Future<void> _loadAssets() async {
    setState(() => _viewState = AsyncViewState.loading);
    final bundle = await widget.repository.loadAssets();
    if (!mounted) return;
    ArHairAsset? initial;
    if (bundle.assets.isNotEmpty) {
      initial = bundle.assets.firstWhere(
        (a) => a.styleCode == widget.initialStyleCode,
        orElse: () => bundle.assets.first,
      );
    }
    setState(() {
      _assets = bundle.assets;
      _privacyNotice = bundle.privacyNotice;
      _selectedAsset = initial;
      _viewState = AsyncViewState.ready;
    });
  }

  Future<void> _startArPreview() async {
    if (!_consentAccepted) return;

    final gateway = widget.permissionGateway;
    bool granted = true;
    if (gateway != null) {
      final status = await gateway.request(PermissionType.camera);
      granted = status == PermissionOutcome.granted;
    }

    SyntheticArFrame? frame;
    if (granted && widget.deviceCapabilities.isHardwareTierSupported) {
      frame = await widget.frameSampler.captureEphemeralFrame();
    }

    final transform = widget.engine.evaluate(
      hasCameraPermission: granted,
      capabilities: widget.deviceCapabilities,
      frame: frame,
    );

    if (!mounted) return;
    setState(() {
      _hasCameraPermission = granted;
      _previewStarted = true;
      _transform = transform;
    });

    final selected = _selectedAsset;
    if (selected != null) {
      await widget.repository.recordTelemetry(
        styleCode: selected.styleCode,
        liveArActive: transform.liveArActive,
        fallbackReason: transform.fallbackReason,
        fps: widget.deviceCapabilities.measuredFps,
        cameraLatencyMs: widget.deviceCapabilities.cameraLatencyMs,
      );
    }
  }

  void _activateStaticFallback() {
    final transform = widget.engine.evaluate(
      hasCameraPermission: false,
      capabilities: widget.deviceCapabilities,
    );
    setState(() {
      _previewStarted = true;
      _hasCameraPermission = false;
      _transform = transform;
    });
  }

  Future<void> _requestExplicitSave() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) {
        return AlertDialog(
          key: const Key('ar-save-confirm-dialog'),
          title: const Text('Önizlemeyi Cihaza Kaydet'),
          content: const Text(
            'Kamera görüntüsü varsayılan olarak saklanmaz ve sunucuya yüklenmez. '
            'Yalnızca bu önizleme karesini kendi cihazınıza kaydetmek istediğinizi '
            'onaylıyor musunuz?',
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(false),
              child: const Text('Vazgeç'),
            ),
            FilledButton(
              key: const Key('ar-save-confirm-btn'),
              onPressed: () => Navigator.of(dialogContext).pop(true),
              child: const Text('Evet, Cihaza Kaydet'),
            ),
          ],
        );
      },
    );

    if (confirmed == true && mounted) {
      setState(() => _savedWithExplicitConfirmation = true);
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Önizleme yalnızca cihazınıza kaydedildi (sunucuya yüklenmedi).'),
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('AR Saç Modeli Deneme')),
      body: AsyncStateView(
        state: _viewState,
        onRetry: _loadAssets,
        child: ListView(
          padding: const EdgeInsets.all(AppSpacing.md),
          children: [
            _buildConsentCard(),
            const SizedBox(height: AppSpacing.md),
            if (_previewStarted && _transform != null) ...[
              _buildPreviewStage(_transform!),
              const SizedBox(height: AppSpacing.md),
            ],
            _buildAssetSelector(),
            const SizedBox(height: AppSpacing.md),
            if (_selectedAsset != null) _buildBookingTransferCard(_selectedAsset!),
          ],
        ),
      ),
    );
  }

  Widget _buildConsentCard() {
    return Card(
      key: const Key('ar-consent-card'),
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.md),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Gizlilik Odaklı Canlı AR Önizleme',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const SizedBox(height: AppSpacing.xs),
            Text(_privacyNotice.disclaimer),
            const SizedBox(height: AppSpacing.xs),
            Text(
              '• Varsayılan kamera kaydı: ${_privacyNotice.defaultCameraStorageEnabled ? "Açık" : "Kapalı"}\n'
              '• Sunucuya yükleme: ${_privacyNotice.serverUploadEnabled ? "Açık" : "Kapalı"}\n'
              '• Yüz tanıma / kimlik çıkarımı: ${_privacyNotice.faceRecognitionEnabled ? "Açık" : "Kapalı"}',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: AppSpacing.xs),
            CheckboxListTile(
              key: const Key('ar-consent-checkbox'),
              contentPadding: EdgeInsets.zero,
              value: _consentAccepted,
              onChanged: (val) => setState(() => _consentAccepted = val ?? false),
              title: const Text(
                'Kamera görüntüsünün yalnızca cihaz içinde önizleme için '
                'kullanılmasını onaylıyorum.',
              ),
            ),
            Wrap(
              spacing: AppSpacing.sm,
              runSpacing: AppSpacing.sm,
              children: [
                FilledButton.icon(
                  key: const Key('ar-start-button'),
                  onPressed: _consentAccepted ? _startArPreview : null,
                  icon: const Icon(Icons.videocam_outlined),
                  label: const Text('Canlı AR Başlat'),
                ),
                OutlinedButton.icon(
                  key: const Key('ar-static-fallback-button'),
                  onPressed: _activateStaticFallback,
                  icon: const Icon(Icons.image_outlined),
                  label: const Text('Kamerasız Statik Önizleme'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildPreviewStage(ArPreviewTransform transform) {
    final selected = _selectedAsset;
    return Card(
      key: const Key('ar-preview-stage'),
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.md),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(
                  transform.liveArActive
                      ? Icons.center_focus_strong
                      : Icons.layers_outlined,
                ),
                const SizedBox(width: AppSpacing.xs),
                Expanded(
                  child: Text(
                    transform.liveArActive
                        ? 'Canlı AR Önizleme Aktif (${widget.deviceCapabilities.measuredFps.toStringAsFixed(0)} FPS)'
                        : 'Statik 2D Fallback Modu',
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                ),
              ],
            ),
            if (!transform.liveArActive || transform.warnings.isNotEmpty) ...[
              const SizedBox(height: AppSpacing.xs),
              Container(
                key: const Key('ar-fallback-banner'),
                width: double.infinity,
                padding: const EdgeInsets.all(AppSpacing.sm),
                decoration: BoxDecoration(
                  color: Theme.of(context).colorScheme.surfaceContainerHighest,
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Text(
                  transform.warnings.join('\n'),
                  style: Theme.of(context).textTheme.bodySmall,
                ),
              ),
            ],
            const SizedBox(height: AppSpacing.md),
            Center(
              child: Container(
                width: 220,
                height: 220,
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(16),
                  color: Theme.of(context).colorScheme.surfaceContainerLow,
                  border: Border.all(
                    color: Theme.of(context).colorScheme.outlineVariant,
                  ),
                ),
                child: CustomPaint(
                  painter: _ArHairOverlayPainter(
                    styleCode: selected?.styleCode ?? 'taper_fade_textured',
                    offsetX: transform.offsetX,
                    offsetY: transform.offsetY,
                    rotationRadians: transform.rotationRadians,
                    liveArActive: transform.liveArActive && _hasCameraPermission,
                  ),
                ),
              ),
            ),
            const SizedBox(height: AppSpacing.sm),
            Row(
              children: [
                OutlinedButton.icon(
                  key: const Key('ar-save-request-button'),
                  onPressed: _requestExplicitSave,
                  icon: const Icon(Icons.save_alt_outlined),
                  label: Text(
                    _savedWithExplicitConfirmation
                        ? 'Cihaza Kaydedildi'
                        : 'Önizlemeyi Kaydet',
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildAssetSelector() {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.md),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Katalogdaki AR Saç Modelleri',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const SizedBox(height: AppSpacing.sm),
            Wrap(
              spacing: AppSpacing.xs,
              runSpacing: AppSpacing.xs,
              children: _assets.map((asset) {
                final selected = _selectedAsset?.styleCode == asset.styleCode;
                return ChoiceChip(
                  key: Key('ar-asset-${asset.styleCode}'),
                  label: Text(asset.styleName),
                  selected: selected,
                  onSelected: (_) => setState(() => _selectedAsset = asset),
                );
              }).toList(),
            ),
            if (_selectedAsset != null) ...[
              const SizedBox(height: AppSpacing.sm),
              Text(
                'Lisans: ${_selectedAsset!.licenseType} '
                '(${_selectedAsset!.licenseVerified ? "Doğrulandı" : "Bekliyor"})',
                style: Theme.of(context).textTheme.bodySmall,
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildBookingTransferCard(ArHairAsset asset) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.md),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(asset.styleName, style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: AppSpacing.xs),
            Text(
              'Tahmini süre: ${asset.estimatedDurationMinutes} dk • '
              '${asset.suggestedServiceCategory}',
            ),
            const SizedBox(height: AppSpacing.xs),
            Text(
              'Berber notu: ${asset.barberNotesTemplate}',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: AppSpacing.sm),
            FilledButton.icon(
              key: const Key('ar-transfer-to-booking-button'),
              onPressed: () {
                widget.onTransferToBooking(
                  HairModelBookingDraft(
                    styleName: asset.styleName,
                    referenceCode: asset.styleCode,
                    notes: asset.barberNotesTemplate,
                  ),
                );
              },
              icon: const Icon(Icons.event_available_outlined),
              label: const Text('Bu Modeli Randevuya Aktar'),
            ),
          ],
        ),
      ),
    );
  }
}

class _ArHairOverlayPainter extends CustomPainter {
  _ArHairOverlayPainter({
    required this.styleCode,
    required this.offsetX,
    required this.offsetY,
    required this.rotationRadians,
    required this.liveArActive,
  });

  final String styleCode;
  final double offsetX;
  final double offsetY;
  final double rotationRadians;
  final bool liveArActive;

  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width / 2, size.height / 2 + 12);
    final headPaint = Paint()
      ..color = liveArActive ? const Color(0xFFD6B99B) : const Color(0xFFBDBDBD)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2.5;

    // Synthetic neutral head silhouette (no real face/biometrics).
    canvas.drawOval(
      Rect.fromCenter(center: center, width: 92, height: 118),
      headPaint,
    );

    canvas.save();
    canvas.translate(center.dx + offsetX, center.dy - 44 + offsetY);
    canvas.rotate(rotationRadians);

    final hairPaint = Paint()
      ..color = const Color(0xFF2B2D42)
      ..style = PaintingStyle.fill;

    final hairRect = Rect.fromCenter(
      center: Offset.zero,
      width: styleCode.contains('buzz') ? 88 : 102,
      height: styleCode.contains('layered') ? 60 : 44,
    );
    canvas.drawRRect(
      RRect.fromRectAndRadius(hairRect, const Radius.circular(22)),
      hairPaint,
    );
    canvas.restore();
  }

  @override
  bool shouldRepaint(covariant _ArHairOverlayPainter oldDelegate) {
    return oldDelegate.styleCode != styleCode ||
        oldDelegate.offsetX != offsetX ||
        oldDelegate.offsetY != offsetY ||
        oldDelegate.rotationRadians != rotationRadians ||
        oldDelegate.liveArActive != liveArActive;
  }
}
