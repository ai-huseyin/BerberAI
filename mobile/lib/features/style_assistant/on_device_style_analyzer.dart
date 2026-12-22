import 'package:barber_platform_mobile/core/permissions/permission_handler.dart';
import 'package:barber_platform_mobile/features/style_assistant/style_assistant_models.dart';

/// Abstraction for ephemeral on-device camera sampling (no disk write, no upload).
abstract interface class OnDeviceCameraSampler {
  Future<OnDeviceFrameSample> captureEphemeralFrame();
}

/// Default lightweight sampler used when no hardware camera plugin is attached.
class DefaultOnDeviceCameraSampler implements OnDeviceCameraSampler {
  const DefaultOnDeviceCameraSampler();

  @override
  Future<OnDeviceFrameSample> captureEphemeralFrame() async {
    return OnDeviceFrameSample(
      faceWidthToHeightRatio: 0.74,
      jawToForeheadRatio: 0.90,
      luminanceScore: 0.65,
      sharpnessScore: 0.82,
      observedHairTexture: HairTexture.wavy,
      deviceTier: DeviceCameraTier.standard,
    );
  }
}

/// Privacy-preserving on-device analyzer:
/// - Never opens camera without explicit consent AND granted camera permission.
/// - Never stores photos or biometric templates on disk or server.
/// - Never performs face recognition or sensitive attribute inference.
class OnDeviceStyleAnalyzer {
  const OnDeviceStyleAnalyzer();

  Future<OnDeviceAnalysisResult> analyzeWithConsent({
    required bool explicitConsentAccepted,
    required PermissionOutcome cameraPermission,
    required OnDeviceCameraSampler sampler,
  }) async {
    if (!explicitConsentAccepted) {
      throw StateError(
        'Açık rıza verilmeden cihaz içi kamera analizi başlatılamaz.',
      );
    }
    if (cameraPermission != PermissionOutcome.granted) {
      throw StateError(
        'Kamera izni verilmeden kamera açılamaz.',
      );
    }

    final sw = Stopwatch()..start();
    final sample = await sampler.captureEphemeralFrame();

    try {
      final lighting = _classifyLighting(sample.luminanceScore);
      final faceShape = _classifyFaceShape(
        sample.faceWidthToHeightRatio,
        sample.jawToForeheadRatio,
      );

      final warnings = <String>[];
      if (lighting == LightingCondition.low) {
        warnings.add('Ortam ışığı düşük; öneri doğruluğu azalabilir.');
      } else if (lighting == LightingCondition.bright) {
        warnings.add('Aşırı parlak ışık algılandı; gölgeli bir açı deneyebilirsiniz.');
      }
      if (sample.sharpnessScore < 0.45) {
        warnings.add('Görüntü netliği düşük; telefonu sabit tutarak tekrar deneyin.');
      }
      if (sample.hasFaceOcclusion) {
        warnings.add('Yüz çevresi kısmen kapalı görünüyor; manuel seçimle devam edebilirsiniz.');
      }
      if (sample.deviceTier == DeviceCameraTier.budget && sample.sharpnessScore < 0.60) {
        warnings.add('Düşük kamera çözünürlüğü nedeniyle manuel doğrulama önerilir.');
      }

      sw.stop();
      return OnDeviceAnalysisResult(
        detectedFaceShape: faceShape,
        detectedHairTexture: sample.observedHairTexture,
        lightingCondition: lighting,
        deviceTier: sample.deviceTier,
        qualityPassed: warnings.isEmpty,
        latencyMs: sw.elapsedMilliseconds,
        qualityWarning: warnings.isEmpty ? null : warnings.join(' '),
        photoPersisted: false,
        serverUploaded: false,
        faceRecognitionPerformed: false,
      );
    } finally {
      sample.dispose();
    }
  }

  List<StyleRecommendation> recommendLocally({
    required List<HairStyleModel> catalogue,
    FaceShape? faceShape,
    HairTexture? hairTexture,
    HairLength? preferredLength,
    MaintenanceLevel? maintenanceLevel,
    int limit = 5,
  }) {
    final scored = <({double score, HairStyleModel style, List<String> reasons})>[];

    for (final item in catalogue) {
      var score = 0.0;
      var weights = 0.0;
      final reasons = <String>[];

      if (hairTexture != null) {
        weights += 0.40;
        if (item.suitableHairTextures.contains(hairTexture)) {
          score += 0.40;
          reasons.add('${hairTexture.label} saç dokusuyla uyumlu');
        }
      }
      if (faceShape != null) {
        weights += 0.30;
        if (item.suitableFaceShapes.contains(faceShape)) {
          score += 0.30;
          reasons.add('${faceShape.label} yüz oranıyla dengeli');
        }
      }
      if (preferredLength != null) {
        weights += 0.15;
        if (item.hairLength == preferredLength) {
          score += 0.15;
          reasons.add('${preferredLength.label} uzunluk tercihine uygun');
        }
      }
      if (maintenanceLevel != null) {
        weights += 0.15;
        if (item.maintenanceLevel == maintenanceLevel) {
          score += 0.15;
          reasons.add('${maintenanceLevel.label} seviyesine uygun');
        }
      }

      final normalized = weights > 0
          ? double.parse((score / weights).toStringAsFixed(2))
          : 0.75;
      if (reasons.isEmpty) {
        reasons.add('Genel katalog önerisi');
      }
      scored.add((score: normalized, style: item, reasons: reasons));
    }

    scored.sort((a, b) {
      final scoreCmp = b.score.compareTo(a.score);
      if (scoreCmp != 0) return scoreCmp;
      return a.style.estimatedDurationMinutes
          .compareTo(b.style.estimatedDurationMinutes);
    });

    return scored
        .take(limit)
        .map(
          (entry) => StyleRecommendation(
            style: entry.style,
            matchScore: entry.score,
            matchReasons: entry.reasons,
            advisoryNote:
                'Önerilen model bir başlangıç fikridir; son kararı berberinizle birlikte siz verirsiniz.',
          ),
        )
        .toList();
  }

  LightingCondition _classifyLighting(double luminance) {
    if (luminance < 0.30) return LightingCondition.low;
    if (luminance > 0.85) return LightingCondition.bright;
    return LightingCondition.normal;
  }

  FaceShape _classifyFaceShape(double widthToHeight, double jawToForehead) {
    if (widthToHeight >= 0.85 && jawToForehead >= 0.90) {
      return FaceShape.round;
    }
    if (widthToHeight >= 0.80 && jawToForehead >= 0.95) {
      return FaceShape.square;
    }
    if (jawToForehead < 0.78) {
      return FaceShape.heart;
    }
    if (widthToHeight < 0.68) {
      return FaceShape.oblong;
    }
    if (jawToForehead < 0.85 && widthToHeight >= 0.74) {
      return FaceShape.diamond;
    }
    return FaceShape.oval;
  }
}
