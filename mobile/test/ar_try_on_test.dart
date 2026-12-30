import 'package:barber_platform_mobile/core/permissions/permission_handler.dart';
import 'package:barber_platform_mobile/features/ar_try_on/ar_hair_painter.dart';
import 'package:barber_platform_mobile/features/ar_try_on/ar_try_on_engine.dart';
import 'package:barber_platform_mobile/features/ar_try_on/ar_try_on_models.dart';
import 'package:barber_platform_mobile/features/ar_try_on/ar_try_on_repository.dart';
import 'package:barber_platform_mobile/features/ar_try_on/ar_try_on_screen.dart';
import 'package:barber_platform_mobile/features/style_assistant/style_assistant_models.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

class _FakePermissionGateway implements PermissionGateway {
  _FakePermissionGateway(this.status);

  final PermissionOutcome status;
  int requestCount = 0;

  @override
  Future<PermissionOutcome> request(PermissionType type) async {
    requestCount++;
    return status;
  }
}

class _CustomFrameSampler implements ArFrameSampler {
  _CustomFrameSampler(this.frame);

  final SyntheticArFrame frame;

  @override
  Future<SyntheticArFrame> captureEphemeralFrame() async => frame;
}

void main() {
  group('ArTryOnEngine', () {
    const engine = ArTryOnEngine();

    test('never enables face recognition or identity extraction', () {
      expect(ArTryOnEngine.faceRecognitionEnabled, isFalse);
      expect(ArTryOnEngine.identityExtractionEnabled, isFalse);
    });

    test('falls back to static 2D on permission denied, low battery, thermal, low fps, latency', () {
      expect(
        engine
            .evaluate(
              hasCameraPermission: false,
              capabilities: ArDeviceCapabilities.defaultSupported,
            )
            .fallbackReason,
        ArFallbackReason.permissionDenied,
      );

      expect(
        engine
            .evaluate(
              hasCameraPermission: true,
              capabilities: const ArDeviceCapabilities(
                platform: ArPlatform.android,
                osMajorVersion: 8,
                ramGb: 2.0,
              ),
            )
            .fallbackReason,
        ArFallbackReason.unsupportedDevice,
      );

      expect(
        engine
            .evaluate(
              hasCameraPermission: true,
              capabilities: const ArDeviceCapabilities(
                platform: ArPlatform.ios,
                osMajorVersion: 17,
                ramGb: 6.0,
                thermalState: ArThermalState.serious,
              ),
            )
            .fallbackReason,
        ArFallbackReason.thermalThrottling,
      );

      expect(
        engine
            .evaluate(
              hasCameraPermission: true,
              capabilities: const ArDeviceCapabilities(
                platform: ArPlatform.android,
                osMajorVersion: 13,
                ramGb: 6.0,
                batteryPercent: 10,
                isCharging: false,
              ),
            )
            .fallbackReason,
        ArFallbackReason.lowBattery,
      );

      expect(
        engine
            .evaluate(
              hasCameraPermission: true,
              capabilities: const ArDeviceCapabilities(
                platform: ArPlatform.android,
                osMajorVersion: 13,
                ramGb: 6.0,
                measuredFps: 14.0,
              ),
            )
            .fallbackReason,
        ArFallbackReason.lowFps,
      );

      expect(
        engine
            .evaluate(
              hasCameraPermission: true,
              capabilities: const ArDeviceCapabilities(
                platform: ArPlatform.android,
                osMajorVersion: 13,
                ramGb: 6.0,
                cameraLatencyMs: 110,
              ),
            )
            .fallbackReason,
        ArFallbackReason.highCameraLatency,
      );
    });

    test('handles synthetic poor lighting, extreme angle, glasses, and headwear', () {
      final lowLightFrame = SyntheticArFrame(
        yawDegrees: 0,
        pitchDegrees: 0,
        rollDegrees: 0,
        lightingScore: 0.15,
      );
      final lowLightResult = engine.evaluate(
        hasCameraPermission: true,
        capabilities: ArDeviceCapabilities.defaultSupported,
        frame: lowLightFrame,
      );
      expect(lowLightResult.liveArActive, isFalse);
      expect(lowLightResult.fallbackReason, ArFallbackReason.poorLighting);
      expect(lowLightFrame.isDisposed, isTrue);

      final headwearFrame = SyntheticArFrame(
        yawDegrees: 0,
        pitchDegrees: 0,
        rollDegrees: 0,
        lightingScore: 0.85,
        hasHeadwear: true,
      );
      final headwearResult = engine.evaluate(
        hasCameraPermission: true,
        capabilities: ArDeviceCapabilities.defaultSupported,
        frame: headwearFrame,
      );
      expect(headwearResult.liveArActive, isFalse);
      expect(headwearResult.fallbackReason, ArFallbackReason.headwearDetected);
      expect(headwearFrame.isDisposed, isTrue);

      final glassesAngleFrame = SyntheticArFrame(
        yawDegrees: 34,
        pitchDegrees: 5,
        rollDegrees: 3,
        lightingScore: 0.8,
        hasGlasses: true,
      );
      final glassesResult = engine.evaluate(
        hasCameraPermission: true,
        capabilities: ArDeviceCapabilities.defaultSupported,
        frame: glassesAngleFrame,
      );
      expect(glassesResult.liveArActive, isTrue);
      expect(glassesResult.glassesPreserved, isTrue);
      expect(glassesResult.warnings.length, 2);
      expect(glassesAngleFrame.isDisposed, isTrue);
    });
  });

  group('ArTryOnScreen', () {
    testWidgets('requires explicit consent before requesting camera permission', (tester) async {
      final gateway = _FakePermissionGateway(PermissionOutcome.granted);
      await tester.pumpWidget(
        MaterialApp(
          home: ArTryOnScreen(
            repository: ArTryOnRepository(),
            permissionGateway: gateway,
            onTransferToBooking: (_) {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('ar-consent-card')), findsOneWidget);
      final startBtn = tester.widget<FilledButton>(
        find.byKey(const Key('ar-start-button')),
      );
      expect(startBtn.onPressed, isNull);
      expect(gateway.requestCount, 0);

      await tester.tap(find.byKey(const Key('ar-consent-checkbox')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('ar-start-button')));
      await tester.pumpAndSettle();

      expect(gateway.requestCount, 1);
      expect(find.byKey(const Key('ar-preview-stage')), findsOneWidget);
    });

    testWidgets('falls back to static 2D on permission denial and shows explicit save confirmation', (tester) async {
      final gateway = _FakePermissionGateway(PermissionOutcome.denied);
      HairModelBookingDraft? transferred;

      await tester.pumpWidget(
        MaterialApp(
          home: ArTryOnScreen(
            repository: ArTryOnRepository(),
            permissionGateway: gateway,
            frameSampler: _CustomFrameSampler(
              SyntheticArFrame(
                yawDegrees: 0,
                pitchDegrees: 0,
                rollDegrees: 0,
                lightingScore: 0.9,
              ),
            ),
            onTransferToBooking: (draft) => transferred = draft,
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const Key('ar-consent-checkbox')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('ar-start-button')));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('ar-fallback-banner')), findsOneWidget);

      await tester.ensureVisible(find.byKey(const Key('ar-save-request-button')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('ar-save-request-button')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('ar-save-confirm-dialog')), findsOneWidget);

      await tester.tap(find.byKey(const Key('ar-save-confirm-btn')));
      await tester.pumpAndSettle();
      ScaffoldMessenger.of(tester.element(find.byType(Scaffold))).hideCurrentSnackBar();
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.byKey(const Key('ar-transfer-to-booking-button')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('ar-transfer-to-booking-button')));
      await tester.pumpAndSettle();
      expect(transferred, isNotNull);
      expect(transferred!.referenceCode, 'taper_fade_textured');
    });

    testWidgets('supports selecting hair silhouettes, dragging, scaling, opacity, and reset', (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          home: ArTryOnScreen(
            repository: ArTryOnRepository(),
            onTransferToBooking: (_) {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const Key('ar-static-fallback-button')));
      await tester.pumpAndSettle();

      // Verify mirror toggle is enabled by default.
      final mirrorChip = tester.widget<FilterChip>(
        find.byKey(const Key('ar-mirror-toggle')),
      );
      expect(mirrorChip.selected, isTrue);

      // Drag hair overlay and check painter offset updates.
      await tester.ensureVisible(find.byKey(const Key('ar-hair-gesture-area')));
      await tester.pumpAndSettle();
      await tester.drag(
        find.byKey(const Key('ar-hair-gesture-area')),
        const Offset(60, -40),
      );
      await tester.pumpAndSettle();

      ArHairOverlayPainter currentPainter() {
        final paint = tester.widget<CustomPaint>(
          find.descendant(
            of: find.byKey(const Key('ar-hair-gesture-area')),
            matching: find.byType(CustomPaint),
          ),
        );
        return paint.painter! as ArHairOverlayPainter;
      }

      expect(currentPainter().offsetX, greaterThan(0.0));
      expect(currentPainter().offsetY, lessThan(0.0));

      // Adjust scale and opacity sliders.
      final scaleSlider = find.byKey(const Key('ar-scale-slider'));
      await tester.ensureVisible(scaleSlider);
      await tester.drag(scaleSlider, const Offset(60, 0));
      await tester.pumpAndSettle();
      expect(currentPainter().scale, greaterThan(1.0));

      final opacitySlider = find.byKey(const Key('ar-opacity-slider'));
      await tester.ensureVisible(opacitySlider);
      await tester.drag(opacitySlider, const Offset(-80, 0));
      await tester.pumpAndSettle();
      expect(currentPainter().opacity, lessThan(0.88));

      // Reset adjustments.
      final resetBtn = find.byKey(const Key('ar-reset-adjustments-button'));
      await tester.ensureVisible(resetBtn);
      await tester.tap(resetBtn);
      await tester.pumpAndSettle();
      expect(currentPainter().offsetX, 0.0);
      expect(currentPainter().offsetY, 0.0);
      expect(currentPainter().scale, 1.0);
      expect(currentPainter().opacity, 0.88);

      // Select Pompadour and Buzz Cut from bottom selector.
      await tester.ensureVisible(find.byKey(const Key('ar-asset-pompadour')));
      await tester.tap(find.byKey(const Key('ar-asset-pompadour')));
      await tester.pumpAndSettle();
      expect(currentPainter().styleCode, 'pompadour');

      await tester.ensureVisible(find.byKey(const Key('ar-asset-buzz_cut_lineup')));
      await tester.tap(find.byKey(const Key('ar-asset-buzz_cut_lineup')));
      await tester.pumpAndSettle();
      expect(currentPainter().styleCode, 'buzz_cut_lineup');
    });
  });
}
