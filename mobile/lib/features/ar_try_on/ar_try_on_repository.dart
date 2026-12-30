import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/features/ar_try_on/ar_try_on_models.dart';

class ArAssetsBundle {
  const ArAssetsBundle({
    required this.assets,
    required this.allLicensesVerified,
    required this.privacyNotice,
  });

  final List<ArHairAsset> assets;
  final bool allLicensesVerified;
  final ArPrivacyNotice privacyNotice;
}

class ArTryOnRepository {
  ArTryOnRepository({ApiClient? apiClient}) : _apiClient = apiClient;

  final ApiClient? _apiClient;

  static const List<ArHairAsset> defaultAssets = [
    ArHairAsset(
      assetId: 'ar_taper_fade_textured_v1',
      styleCode: 'taper_fade_textured',
      styleName: 'Textured Taper Fade',
      assetFormat: 'svg_2d_overlay',
      licenseType: 'First-Party-Vector-2D (Commercial Verified)',
      commercialUseAllowed: true,
      licenseVerified: true,
      estimatedDurationMinutes: 40,
      suggestedServiceCategory: 'Saç Kesimi',
      barberNotesTemplate:
          'Yanlar low-mid taper fade, üst kısım makasla dokulu bırakılsın.',
    ),
    ArHairAsset(
      assetId: 'ar_pompadour_v1',
      styleCode: 'pompadour',
      styleName: 'Classic Pompadour',
      assetFormat: 'svg_2d_overlay',
      licenseType: 'First-Party-Vector-2D (Commercial Verified)',
      commercialUseAllowed: true,
      licenseVerified: true,
      estimatedDurationMinutes: 45,
      suggestedServiceCategory: 'Saç Kesimi',
      barberNotesTemplate:
          'Üst kısım hacimli geriye taranacak uzunlukta, yanlar temiz taper fade.',
    ),
    ArHairAsset(
      assetId: 'ar_french_crop_v1',
      styleCode: 'french_crop',
      styleName: 'Textured French Crop',
      assetFormat: 'svg_2d_overlay',
      licenseType: 'First-Party-Vector-2D (Commercial Verified)',
      commercialUseAllowed: true,
      licenseVerified: true,
      estimatedDurationMinutes: 35,
      suggestedServiceCategory: 'Saç Kesimi',
      barberNotesTemplate:
          'Üstte kısa doku, önde doğal kâkül hattı, yanlarda mid fade.',
    ),
    ArHairAsset(
      assetId: 'ar_classic_side_part_v1',
      styleCode: 'classic_side_part',
      styleName: 'Classic Side Part',
      assetFormat: 'svg_2d_overlay',
      licenseType: 'First-Party-Vector-2D (Commercial Verified)',
      commercialUseAllowed: true,
      licenseVerified: true,
      estimatedDurationMinutes: 45,
      suggestedServiceCategory: 'Saç Kesimi',
      barberNotesTemplate:
          'Doğal ayrım çizgisi korunarak makas kesimi, yanlar klasik inceltme.',
    ),
    ArHairAsset(
      assetId: 'ar_buzz_cut_lineup_v1',
      styleCode: 'buzz_cut_lineup',
      styleName: 'Buzz Cut & Line-Up',
      assetFormat: 'svg_2d_overlay',
      licenseType: 'First-Party-Vector-2D (Commercial Verified)',
      commercialUseAllowed: true,
      licenseVerified: true,
      estimatedDurationMinutes: 25,
      suggestedServiceCategory: 'Saç Kesimi',
      barberNotesTemplate:
          'Makine ile eşit kısa kesim, ense ve şakak çizgileri doğal temizlensin.',
    ),
  ];

  Future<ArAssetsBundle> loadAssets() async {
    if (_apiClient == null) {
      return const ArAssetsBundle(
        assets: defaultAssets,
        allLicensesVerified: true,
        privacyNotice: ArPrivacyNotice.defaultNotice,
      );
    }

    try {
      final res = await _apiClient.getJson('/api/v1/ar-try-on/assets');
      final rawAssets = (res['assets'] as List<dynamic>? ?? const [])
          .whereType<Map<String, dynamic>>()
          .map(ArHairAsset.fromJson)
          .toList();
      final noticeJson = res['privacy_notice'] as Map<String, dynamic>?;
      return ArAssetsBundle(
        assets: rawAssets.isEmpty ? defaultAssets : rawAssets,
        allLicensesVerified: res['all_licenses_verified'] as bool? ?? true,
        privacyNotice: noticeJson != null
            ? ArPrivacyNotice.fromJson(noticeJson)
            : ArPrivacyNotice.defaultNotice,
      );
    } on ApiException {
      return const ArAssetsBundle(
        assets: defaultAssets,
        allLicensesVerified: true,
        privacyNotice: ArPrivacyNotice.defaultNotice,
      );
    }
  }

  Future<void> recordTelemetry({
    required String styleCode,
    required bool liveArActive,
    required ArFallbackReason fallbackReason,
    required double fps,
    required int cameraLatencyMs,
    String lightingCondition = 'normal',
    bool hadGlasses = false,
    bool hadHeadwear = false,
  }) async {
    if (_apiClient == null) return;
    try {
      await _apiClient.postJson(
        '/api/v1/ar-try-on/telemetry',
        body: {
          'style_code': styleCode,
          'mode': liveArActive ? 'live_ar' : 'static_2d',
          'fallback_reason': _fallbackReasonWire(fallbackReason),
          'fps': fps,
          'camera_latency_ms': cameraLatencyMs,
          'lighting_condition': lightingCondition,
          'had_glasses': hadGlasses,
          'had_headwear': hadHeadwear,
        },
      );
    } on ApiException {
      // Telemetry is best-effort and never blocks the AR preview flow.
    }
  }

  String _fallbackReasonWire(ArFallbackReason reason) {
    switch (reason) {
      case ArFallbackReason.none:
        return 'none';
      case ArFallbackReason.permissionDenied:
        return 'permission_denied';
      case ArFallbackReason.unsupportedDevice:
        return 'unsupported_device';
      case ArFallbackReason.thermalThrottling:
        return 'thermal_throttling';
      case ArFallbackReason.lowBattery:
        return 'low_battery';
      case ArFallbackReason.lowFps:
        return 'low_fps';
      case ArFallbackReason.highCameraLatency:
        return 'high_camera_latency';
      case ArFallbackReason.poorLighting:
        return 'poor_lighting';
      case ArFallbackReason.headwearDetected:
        return 'headwear_detected';
    }
  }
}
