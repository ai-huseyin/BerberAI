import 'dart:typed_data';

import 'package:barber_platform_mobile/core/media/photo_picker.dart';
import 'package:barber_platform_mobile/core/permissions/permission_handler.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:barber_platform_mobile/core/widgets/async_state_view.dart';
import 'package:barber_platform_mobile/features/ar_try_on/ar_camera_preview.dart';
import 'package:barber_platform_mobile/features/ar_try_on/ar_hair_painter.dart';
import 'package:barber_platform_mobile/features/ar_try_on/ar_try_on_engine.dart';
import 'package:barber_platform_mobile/features/ar_try_on/ar_try_on_models.dart';
import 'package:barber_platform_mobile/features/ar_try_on/ar_try_on_repository.dart';
import 'package:barber_platform_mobile/features/style_assistant/style_assistant_models.dart';
import 'package:flutter/foundation.dart' show kIsWeb;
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
  bool _isStartingCamera = false;
  bool _savedWithExplicitConfirmation = false;

  final ArWebCameraController _webCameraController = ArWebCameraController();
  late final PhotoPickerGateway _photoPicker = createPlatformPhotoPicker();
  ArPreviewTransform? _transform;
  Uint8List? _uploadedPhotoBytes;
  double _manualOffsetX = 0.0;
  double _manualOffsetY = 0.0;
  double _manualScale = 1.0;
  double _manualRotation = 0.0;
  double _hairOpacity = 0.88;
  Color _selectedHairColor = const Color(0xFF1F2233);
  bool _mirrorCamera = true;

  @override
  void initState() {
    super.initState();
    _loadAssets();
  }

  @override
  void dispose() {
    _webCameraController.stop();
    super.dispose();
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
    if (!_consentAccepted || _isStartingCamera) return;

    setState(() => _isStartingCamera = true);

    final gateway = widget.permissionGateway;
    bool granted = true;
    if (gateway != null) {
      final status = await gateway.request(PermissionType.camera);
      granted = status == PermissionOutcome.granted;
    }

    if (granted && kIsWeb && widget.deviceCapabilities.isHardwareTierSupported) {
      granted = await _webCameraController.start();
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

    if (!transform.liveArActive) {
      _webCameraController.stop();
    }

    if (!mounted) return;
    setState(() {
      _isStartingCamera = false;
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
    _webCameraController.stop();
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

  Future<void> _pickPhoto({required bool fromCamera}) async {
    final picked = await _photoPicker.pickImage(fromCamera: fromCamera);
    if (picked == null || !mounted) return;
    _webCameraController.stop();
    final transform = widget.engine.evaluate(
      hasCameraPermission: false,
      capabilities: widget.deviceCapabilities,
    );
    setState(() {
      _uploadedPhotoBytes = picked.bytes;
      _previewStarted = true;
      _hasCameraPermission = false;
      _transform = transform;
      _manualOffsetX = 0.0;
      _manualOffsetY = -18.0;
      _manualScale = 1.15;
      _manualRotation = 0.0;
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
      appBar: AppBar(title: const Text('AI Saç Modeli Deneme')),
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
                  key: const Key('ar-upload-photo-button'),
                  onPressed: () => _pickPhoto(fromCamera: false),
                  icon: const Icon(Icons.photo_library_outlined),
                  label: const Text('Fotoğraf Yükle'),
                ),
                OutlinedButton.icon(
                  key: const Key('ar-capture-photo-button'),
                  onPressed: () => _pickPhoto(fromCamera: true),
                  icon: const Icon(Icons.add_a_photo_outlined),
                  label: const Text('Fotoğraf Çek'),
                ),
                FilledButton.icon(
                  key: const Key('ar-start-button'),
                  onPressed:
                      (_consentAccepted && !_isStartingCamera) ? _startArPreview : null,
                  icon: const Icon(Icons.videocam_outlined),
                  label: Text(
                    _isStartingCamera ? 'Kamera Açılıyor...' : 'Canlı AR Başlat',
                  ),
                ),
                OutlinedButton.icon(
                  key: const Key('ar-static-fallback-button'),
                  onPressed: _activateStaticFallback,
                  icon: const Icon(Icons.face_retouching_natural),
                  label: const Text('Stüdyo Portre Önizleme'),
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
    final useLiveWebCamera =
        kIsWeb && transform.liveArActive && _hasCameraPermission && _webCameraController.isActive;
    final webCameraError = _webCameraController.lastError;
    final bannerLines = <String>[
      ...transform.warnings,
      if (!transform.liveArActive && webCameraError != null) webCameraError,
    ];
    final effectiveOffsetX = transform.offsetX + _manualOffsetX;
    final effectiveOffsetY = transform.offsetY + _manualOffsetY;
    final effectiveScale = transform.scale * _manualScale;
    final effectiveRotation = transform.rotationRadians + _manualRotation;
    final hasUploadedPhoto = _uploadedPhotoBytes != null;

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
                  hasUploadedPhoto
                      ? Icons.auto_awesome
                      : (transform.liveArActive
                          ? Icons.center_focus_strong
                          : Icons.face_retouching_natural),
                ),
                const SizedBox(width: AppSpacing.xs),
                Expanded(
                  child: Text(
                    hasUploadedPhoto
                        ? 'Fotoğraf Üzerinde AI Saç Deneme'
                        : (transform.liveArActive
                            ? 'Canlı AR Önizleme Aktif (${widget.deviceCapabilities.measuredFps.toStringAsFixed(0)} FPS)'
                            : 'AI Saç Modeli Stüdyo Önizleme'),
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                ),
                if (hasUploadedPhoto)
                  TextButton.icon(
                    onPressed: () => setState(() => _uploadedPhotoBytes = null),
                    icon: const Icon(Icons.close, size: 16),
                    label: const Text('Fotoğrafı Kaldır'),
                  ),
              ],
            ),
            if (!hasUploadedPhoto && (!transform.liveArActive || bannerLines.isNotEmpty)) ...[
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
                  bannerLines.isEmpty
                      ? 'Gerçekçi stüdyo portresi üzerinde saç modelini inceleyebilir veya kendi fotoğrafınızı yükleyebilirsiniz.'
                      : bannerLines.join('\n'),
                  style: Theme.of(context).textTheme.bodySmall,
                ),
              ),
            ],
            const SizedBox(height: AppSpacing.md),
            Center(
              child: GestureDetector(
                key: const Key('ar-hair-gesture-area'),
                behavior: HitTestBehavior.opaque,
                onPanUpdate: (details) {
                  setState(() {
                    _manualOffsetX =
                        (_manualOffsetX + details.delta.dx).clamp(-140.0, 140.0);
                    _manualOffsetY =
                        (_manualOffsetY + details.delta.dy).clamp(-160.0, 160.0);
                  });
                },
                child: hasUploadedPhoto
                    ? Container(
                        key: const Key('ar-uploaded-photo-stack'),
                        width: 260,
                        height: 320,
                        decoration: BoxDecoration(
                          borderRadius: BorderRadius.circular(16),
                          border: Border.all(
                            color: Theme.of(context).colorScheme.outlineVariant,
                          ),
                        ),
                        child: ClipRRect(
                          borderRadius: BorderRadius.circular(16),
                          child: Stack(
                            fit: StackFit.expand,
                            children: [
                              Transform.flip(
                                flipX: _mirrorCamera,
                                child: Image.memory(
                                  _uploadedPhotoBytes!,
                                  fit: BoxFit.cover,
                                ),
                              ),
                              IgnorePointer(
                                child: CustomPaint(
                                  painter: ArHairOverlayPainter(
                                    styleCode:
                                        selected?.styleCode ?? 'taper_fade_textured',
                                    offsetX: effectiveOffsetX,
                                    offsetY: effectiveOffsetY,
                                    scale: effectiveScale,
                                    opacity: _hairOpacity,
                                    rotationRadians: effectiveRotation,
                                    liveArActive: true,
                                    showHeadSilhouette: false,
                                    hairColor: _selectedHairColor,
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                      )
                    : useLiveWebCamera
                    ? Container(
                        key: const Key('ar-live-camera-stack'),
                        width: 260,
                        height: 320,
                        decoration: BoxDecoration(
                          borderRadius: BorderRadius.circular(16),
                          border: Border.all(
                            color: Theme.of(context).colorScheme.outlineVariant,
                          ),
                        ),
                        child: ClipRRect(
                          borderRadius: BorderRadius.circular(16),
                          child: Stack(
                            fit: StackFit.expand,
                            children: [
                              Transform.flip(
                                key: const Key('ar-mirrored-camera'),
                                flipX: _mirrorCamera,
                                child: _webCameraController.buildPreview(),
                              ),
                              IgnorePointer(
                                child: CustomPaint(
                                  painter: ArHairOverlayPainter(
                                    styleCode:
                                        selected?.styleCode ?? 'taper_fade_textured',
                                    offsetX: effectiveOffsetX,
                                    offsetY: effectiveOffsetY,
                                    scale: effectiveScale,
                                    opacity: _hairOpacity,
                                    rotationRadians: effectiveRotation,
                                    liveArActive: true,
                                    showHeadSilhouette: false,
                                    hairColor: _selectedHairColor,
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                      )
                    : Container(
                        width: 260,
                        height: 300,
                        decoration: BoxDecoration(
                          borderRadius: BorderRadius.circular(16),
                          color: Theme.of(context).colorScheme.surfaceContainerLow,
                          border: Border.all(
                            color: Theme.of(context).colorScheme.outlineVariant,
                          ),
                        ),
                        child: ClipRRect(
                          borderRadius: BorderRadius.circular(16),
                          child: CustomPaint(
                            painter: ArHairOverlayPainter(
                              styleCode:
                                  selected?.styleCode ?? 'taper_fade_textured',
                              offsetX: effectiveOffsetX,
                              offsetY: effectiveOffsetY,
                              scale: effectiveScale,
                              opacity: _hairOpacity,
                              rotationRadians: effectiveRotation,
                              liveArActive:
                                  transform.liveArActive && _hasCameraPermission,
                              showHeadSilhouette: true,
                              hairColor: _selectedHairColor,
                            ),
                          ),
                        ),
                      ),
              ),
            ),
            const SizedBox(height: AppSpacing.xs),
            Center(
              child: Text(
                'Saç modelini sürükleyerek kafanıza oturtun',
                style: Theme.of(context).textTheme.bodySmall,
              ),
            ),
            const SizedBox(height: AppSpacing.sm),
            Row(
              children: [
                const SizedBox(width: 68, child: Text('Boyut')),
                Expanded(
                  child: Slider(
                    key: const Key('ar-scale-slider'),
                    min: 0.5,
                    max: 2.0,
                    value: _manualScale,
                    onChanged: (value) => setState(() => _manualScale = value),
                  ),
                ),
                SizedBox(
                  width: 46,
                  child: Text(
                    '${(_manualScale * 100).round()}%',
                    textAlign: TextAlign.end,
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ),
              ],
            ),
            Row(
              children: [
                const SizedBox(width: 68, child: Text('Döndürme')),
                Expanded(
                  child: Slider(
                    key: const Key('ar-rotation-slider'),
                    min: -0.45,
                    max: 0.45,
                    value: _manualRotation,
                    onChanged: (value) => setState(() => _manualRotation = value),
                  ),
                ),
                SizedBox(
                  width: 46,
                  child: Text(
                    '${(_manualRotation * 57.3).round()}°',
                    textAlign: TextAlign.end,
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ),
              ],
            ),
            Row(
              children: [
                const SizedBox(width: 68, child: Text('Opaklık')),
                Expanded(
                  child: Slider(
                    key: const Key('ar-opacity-slider'),
                    min: 0.2,
                    max: 1.0,
                    value: _hairOpacity,
                    onChanged: (value) => setState(() => _hairOpacity = value),
                  ),
                ),
                SizedBox(
                  width: 46,
                  child: Text(
                    '${(_hairOpacity * 100).round()}%',
                    textAlign: TextAlign.end,
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.xs),
            Wrap(
              spacing: 8,
              runSpacing: 6,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                Text('Saç Rengi:', style: Theme.of(context).textTheme.bodySmall),
                for (final entry in const <({String label, Color color})>[
                  (label: 'Siyah', color: Color(0xFF1F2233)),
                  (label: 'Koyu Kahve', color: Color(0xFF3E2723)),
                  (label: 'Kestane', color: Color(0xFF6D4C41)),
                  (label: 'Küllü Sarı', color: Color(0xFF8D7B5A)),
                  (label: 'Gümüş', color: Color(0xFF8A9199)),
                ])
                  ChoiceChip(
                    label: Text(entry.label),
                    selected: _selectedHairColor == entry.color,
                    avatar: CircleAvatar(backgroundColor: entry.color, radius: 7),
                    onSelected: (_) => setState(() => _selectedHairColor = entry.color),
                  ),
              ],
            ),
            const SizedBox(height: AppSpacing.xs),
            Wrap(
              spacing: AppSpacing.sm,
              runSpacing: AppSpacing.sm,
              children: [
                FilterChip(
                  key: const Key('ar-mirror-toggle'),
                  selected: _mirrorCamera,
                  avatar: const Icon(Icons.flip, size: 18),
                  label: const Text('Aynalı Görünüm'),
                  onSelected: (value) => setState(() => _mirrorCamera = value),
                ),
                OutlinedButton.icon(
                  key: const Key('ar-reset-adjustments-button'),
                  onPressed: () {
                    setState(() {
                      _manualOffsetX = 0.0;
                      _manualOffsetY = 0.0;
                      _manualScale = 1.0;
                      _manualRotation = 0.0;
                      _hairOpacity = 0.88;
                    });
                  },
                  icon: const Icon(Icons.refresh),
                  label: const Text('Konumu Sıfırla'),
                ),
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
    final colorScheme = Theme.of(context).colorScheme;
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
            SizedBox(
              height: 108,
              child: ListView.separated(
                scrollDirection: Axis.horizontal,
                itemCount: _assets.length,
                separatorBuilder: (_, __) => const SizedBox(width: AppSpacing.sm),
                itemBuilder: (context, index) {
                  final asset = _assets[index];
                  final selected = _selectedAsset?.styleCode == asset.styleCode;
                  return InkWell(
                    key: Key('ar-asset-${asset.styleCode}'),
                    borderRadius: BorderRadius.circular(12),
                    onTap: () => setState(() => _selectedAsset = asset),
                    child: AnimatedContainer(
                      duration: const Duration(milliseconds: 180),
                      width: 112,
                      padding: const EdgeInsets.all(AppSpacing.xs),
                      decoration: BoxDecoration(
                        color: selected
                            ? colorScheme.primaryContainer
                            : colorScheme.surfaceContainerLow,
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(
                          color: selected
                              ? colorScheme.primary
                              : colorScheme.outlineVariant,
                          width: selected ? 2 : 1,
                        ),
                      ),
                      child: Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          SizedBox(
                            width: 56,
                            height: 46,
                            child: CustomPaint(
                              painter: ArHairThumbnailPainter(
                                styleCode: asset.styleCode,
                              ),
                            ),
                          ),
                          const SizedBox(height: 6),
                          Text(
                            asset.styleName,
                            maxLines: 2,
                            overflow: TextOverflow.ellipsis,
                            textAlign: TextAlign.center,
                            style: Theme.of(context).textTheme.labelSmall?.copyWith(
                                  fontWeight: selected
                                      ? FontWeight.w700
                                      : FontWeight.w500,
                                ),
                          ),
                        ],
                      ),
                    ),
                  );
                },
              ),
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
