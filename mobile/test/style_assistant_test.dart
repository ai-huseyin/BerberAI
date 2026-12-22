import 'dart:convert';

import 'package:barber_platform_mobile/core/auth/secure_token_storage.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/core/permissions/permission_handler.dart';
import 'package:barber_platform_mobile/features/customer/customer_repository.dart';
import 'package:barber_platform_mobile/features/customer/shop_detail_booking_screen.dart';
import 'package:barber_platform_mobile/features/style_assistant/on_device_style_analyzer.dart';
import 'package:barber_platform_mobile/features/style_assistant/style_assistant_models.dart';
import 'package:barber_platform_mobile/features/style_assistant/style_assistant_repository.dart';
import 'package:barber_platform_mobile/features/style_assistant/style_assistant_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_fakes.dart';

class _TrackingCameraPermissionGateway implements PermissionGateway {
  _TrackingCameraPermissionGateway(this.outcome);

  final PermissionOutcome outcome;
  int requestCount = 0;

  @override
  Future<PermissionOutcome> request(PermissionType type) async {
    requestCount++;
    return outcome;
  }
}

class _FixedFrameSampler implements OnDeviceCameraSampler {
  _FixedFrameSampler(this.sample);

  final OnDeviceFrameSample sample;

  @override
  Future<OnDeviceFrameSample> captureEphemeralFrame() async => sample;
}

