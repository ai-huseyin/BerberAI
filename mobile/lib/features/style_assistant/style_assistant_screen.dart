import 'dart:typed_data';

import 'package:barber_platform_mobile/core/media/photo_picker.dart';
import 'package:barber_platform_mobile/core/permissions/permission_handler.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:barber_platform_mobile/core/widgets/async_state_view.dart';
import 'package:barber_platform_mobile/features/ar_try_on/ar_hair_painter.dart';
import 'package:barber_platform_mobile/features/style_assistant/on_device_style_analyzer.dart';
import 'package:barber_platform_mobile/features/style_assistant/style_assistant_models.dart';
import 'package:barber_platform_mobile/features/style_assistant/style_assistant_repository.dart';
import 'package:flutter/material.dart';

class StyleAssistantScreen extends StatefulWidget {
  const StyleAssistantScreen({
    super.key,
    required this.repository,
    required this.onTransferToBooking,
    this.onOpenArTryOn,
    this.permissionGateway,
    this.cameraSampler = const DefaultOnDeviceCameraSampler(),
    this.analyzer = const OnDeviceStyleAnalyzer(),
  });

  final StyleAssistantRepository repository;
  final ValueChanged<HairModelBookingDraft> onTransferToBooking;
  final ValueChanged<String>? onOpenArTryOn;
  final PermissionGateway? permissionGateway;
  final OnDeviceCameraSampler cameraSampler;
  final OnDeviceStyleAnalyzer analyzer;

  @override
  State<StyleAssistantScreen> createState() => _StyleAssistantScreenState();
}

class _StyleAssistantScreenState extends State<StyleAssistantScreen> {
  AsyncViewState _viewState = AsyncViewState.loading;
  List<HairStyleModel> _catalogue = const [];
  StylePrivacyNotice _privacyNotice = StylePrivacyNotice.defaultNotice;
  List<StyleRecommendation> _recommendations = const [];

  bool _useCameraMode = false;
  bool _consentAccepted = false;
  bool _cameraDenied = false;
  bool _analyzing = false;
  OnDeviceAnalysisResult? _analysisResult;
  Uint8List? _selectedPhotoBytes;
  late final PhotoPickerGateway _photoPicker = createPlatformPhotoPicker();

  FaceShape _selectedFaceShape = FaceShape.oval;
  HairTexture _selectedHairTexture = HairTexture.wavy;
  HairLength? _selectedLength;
  MaintenanceLevel? _selectedMaintenance;

  String? _feedbackMessage;

  @override
  void initState() {
    super.initState();
    _loadInitial();
  }

  Future<void> _loadInitial() async {
    setState(() => _viewState = AsyncViewState.loading);
    final bundle = await widget.repository.loadCatalogue();
    if (!mounted) return;
    setState(() {
      _catalogue = bundle.items;
      _privacyNotice = bundle.privacyNotice;
      _recommendations = widget.analyzer.recommendLocally(
        catalogue: _catalogue,
        faceShape: _selectedFaceShape,
        hairTexture: _selectedHairTexture,
        preferredLength: _selectedLength,
        maintenanceLevel: _selectedMaintenance,
      );
      _viewState =
          _catalogue.isEmpty ? AsyncViewState.empty : AsyncViewState.ready;
    });
  }

  void _recomputeManualRecommendations() {
    setState(() {
      _recommendations = widget.analyzer.recommendLocally(
        catalogue: _catalogue,
        faceShape: _selectedFaceShape,
        hairTexture: _selectedHairTexture,
        preferredLength: _selectedLength,
        maintenanceLevel: _selectedMaintenance,
      );
    });
  }

