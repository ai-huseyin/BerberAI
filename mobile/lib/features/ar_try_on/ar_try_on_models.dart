enum ArPlatform { ios, android }

enum ArThermalState { nominal, fair, serious, critical }

enum ArFallbackReason {
  none,
  permissionDenied,
  unsupportedDevice,
  thermalThrottling,
  lowBattery,
  lowFps,
  highCameraLatency,
  poorLighting,
  headwearDetected,
}

class ArHairAsset {
  const ArHairAsset({
    required this.assetId,
    required this.styleCode,
    required this.styleName,
    required this.assetFormat,
    required this.licenseType,
    required this.commercialUseAllowed,
    required this.licenseVerified,
    required this.estimatedDurationMinutes,
    required this.suggestedServiceCategory,
    required this.barberNotesTemplate,
  });

  final String assetId;
  final String styleCode;
  final String styleName;
  final String assetFormat;
  final String licenseType;
  final bool commercialUseAllowed;
  final bool licenseVerified;
  final int estimatedDurationMinutes;
  final String suggestedServiceCategory;
  final String barberNotesTemplate;

  factory ArHairAsset.fromJson(Map<String, dynamic> json) {
    return ArHairAsset(
      assetId: json['asset_id'] as String? ?? '',
      styleCode: json['style_code'] as String? ?? '',
      styleName: json['style_name'] as String? ?? '',
      assetFormat: json['asset_format'] as String? ?? 'svg_2d_overlay',
      licenseType: json['license_type'] as String? ?? 'First-Party-Vector-2D',
      commercialUseAllowed: json['commercial_use_allowed'] as bool? ?? true,
      licenseVerified: json['license_verified'] as bool? ?? true,
      estimatedDurationMinutes:
          json['estimated_duration_minutes'] as int? ?? 40,
      suggestedServiceCategory:
          json['suggested_service_category'] as String? ?? 'Saç Kesimi',
      barberNotesTemplate: json['barber_notes_template'] as String? ?? '',
    );
  }
}

class ArPrivacyNotice {
  const ArPrivacyNotice({
    required this.purpose,
    required this.defaultCameraStorageEnabled,
    required this.serverUploadEnabled,
    required this.explicitSaveConfirmationRequired,
    required this.faceRecognitionEnabled,
    required this.identityExtractionEnabled,
    required this.biometricRetentionSeconds,
    required this.disclaimer,
  });

  final String purpose;
  final bool defaultCameraStorageEnabled;
  final bool serverUploadEnabled;
  final bool explicitSaveConfirmationRequired;
  final bool faceRecognitionEnabled;
  final bool identityExtractionEnabled;
  final int biometricRetentionSeconds;
  final String disclaimer;

  static const ArPrivacyNotice defaultNotice = ArPrivacyNotice(
    purpose:
        'Yalnızca uyumlu cihazlarda gerçek zamanlı saç modeli önizlemesi sunmak.',
    defaultCameraStorageEnabled: false,
    serverUploadEnabled: false,
    explicitSaveConfirmationRequired: true,
    faceRecognitionEnabled: false,
    identityExtractionEnabled: false,
    biometricRetentionSeconds: 0,
    disclaimer:
        'AR önizleme yalnızca görsel fikir verir; yüz tanıma veya kimlik çıkarımı '
        'yapmaz. Kamera görüntüsü varsayılan olarak kaydedilmez ve sunucuya yüklenmez.',
  );

  factory ArPrivacyNotice.fromJson(Map<String, dynamic> json) {
    return ArPrivacyNotice(
      purpose: json['purpose'] as String? ?? defaultNotice.purpose,
      defaultCameraStorageEnabled:
          json['default_camera_storage_enabled'] as bool? ?? false,
      serverUploadEnabled: json['server_upload_enabled'] as bool? ?? false,
      explicitSaveConfirmationRequired:
          json['explicit_save_confirmation_required'] as bool? ?? true,
      faceRecognitionEnabled:
          json['face_recognition_enabled'] as bool? ?? false,
      identityExtractionEnabled:
          json['identity_extraction_enabled'] as bool? ?? false,
      biometricRetentionSeconds:
          json['biometric_retention_seconds'] as int? ?? 0,
      disclaimer: json['disclaimer'] as String? ?? defaultNotice.disclaimer,
    );
  }
}

class ArDeviceCapabilities {
  const ArDeviceCapabilities({
    required this.platform,
    required this.osMajorVersion,
    required this.ramGb,
    this.thermalState = ArThermalState.nominal,
    this.batteryPercent = 85,
    this.isCharging = false,
    this.measuredFps = 30.0,
    this.cameraLatencyMs = 28,
  });

  final ArPlatform platform;
  final int osMajorVersion;
  final double ramGb;
  final ArThermalState thermalState;
  final int batteryPercent;
  final bool isCharging;
  final double measuredFps;
  final int cameraLatencyMs;

  static const ArDeviceCapabilities defaultSupported = ArDeviceCapabilities(
    platform: ArPlatform.android,
    osMajorVersion: 13,
    ramGb: 6.0,
    thermalState: ArThermalState.nominal,
    batteryPercent: 85,
    isCharging: false,
    measuredFps: 30.0,
    cameraLatencyMs: 28,
  );

  bool get isHardwareTierSupported {
    if (platform == ArPlatform.ios) {
      return osMajorVersion >= 15 && ramGb >= 4.0;
    }
    return osMajorVersion >= 10 && ramGb >= 4.0;
  }
}

/// Ephemeral synthetic/in-memory head-pose & hair-segmentation sample.
/// Contains no raw face image, photo, or biometric identity vector.
class SyntheticArFrame {
  SyntheticArFrame({
    required this.yawDegrees,
    required this.pitchDegrees,
    required this.rollDegrees,
    required this.lightingScore,
    this.hasGlasses = false,
    this.hasHeadwear = false,
    this.hairSegmentationConfidence = 0.92,
  });

  final double yawDegrees;
  final double pitchDegrees;
  final double rollDegrees;
  final double lightingScore;
  final bool hasGlasses;
  final bool hasHeadwear;
  final double hairSegmentationConfidence;

  bool _disposed = false;
  bool get isDisposed => _disposed;

  void dispose() {
    _disposed = true;
  }
}

class ArPreviewTransform {
  const ArPreviewTransform({
    required this.liveArActive,
    required this.fallbackReason,
    required this.offsetX,
    required this.offsetY,
    required this.scale,
    required this.rotationRadians,
    required this.warnings,
    this.glassesPreserved = true,
  });

  final bool liveArActive;
  final ArFallbackReason fallbackReason;
  final double offsetX;
  final double offsetY;
  final double scale;
  final double rotationRadians;
  final List<String> warnings;
  final bool glassesPreserved;
}
