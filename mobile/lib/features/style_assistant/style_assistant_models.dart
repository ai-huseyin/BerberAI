enum FaceShape {
  oval('oval', 'Oval'),
  round('round', 'Yuvarlak'),
  square('square', 'Kare'),
  heart('heart', 'Kalp'),
  diamond('diamond', 'Elmas'),
  oblong('oblong', 'Uzun');

  const FaceShape(this.apiValue, this.label);
  final String apiValue;
  final String label;

  static FaceShape fromApi(String value) {
    return FaceShape.values.firstWhere(
      (e) => e.apiValue == value,
      orElse: () => FaceShape.oval,
    );
  }
}

enum HairTexture {
  straight('straight', 'Düz'),
  wavy('wavy', 'Dalgalı'),
  curly('curly', 'Kıvırcık'),
  coily('coily', 'Sıkı Kıvırcık / Afro');

  const HairTexture(this.apiValue, this.label);
  final String apiValue;
  final String label;

  static HairTexture fromApi(String value) {
    return HairTexture.values.firstWhere(
      (e) => e.apiValue == value,
      orElse: () => HairTexture.wavy,
    );
  }
}

enum HairLength {
  short('short', 'Kısa'),
  medium('medium', 'Orta'),
  long('long', 'Uzun');

  const HairLength(this.apiValue, this.label);
  final String apiValue;
  final String label;

  static HairLength fromApi(String value) {
    return HairLength.values.firstWhere(
      (e) => e.apiValue == value,
      orElse: () => HairLength.short,
    );
  }
}

enum MaintenanceLevel {
  low('low', 'Düşük Bakım'),
  medium('medium', 'Orta Bakım'),
  high('high', 'Yüksek Bakım');

  const MaintenanceLevel(this.apiValue, this.label);
  final String apiValue;
  final String label;

  static MaintenanceLevel fromApi(String value) {
    return MaintenanceLevel.values.firstWhere(
      (e) => e.apiValue == value,
      orElse: () => MaintenanceLevel.low,
    );
  }
}

enum LightingCondition {
  low('low', 'Düşük Işık'),
  normal('normal', 'Normal Işık'),
  bright('bright', 'Parlak Işık');

  const LightingCondition(this.apiValue, this.label);
  final String apiValue;
  final String label;
}

enum DeviceCameraTier {
  budget('budget', 'Giriş Seviye Kamera'),
  standard('standard', 'Standart Kamera'),
  flagship('flagship', 'Yüksek Çözünürlüklü Kamera');

  const DeviceCameraTier(this.apiValue, this.label);
  final String apiValue;
  final String label;
}

enum StyleInputMode {
  manual('manual'),
  onDevice('on_device');

  const StyleInputMode(this.apiValue);
  final String apiValue;
}

enum FeedbackIssueCategory {
  none('none', 'Sorun Yok'),
  lightingIssue('lighting_issue', 'Işık Koşulu'),
  textureMismatch('texture_mismatch', 'Saç Dokusu Uyumu'),
  faceShapeMismatch('face_shape_mismatch', 'Yüz Oranı Uyumu'),
  cameraQuality('camera_quality', 'Kamera Kalitesi'),
  notMyStyle('not_my_style', 'Tarzıma Uygun Değil'),
  other('other', 'Diğer');

  const FeedbackIssueCategory(this.apiValue, this.label);
  final String apiValue;
  final String label;
}

class StylePrivacyNotice {
  const StylePrivacyNotice({
    required this.purpose,
    required this.dataProcessed,
    required this.serverPhotoRetentionSeconds,
    required this.faceRecognitionEnabled,
    required this.sensitiveAttributeInferenceEnabled,
    required this.disclaimer,
  });

  factory StylePrivacyNotice.fromJson(Map<String, dynamic> json) {
    return StylePrivacyNotice(
      purpose: json['purpose'] as String,
      dataProcessed: json['data_processed'] as String,
      serverPhotoRetentionSeconds:
          json['server_photo_retention_seconds'] as int? ?? 0,
      faceRecognitionEnabled: json['face_recognition_enabled'] as bool? ?? false,
      sensitiveAttributeInferenceEnabled:
          json['sensitive_attribute_inference_enabled'] as bool? ?? false,
      disclaimer: json['disclaimer'] as String,
    );
  }

  static const StylePrivacyNotice defaultNotice = StylePrivacyNotice(
    purpose: 'Yalnızca saç modeli önerisi ve randevu notu önizlemesi sunmak.',
    dataProcessed:
        'Cihaz içi analiz seçilirse yalnızca geçici yüz oranı ve ışık/doku kalitesi hesaplanır; manuel seçimde yalnızca kullanıcı tercihleri kullanılır.',
    serverPhotoRetentionSeconds: 0,
    faceRecognitionEnabled: false,
    sensitiveAttributeInferenceEnabled: false,
    disclaimer:
        'Bu öneriler yalnızca ilham amaçlı yardımcı araçtır; kesin uygunluk veya profesyonel sonuç garantisi vermez. Son kararı berberinizle birlikte siz verirsiniz.',
  );

  final String purpose;
  final String dataProcessed;
  final int serverPhotoRetentionSeconds;
  final bool faceRecognitionEnabled;
  final bool sensitiveAttributeInferenceEnabled;
  final String disclaimer;
}