  Future<void> _acceptConsentAndAnalyze() async {
    setState(() {
      _consentAccepted = true;
      _cameraDenied = false;
      _analyzing = true;
    });

    final gateway =
        widget.permissionGateway ?? DialogPermissionGateway(context: context);
    final outcome = await gateway.request(PermissionType.camera);
    if (!mounted) return;

    if (outcome != PermissionOutcome.granted) {
      setState(() {
        _cameraDenied = true;
        _analyzing = false;
      });
      return;
    }

    final result = await widget.analyzer.analyzeWithConsent(
      explicitConsentAccepted: _consentAccepted,
      cameraPermission: outcome,
      sampler: widget.cameraSampler,
    );
    if (!mounted) return;

    setState(() {
      _analysisResult = result;
      _selectedFaceShape = result.detectedFaceShape;
      _selectedHairTexture = result.detectedHairTexture;
      _recommendations = widget.analyzer.recommendLocally(
        catalogue: _catalogue,
        faceShape: result.detectedFaceShape,
        hairTexture: result.detectedHairTexture,
        preferredLength: _selectedLength,
        maintenanceLevel: _selectedMaintenance,
      );
      _analyzing = false;
    });
  }

  Future<void> _pickAndAnalyzePhoto({required bool fromCamera}) async {
    final picked = await _photoPicker.pickImage(fromCamera: fromCamera);
    if (picked == null || !mounted) return;
    final result = widget.analyzer.analyzePhotoBytes(picked.bytes);
    setState(() {
      _selectedPhotoBytes = picked.bytes;
      _analysisResult = result;
      _selectedFaceShape = result.detectedFaceShape;
      _selectedHairTexture = result.detectedHairTexture;
      _recommendations = widget.analyzer.recommendLocally(
        catalogue: _catalogue,
        faceShape: result.detectedFaceShape,
        hairTexture: result.detectedHairTexture,
        preferredLength: _selectedLength,
        maintenanceLevel: _selectedMaintenance,
      );
    });
  }

