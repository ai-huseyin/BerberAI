import 'dart:math' as math;

import 'package:barber_platform_mobile/features/ar_try_on/ar_try_on_models.dart';

abstract class ArFrameSampler {
  Future<SyntheticArFrame> captureEphemeralFrame();
}

class DefaultSyntheticArFrameSampler implements ArFrameSampler {
  const DefaultSyntheticArFrameSampler();

  @override
  Future<SyntheticArFrame> captureEphemeralFrame() async {
    return SyntheticArFrame(
      yawDegrees: 0.0,
      pitchDegrees: 0.0,
      rollDegrees: 0.0,
      lightingScore: 0.85,
      hasGlasses: false,
      hasHeadwear: false,
      hairSegmentationConfidence: 0.94,
    );
  }
}

/// Preview-only on-device AR pose & fallback engine.
/// Never performs face recognition or identity extraction.
class ArTryOnEngine {
  const ArTryOnEngine();

  static const bool faceRecognitionEnabled = false;
  static const bool identityExtractionEnabled = false;

  ArPreviewTransform evaluate({
    required bool hasCameraPermission,
    required ArDeviceCapabilities capabilities,
    SyntheticArFrame? frame,
  }) {
    if (!hasCameraPermission) {
      return _fallback(
        ArFallbackReason.permissionDenied,
        ['Kamera izni verilmediği için statik 2D önizleme kullanılıyor.'],
      );
    }

    if (!capabilities.isHardwareTierSupported) {
      return _fallback(
        ArFallbackReason.unsupportedDevice,
        ['Cihaz OS/RAM seviyesi canlı AR için yetersiz; statik önizleme aktif.'],
      );
    }

    if (capabilities.thermalState == ArThermalState.serious ||
        capabilities.thermalState == ArThermalState.critical) {
      return _fallback(
        ArFallbackReason.thermalThrottling,
        ['Cihaz ısınması nedeniyle canlı AR duraklatıldı.'],
      );
    }

    if (capabilities.batteryPercent < 15 && !capabilities.isCharging) {
      return _fallback(
        ArFallbackReason.lowBattery,
        ['Düşük pil (<%15) nedeniyle statik önizleme moduna geçildi.'],
      );
    }

    if (capabilities.measuredFps < 18.0) {
      return _fallback(
        ArFallbackReason.lowFps,
        ['Düşük FPS algılandı; akıcılık için statik 2D önizleme aktif.'],
      );
    }

    if (capabilities.cameraLatencyMs > 80) {
      return _fallback(
        ArFallbackReason.highCameraLatency,
        ['Yüksek kamera gecikmesi nedeniyle statik önizleme moduna geçildi.'],
      );
    }

    if (frame == null) {
      return const ArPreviewTransform(
        liveArActive: true,
        fallbackReason: ArFallbackReason.none,
        offsetX: 0.0,
        offsetY: 0.0,
        scale: 1.0,
        rotationRadians: 0.0,
        warnings: [],
      );
    }

    final warnings = <String>[];

    if (frame.lightingScore < 0.30) {
      frame.dispose();
      return _fallback(
        ArFallbackReason.poorLighting,
        ['Ortam ışığı yetersiz; daha net önizleme için statik moda geçildi.'],
      );
    }

    if (frame.hasHeadwear) {
      frame.dispose();
      return _fallback(
        ArFallbackReason.headwearDetected,
        [
          'Baş örtüsü/şapka algılandı; saç maskesi yerine statik karşılaştırma sunuluyor.',
        ],
      );
    }

    if (frame.yawDegrees.abs() > 30.0 || frame.pitchDegrees.abs() > 25.0) {
      warnings.add('Baş açısı sınırda; en iyi önizleme için kameraya düz bakın.');
    }

    if (frame.hasGlasses) {
      warnings.add('Gözlük algılandı; saç katmanı göz bölgesini kapatmayacak şekilde hizalandı.');
    }

    final clampedYaw = frame.yawDegrees.clamp(-35.0, 35.0);
    final clampedPitch = frame.pitchDegrees.clamp(-25.0, 25.0);
    final offsetX = (clampedYaw / 35.0) * 18.0;
    final offsetY = (clampedPitch / 25.0) * 12.0;
    final rotationRadians = frame.rollDegrees * (math.pi / 180.0);

    frame.dispose();

    return ArPreviewTransform(
      liveArActive: true,
      fallbackReason: ArFallbackReason.none,
      offsetX: offsetX,
      offsetY: offsetY,
      scale: 1.0,
      rotationRadians: rotationRadians,
      warnings: warnings,
      glassesPreserved: true,
    );
  }

  ArPreviewTransform _fallback(ArFallbackReason reason, List<String> warnings) {
    return ArPreviewTransform(
      liveArActive: false,
      fallbackReason: reason,
      offsetX: 0.0,
      offsetY: 0.0,
      scale: 1.0,
      rotationRadians: 0.0,
      warnings: warnings,
    );
  }
}