class HairStyleModel {
  const HairStyleModel({
    required this.styleCode,
    required this.name,
    required this.shortDescription,
    required this.suitableFaceShapes,
    required this.suitableHairTextures,
    required this.hairLength,
    required this.maintenanceLevel,
    required this.estimatedDurationMinutes,
    required this.suggestedServiceCategory,
    required this.barberNotesTemplate,
    this.tags = const [],
  });

  factory HairStyleModel.fromJson(Map<String, dynamic> json) {
    final faceList = json['suitable_face_shapes'] as List<dynamic>? ?? const [];
    final textureList =
        json['suitable_hair_textures'] as List<dynamic>? ?? const [];
    final tagList = json['tags'] as List<dynamic>? ?? const [];
    return HairStyleModel(
      styleCode: json['style_code'] as String,
      name: json['name'] as String,
      shortDescription: json['short_description'] as String,
      suitableFaceShapes:
          faceList.map((e) => FaceShape.fromApi(e as String)).toList(),
      suitableHairTextures:
          textureList.map((e) => HairTexture.fromApi(e as String)).toList(),
      hairLength: HairLength.fromApi(json['hair_length'] as String),
      maintenanceLevel:
          MaintenanceLevel.fromApi(json['maintenance_level'] as String),
      estimatedDurationMinutes: json['estimated_duration_minutes'] as int,
      suggestedServiceCategory: json['suggested_service_category'] as String,
      barberNotesTemplate: json['barber_notes_template'] as String,
      tags: tagList.map((e) => e.toString()).toList(),
    );
  }

  final String styleCode;
  final String name;
  final String shortDescription;
  final List<FaceShape> suitableFaceShapes;
  final List<HairTexture> suitableHairTextures;
  final HairLength hairLength;
  final MaintenanceLevel maintenanceLevel;
  final int estimatedDurationMinutes;
  final String suggestedServiceCategory;
  final String barberNotesTemplate;
  final List<String> tags;
}

class StyleRecommendation {
  const StyleRecommendation({
    required this.style,
    required this.matchScore,
    required this.matchReasons,
    required this.advisoryNote,
  });

  factory StyleRecommendation.fromJson(Map<String, dynamic> json) {
    final reasons = json['match_reasons'] as List<dynamic>? ?? const [];
    return StyleRecommendation(
      style: HairStyleModel.fromJson(json['style'] as Map<String, dynamic>),
      matchScore: (json['match_score'] as num).toDouble(),
      matchReasons: reasons.map((e) => e.toString()).toList(),
      advisoryNote: json['advisory_note'] as String,
    );
  }

  final HairStyleModel style;
  final double matchScore;
  final List<String> matchReasons;
  final String advisoryNote;
}

/// Ephemeral in-memory camera frame metrics. Never serialized or persisted.
class OnDeviceFrameSample {
  OnDeviceFrameSample({
    required this.faceWidthToHeightRatio,
    required this.jawToForeheadRatio,
    required this.luminanceScore,
    required this.sharpnessScore,
    required this.observedHairTexture,
    this.deviceTier = DeviceCameraTier.standard,
    this.hasFaceOcclusion = false,
  });

  double faceWidthToHeightRatio;
  double jawToForeheadRatio;
  double luminanceScore;
  double sharpnessScore;
  HairTexture observedHairTexture;
  final DeviceCameraTier deviceTier;
  bool hasFaceOcclusion;
  bool _disposed = false;

  bool get isDisposed => _disposed;

  /// Clears ephemeral metrics from memory immediately after analysis.
  void dispose() {
    faceWidthToHeightRatio = 0.0;
    jawToForeheadRatio = 0.0;
    luminanceScore = 0.0;
    sharpnessScore = 0.0;
    hasFaceOcclusion = false;
    _disposed = true;
  }
}

class OnDeviceAnalysisResult {
  const OnDeviceAnalysisResult({
    required this.detectedFaceShape,
    required this.detectedHairTexture,
    required this.lightingCondition,
    required this.deviceTier,
    required this.qualityPassed,
    required this.latencyMs,
    this.qualityWarning,
    this.photoPersisted = false,
    this.serverUploaded = false,
    this.faceRecognitionPerformed = false,
  });

  final FaceShape detectedFaceShape;
  final HairTexture detectedHairTexture;
  final LightingCondition lightingCondition;
  final DeviceCameraTier deviceTier;
  final bool qualityPassed;
  final int latencyMs;
  final String? qualityWarning;
  final bool photoPersisted;
  final bool serverUploaded;
  final bool faceRecognitionPerformed;
}

class HairModelBookingDraft {
  const HairModelBookingDraft({
    required this.styleName,
    this.referenceCode,
    this.notes,
  });

  final String styleName;
  final String? referenceCode;
  final String? notes;

  HairModelBookingDraft copyWith({
    String? styleName,
    String? referenceCode,
    String? notes,
  }) {
    return HairModelBookingDraft(
      styleName: styleName ?? this.styleName,
      referenceCode: referenceCode ?? this.referenceCode,
      notes: notes ?? this.notes,
    );
  }

  Map<String, dynamic> toJson() {
    return <String, dynamic>{
      'style_name': styleName,
      if (referenceCode != null && referenceCode!.trim().isNotEmpty)
        'reference_code': referenceCode!.trim(),
      if (notes != null && notes!.trim().isNotEmpty) 'notes': notes!.trim(),
    };
  }
}