  Future<void> _sendFeedback({
    required String styleCode,
    required bool helpful,
  }) async {
    await widget.repository.submitFeedback(
      styleCode: styleCode,
      inputMode: _analysisResult != null
          ? StyleInputMode.onDevice
          : StyleInputMode.manual,
      helpful: helpful,
      issueCategory: helpful
          ? FeedbackIssueCategory.none
          : FeedbackIssueCategory.notMyStyle,
      hairTexture: _selectedHairTexture,
      lightingCondition: _analysisResult?.lightingCondition,
      onDeviceLatencyMs: _analysisResult?.latencyMs,
    );
    if (!mounted) return;
    setState(() {
      _feedbackMessage = helpful
          ? 'Geri bildiriminiz kaydedildi. Teşekkürler!'
          : 'Geri bildiriminiz kaydedildi; manuel filtrelerle diğer modelleri inceleyebilirsiniz.';
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Akıllı Stil Asistanı')),
      body: AsyncStateView(
        state: _viewState,
        onRetry: _loadInitial,
        child: ListView(
          padding: const EdgeInsets.all(AppSpacing.md),
          children: [
            Card(
              key: const Key('style-disclaimer-card'),
              child: Padding(
                padding: const EdgeInsets.all(AppSpacing.md),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        const Icon(Icons.privacy_tip_outlined),
                        const SizedBox(width: AppSpacing.sm),
                        Expanded(
                          child: Text(
                            'Gizlilik Öncelikli Stil Önerisi',
                            style: Theme.of(context).textTheme.titleMedium,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: AppSpacing.xs),
                    Text(_privacyNotice.disclaimer),
                    const SizedBox(height: AppSpacing.xs),
                    Text(
                      'Fotoğraf sunucuya yüklenmez ve kalıcı saklanmaz • Yüz tanıma yapılmaz',
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: AppSpacing.md),
            Card(
              key: const Key('style-photo-analysis-card'),
              child: Padding(
                padding: const EdgeInsets.all(AppSpacing.md),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Fotoğraf ile Yüz Şekli Analizi',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    const SizedBox(height: AppSpacing.xs),
                    Text(
                      'Fotoğrafınızı yükleyin veya kameradan çekin; yüz şekliniz cihaz içinde analiz edilip size en uygun modeller önerilsin.',
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                    const SizedBox(height: AppSpacing.sm),
                    Wrap(
                      spacing: AppSpacing.sm,
                      runSpacing: AppSpacing.sm,
                      children: [
                        FilledButton.icon(
                          key: const Key('style-upload-photo-button'),
                          onPressed: () => _pickAndAnalyzePhoto(fromCamera: false),
                          icon: const Icon(Icons.photo_library_outlined),
                          label: const Text('Fotoğraf Yükle'),
                        ),
                        OutlinedButton.icon(
                          key: const Key('style-capture-photo-button'),
                          onPressed: () => _pickAndAnalyzePhoto(fromCamera: true),
                          icon: const Icon(Icons.add_a_photo_outlined),
                          label: const Text('Kameradan Çek'),
                        ),
                      ],
                    ),
                    if (_selectedPhotoBytes != null && _analysisResult != null) ...[
                      const SizedBox(height: AppSpacing.md),
                      Row(
                        children: [
                          ClipRRect(
                            borderRadius: BorderRadius.circular(12),
                            child: Image.memory(
                              _selectedPhotoBytes!,
                              width: 72,
                              height: 72,
                              fit: BoxFit.cover,
                            ),
                          ),
                          const SizedBox(width: AppSpacing.md),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  'Yüz Şekli: ${_analysisResult!.detectedFaceShape.label}',
                                  style: Theme.of(context).textTheme.titleSmall,
                                ),
                                Text(
                                  'Saç Dokusu: ${_analysisResult!.detectedHairTexture.label} • Işık: ${_analysisResult!.lightingCondition.label}',
                                  style: Theme.of(context).textTheme.bodySmall,
                                ),
                              ],
                            ),
                          ),
                        ],
                      ),
                    ],
                  ],
                ),
              ),
            ),
            const SizedBox(height: AppSpacing.md),
            SegmentedButton<bool>(
              key: const Key('style-mode-selector'),
              segments: const [
                ButtonSegment<bool>(
                  value: false,
                  icon: Icon(Icons.tune),
                  label: Text('Manuel Seçim & Galeri'),
                ),
                ButtonSegment<bool>(
                  value: true,
                  icon: Icon(Icons.camera_alt_outlined),
                  label: Text('Kamera (İsteğe Bağlı)'),
                ),
              ],
              selected: <bool>{_useCameraMode},
              onSelectionChanged: (selection) {
                setState(() => _useCameraMode = selection.first);
              },
            ),
            const SizedBox(height: AppSpacing.md),
            if (_useCameraMode) _buildCameraConsentSection(context),
            if (!_useCameraMode) _buildManualPreferencesSection(context),
            const SizedBox(height: AppSpacing.md),
            Text(
              'Önerilen Modeller',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const SizedBox(height: AppSpacing.sm),
            for (final rec in _recommendations)
              _buildRecommendationCard(context, rec),
            if (_feedbackMessage != null) ...[
              const SizedBox(height: AppSpacing.sm),
              Card(
                key: const Key('style-feedback-confirmation'),
                child: Padding(
                  padding: const EdgeInsets.all(AppSpacing.sm + 4),
                  child: Text(_feedbackMessage!),
                ),
              ),
            ],
            const SizedBox(height: AppSpacing.md),
            Text(
              'Tüm Model Galerisi (${_catalogue.length})',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const SizedBox(height: AppSpacing.sm),
            for (final item in _catalogue) _buildCatalogueTile(context, item),
          ],
        ),
      ),
    );
  }

  Widget _buildCameraConsentSection(BuildContext context) {
    return Card(
      key: const Key('style-consent-card'),
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.md),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Kamera İzni Öncesi Aydınlatma',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const SizedBox(height: AppSpacing.xs),
            Text('Amaç: ${_privacyNotice.purpose}'),
            const SizedBox(height: AppSpacing.xs),
            Text('İşlenen Veri: ${_privacyNotice.dataProcessed}'),
            const SizedBox(height: AppSpacing.xs),
            const Text(
              'Saklama Süresi: 0 saniye (fotoğraf varsayılan olarak cihazda analiz edilir, sunucuya yüklenmez ve kalıcı saklanmaz).',
            ),
            const SizedBox(height: AppSpacing.xs),
            const Text(
              'Seçime Bağlılık: Kamera izni zorunlu değildir; istemezseniz Manuel Seçim & Galeri sekmesini kullanabilirsiniz.',
            ),
            const SizedBox(height: AppSpacing.md),
            Row(
              children: [
                Expanded(
                  child: ElevatedButton.icon(
                    key: const Key('style-consent-accept-button'),
                    onPressed: _analyzing ? null : _acceptConsentAndAnalyze,
                    icon: const Icon(Icons.camera_alt_outlined),
                    label: Text(
                      _analyzing
                          ? 'Cihazda Analiz Ediliyor...'
                          : 'Onaylıyorum ve Kamerayı Aç',
                    ),
                  ),
                ),
              ],
            ),
            if (_cameraDenied) ...[
              const SizedBox(height: AppSpacing.sm),
              Text(
                'Kamera izni verilmedi. Manuel Seçim & Galeri ile devam edebilirsiniz.',
                key: const Key('style-camera-denied-banner'),
                style: Theme.of(context).textTheme.bodyMedium,
              ),
            ],
            if (_analysisResult != null) ...[
              const SizedBox(height: AppSpacing.sm),
              Container(
                key: const Key('style-on-device-result'),
                padding: const EdgeInsets.all(AppSpacing.sm + 4),
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(AppRadius.sm),
                  color: Theme.of(context).colorScheme.surfaceContainerHighest,
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Cihaz İçi Analiz Özeti (${_analysisResult!.latencyMs} ms)',
                      style: Theme.of(context).textTheme.titleSmall,
                    ),
                    Text(
                      'Yüz Oranı: ${_analysisResult!.detectedFaceShape.label} • Saç Dokusu: ${_analysisResult!.detectedHairTexture.label} • Işık: ${_analysisResult!.lightingCondition.label}',
                    ),
                    if (_analysisResult!.qualityWarning != null)
                      Text(
                        _analysisResult!.qualityWarning!,
                        style: TextStyle(
                          color: Theme.of(context).colorScheme.error,
                        ),
                      ),
                  ],
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildManualPreferencesSection(BuildContext context) {
    return Card(
      key: const Key('style-manual-preferences-card'),
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.md),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Manuel Yüz ve Saç Tercihi',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const SizedBox(height: AppSpacing.sm),
            DropdownButtonFormField<FaceShape>(
              key: const Key('manual-face-shape-dropdown'),
              value: _selectedFaceShape,
              decoration: const InputDecoration(labelText: 'Yüz Şekli'),
              items: [
                for (final shape in FaceShape.values)
                  DropdownMenuItem(value: shape, child: Text(shape.label)),
              ],
              onChanged: (value) {
                if (value == null) return;
                _selectedFaceShape = value;
                _recomputeManualRecommendations();
              },
            ),
            const SizedBox(height: AppSpacing.sm),
            DropdownButtonFormField<HairTexture>(
              key: const Key('manual-hair-texture-dropdown'),
              value: _selectedHairTexture,
              decoration: const InputDecoration(labelText: 'Saç Dokusu'),
              items: [
                for (final texture in HairTexture.values)
                  DropdownMenuItem(value: texture, child: Text(texture.label)),
              ],
              onChanged: (value) {
                if (value == null) return;
                _selectedHairTexture = value;
                _recomputeManualRecommendations();
              },
            ),
            const SizedBox(height: AppSpacing.sm),
            Row(
              children: [
                Expanded(
                  child: DropdownButtonFormField<HairLength?>(
                    key: const Key('manual-length-dropdown'),
                    value: _selectedLength,
                    decoration: const InputDecoration(labelText: 'Uzunluk'),
                    items: [
                      const DropdownMenuItem<HairLength?>(
                        value: null,
                        child: Text('Fark Etmez'),
                      ),
                      for (final len in HairLength.values)
                        DropdownMenuItem(value: len, child: Text(len.label)),
                    ],
                    onChanged: (value) {
                      _selectedLength = value;
                      _recomputeManualRecommendations();
                    },
                  ),
                ),
                const SizedBox(width: AppSpacing.sm),
                Expanded(
                  child: DropdownButtonFormField<MaintenanceLevel?>(
                    key: const Key('manual-maintenance-dropdown'),
                    value: _selectedMaintenance,
                    decoration: const InputDecoration(labelText: 'Bakım'),
                    items: [
                      const DropdownMenuItem<MaintenanceLevel?>(
                        value: null,
                        child: Text('Fark Etmez'),
                      ),
                      for (final m in MaintenanceLevel.values)
                        DropdownMenuItem(value: m, child: Text(m.label)),
                    ],
                    onChanged: (value) {
                      _selectedMaintenance = value;
                      _recomputeManualRecommendations();
                    },
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildRecommendationCard(
    BuildContext context,
    StyleRecommendation rec,
  ) {
    final style = rec.style;
    final pct = (rec.matchScore * 100).round();
    return Card(
      key: Key('recommendation-card-${style.styleCode}'),
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.md),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                SizedBox(
                  width: 56,
                  height: 56,
                  child: CustomPaint(
                    painter: ArHairThumbnailPainter(
                      styleCode: style.styleCode,
                    ),
                  ),
                ),
                const SizedBox(width: AppSpacing.sm),
                Expanded(
                  child: Text(
                    style.name,
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                ),
                Chip(label: Text('%$pct Uyum')),
              ],
            ),
            const SizedBox(height: AppSpacing.xs),
            Text(style.shortDescription),
            const SizedBox(height: AppSpacing.xs),
            Text(
              'Neden: ${rec.matchReasons.join(' • ')}',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: AppSpacing.xs),
            Text(
              rec.advisoryNote,
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: AppSpacing.sm),
            Row(
              children: [
                Expanded(
                  child: ElevatedButton.icon(
                    key: Key('transfer-style-${style.styleCode}'),
                    onPressed: () {
                      widget.onTransferToBooking(
                        HairModelBookingDraft(
                          styleName: style.name,
                          referenceCode: style.styleCode,
                          notes: style.barberNotesTemplate,
                        ),
                      );
                    },
                    icon: const Icon(Icons.event_available),
                    label: const Text('Randevuya Aktar'),
                  ),
                ),
                const SizedBox(width: AppSpacing.xs),
                if (widget.onOpenArTryOn != null)
                  OutlinedButton.icon(
                    key: Key('ar-try-on-${style.styleCode}'),
                    onPressed: () => widget.onOpenArTryOn!(style.styleCode),
                    icon: const Icon(Icons.view_in_ar_outlined),
                    label: const Text('AR Dene'),
                  ),
                IconButton(
                  key: Key('feedback-helpful-${style.styleCode}'),
                  tooltip: 'Öneri faydalı',
                  onPressed: () =>
                      _sendFeedback(styleCode: style.styleCode, helpful: true),
                  icon: const Icon(Icons.thumb_up_outlined),
                ),
                IconButton(
                  key: Key('feedback-unhelpful-${style.styleCode}'),
                  tooltip: 'Öneri uygun değil',
                  onPressed: () =>
                      _sendFeedback(styleCode: style.styleCode, helpful: false),
                  icon: const Icon(Icons.thumb_down_outlined),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildCatalogueTile(BuildContext context, HairStyleModel item) {
    return Card(
      child: ListTile(
        key: Key('gallery-item-${item.styleCode}'),
        leading: SizedBox(
          width: 48,
          height: 48,
          child: CustomPaint(
            painter: ArHairThumbnailPainter(styleCode: item.styleCode),
          ),
        ),
        title: Text(item.name),
        subtitle: Text(
          '${item.shortDescription}\n~${item.estimatedDurationMinutes} dk • ${item.maintenanceLevel.label}',
        ),
        isThreeLine: true,
        trailing: TextButton(
          key: Key('gallery-transfer-${item.styleCode}'),
          onPressed: () {
            widget.onTransferToBooking(
              HairModelBookingDraft(
                styleName: item.name,
                referenceCode: item.styleCode,
                notes: item.barberNotesTemplate,
              ),
            );
          },
          child: const Text('Seç'),
        ),
      ),
    );
  }
}