void main() {
  test('OnDeviceStyleAnalyzer blocks camera without consent/permission and disposes ephemeral frame', () async {
    const analyzer = OnDeviceStyleAnalyzer();
    final sample = OnDeviceFrameSample(
      faceWidthToHeightRatio: 0.74,
      jawToForeheadRatio: 0.90,
      luminanceScore: 0.65,
      sharpnessScore: 0.85,
      observedHairTexture: HairTexture.curly,
      deviceTier: DeviceCameraTier.flagship,
    );

    await expectLater(
      analyzer.analyzeWithConsent(
        explicitConsentAccepted: false,
        cameraPermission: PermissionOutcome.granted,
        sampler: _FixedFrameSampler(sample),
      ),
      throwsStateError,
    );

    await expectLater(
      analyzer.analyzeWithConsent(
        explicitConsentAccepted: true,
        cameraPermission: PermissionOutcome.denied,
        sampler: _FixedFrameSampler(sample),
      ),
      throwsStateError,
    );

    final result = await analyzer.analyzeWithConsent(
      explicitConsentAccepted: true,
      cameraPermission: PermissionOutcome.granted,
      sampler: _FixedFrameSampler(sample),
    );
    expect(result.photoPersisted, isFalse);
    expect(result.serverUploaded, isFalse);
    expect(result.faceRecognitionPerformed, isFalse);
    expect(result.qualityPassed, isTrue);
    expect(result.detectedHairTexture, HairTexture.curly);
    expect(sample.isDisposed, isTrue);
  });

  test('OnDeviceStyleAnalyzer handles low lighting, budget device blur, and diverse hair textures', () async {
    const analyzer = OnDeviceStyleAnalyzer();

    for (final texture in HairTexture.values) {
      final lowLightBudget = OnDeviceFrameSample(
        faceWidthToHeightRatio: 0.86,
        jawToForeheadRatio: 0.92,
        luminanceScore: 0.20,
        sharpnessScore: 0.40,
        observedHairTexture: texture,
        deviceTier: DeviceCameraTier.budget,
      );
      final result = await analyzer.analyzeWithConsent(
        explicitConsentAccepted: true,
        cameraPermission: PermissionOutcome.granted,
        sampler: _FixedFrameSampler(lowLightBudget),
      );
      expect(result.qualityPassed, isFalse);
      expect(result.lightingCondition, LightingCondition.low);
      expect(result.qualityWarning, isNotNull);
      expect(result.detectedHairTexture, texture);
      expect(lowLightBudget.isDisposed, isTrue);
    }
  });

  testWidgets('StyleAssistantScreen enforces consent before camera permission, supports manual gallery, feedback, and booking transfer', (tester) async {
    final storage = InMemorySecureTokenStorage(
      const AuthTokenPair(
        accessToken: 'cust-token',
        refreshToken: 'cust-ref',
        sessionId: 'cust-sess',
      ),
    );
    final transport = FakeApiTransport((method, uri, headers, body) async {
      if (method == 'GET' && uri.path == '/api/v1/style-assistant/catalogue') {
        return jsonResponse({
          'items': [
            {
              'style_code': 'curly_top_undercut',
              'name': 'Curly Top Undercut',
              'short_description': 'Doğal bukleleri üstte belirgin bırakan kesim.',
              'suitable_face_shapes': ['oval', 'round'],
              'suitable_hair_textures': ['curly', 'wavy'],
              'hair_length': 'medium',
              'maintenance_level': 'medium',
              'estimated_duration_minutes': 45,
              'suggested_service_category': 'Saç Kesimi',
              'barber_notes_template': 'Üst bukle boyu korunsun.',
              'tags': ['kivircik'],
            },
          ],
          'total': 1,
          'privacy_notice': {
            'purpose': 'Saç modeli önerisi.',
            'data_processed': 'Geçici oran.',
            'server_photo_retention_seconds': 0,
            'face_recognition_enabled': false,
            'sensitive_attribute_inference_enabled': false,
            'disclaimer': 'Kesin uygunluk garantisi vermez.',
          },
        });
      }
      if (method == 'POST' && uri.path == '/api/v1/style-assistant/feedback') {
        return jsonResponse({
          'recorded': true,
          'style_code': 'curly_top_undercut',
          'input_mode': 'manual',
          'helpful': true,
          'recorded_at': '2026-12-22T10:00:00Z',
        }, statusCode: 201);
      }
      return jsonResponse({}, statusCode: 404);
    });

    final client = ApiClient(
      baseUrl: 'https://api.example.test',
      tokenStorage: storage,
      transport: transport,
    );
    final repo = StyleAssistantRepository(apiClient: client);
    final permissionGateway =
        _TrackingCameraPermissionGateway(PermissionOutcome.denied);
    HairModelBookingDraft? transferred;

    await tester.pumpWidget(
      MaterialApp(
        home: StyleAssistantScreen(
          repository: repo,
          permissionGateway: permissionGateway,
          onTransferToBooking: (draft) => transferred = draft,
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('style-disclaimer-card')), findsOneWidget);
    expect(find.byKey(const Key('style-manual-preferences-card')), findsOneWidget);
    expect(permissionGateway.requestCount, 0);

    // Switch to optional camera mode: consent card appears BEFORE permission request
    await tester.tap(find.text('Kamera (İsteğe Bağlı)'));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('style-consent-card')), findsOneWidget);
    expect(permissionGateway.requestCount, 0);

    // Accepting consent triggers camera permission; denied shows fallback
    await tester.tap(find.byKey(const Key('style-consent-accept-button')));
    await tester.pumpAndSettle();
    expect(permissionGateway.requestCount, 1);
    expect(find.byKey(const Key('style-camera-denied-banner')), findsOneWidget);

    // Feedback & single-action transfer to booking
    await tester.tap(find.byKey(const Key('feedback-helpful-curly_top_undercut')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('style-feedback-confirmation')), findsOneWidget);

    await tester.tap(find.byKey(const Key('transfer-style-curly_top_undercut')));
    await tester.pumpAndSettle();
    expect(transferred, isNotNull);
    expect(transferred!.referenceCode, 'curly_top_undercut');
  });

  testWidgets('ShopDetailBookingScreen attaches editable hair_model to booking and lets customer modify or clear it', (tester) async {
    Map<String, dynamic>? capturedBookingBody;
    final storage = InMemorySecureTokenStorage(
      const AuthTokenPair(
        accessToken: 'cust-token',
        refreshToken: 'cust-ref',
        sessionId: 'cust-sess',
      ),
    );
    final transport = FakeApiTransport((method, uri, headers, body) async {
      if (method == 'GET' && uri.path == '/api/v1/shops/shop-1') {
        return jsonResponse({
          'id': 'shop-1',
          'name': 'Moda Barber',
          'slug': 'moda-barber',
          'city': 'Istanbul',
          'district': 'Kadikoy',
          'address_line': 'Moda Cad. 10',
          'staff': [
            {'id': 'staff-1', 'display_name': 'Ali Usta'},
          ],
        });
      }
      if (method == 'GET' && uri.path == '/api/v1/shops/shop-1/services') {
        return jsonResponseList([
          {
            'id': 'svc-1',
            'shop_id': 'shop-1',
            'name': 'Saç Kesimi',
            'category': 'haircut',
            'duration_minutes': 30,
            'buffer_minutes': 5,
            'price': {'amount': '350.00', 'currency': 'TRY'},
            'is_active': true,
          },
        ]);
      }
      if (method == 'GET' &&
          uri.path == '/api/v1/shops/shop-1/availability/slots') {
        return jsonResponse({
          'shop_id': 'shop-1',
          'shop_timezone': 'Europe/Istanbul',
          'total_service_minutes': 30,
          'buffer_minutes': 5,
          'subtotal': {'amount': '350.00', 'currency': 'TRY'},
          'slots': [
            {
              'staff_profile_id': 'staff-1',
              'staff_display_name': 'Ali Usta',
              'start_at_utc': '2026-12-23T07:00:00Z',
              'end_at_utc': '2026-12-23T07:30:00Z',
              'local_time_range': '10:00 - 10:30',
            },
          ],
        });
      }
      if (method == 'POST' && uri.path == '/api/v1/bookings') {
        capturedBookingBody = jsonDecode(body!) as Map<String, dynamic>;
        return jsonResponse({
          'id': 'bk-1',
          'shop_id': 'shop-1',
          'staff_profile_id': 'staff-1',
          'staff_display_name_snapshot': 'Ali Usta',
          'status': 'confirmed',
          'start_at': '2026-12-23T07:00:00Z',
          'end_at': '2026-12-23T07:30:00Z',
          'shop_timezone': 'Europe/Istanbul',
          'total_service_minutes': 30,
          'subtotal': {'amount': '350.00', 'currency': 'TRY'},
          'items': const [],
        }, statusCode: 201);
      }
      return jsonResponse({}, statusCode: 404);
    });

    final client = ApiClient(
      baseUrl: 'https://api.example.test',
      tokenStorage: storage,
      transport: transport,
    );
    final repo = CustomerRepository(apiClient: client);

    await tester.pumpWidget(
      MaterialApp(
        home: ShopDetailBookingScreen(
          shopId: 'shop-1',
          repository: repo,
          initialDate: DateTime(2026, 12, 23),
          initialHairModel: const HairModelBookingDraft(
            styleName: 'Curly Top Undercut',
            referenceCode: 'curly_top_undercut',
            notes: 'Üst bukle boyu korunsun.',
          ),
          onBookingCreated: (_) {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('selected-hair-model-card')), findsOneWidget);
    await tester.enterText(
      find.byKey(const Key('hair-model-notes-field')),
      'Yanlar daha doğal kalsın.',
    );

    await tester.tap(find.byKey(const Key('service-checkbox-svc-1')));
    await tester.pumpAndSettle();

    await tester.tap(find.text('10:00 - 10:30 (Ali Usta)'));
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const Key('confirm-booking-button')));
    await tester.pumpAndSettle();

    expect(capturedBookingBody, isNotNull);
    final hairModel = capturedBookingBody!['hair_model'] as Map<String, dynamic>;
    expect(hairModel['style_name'], 'Curly Top Undercut');
    expect(hairModel['reference_code'], 'curly_top_undercut');
    expect(hairModel['notes'], 'Yanlar daha doğal kalsın.');
  });
}
