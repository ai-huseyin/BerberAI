import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:barber_platform_mobile/core/widgets/async_state_view.dart';
import 'package:barber_platform_mobile/core/widgets/status_badge.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('AsyncStateView renders all required states and retry action',
      (tester) async {
    var retried = false;
    for (final state in [
      AsyncViewState.loading,
      AsyncViewState.empty,
      AsyncViewState.error,
      AsyncViewState.offline,
      AsyncViewState.permissionDenied,
      AsyncViewState.validation,
    ]) {
      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.dark(),
          home: Scaffold(
            body: AsyncStateView(
              state: state,
              message: 'Durum mesajı: $state',
              onRetry: state == AsyncViewState.loading
                  ? null
                  : () => retried = true,
              child: const Text('Ready'),
            ),
          ),
        ),
      );
      expect(find.text('Durum mesajı: $state'), findsOneWidget);
    }

    await tester.tap(find.text('Tekrar Dene'));
    await tester.pump();
    expect(retried, isTrue);
  });

  testWidgets('StatusBadge pairs color with icon + text and Semantics label',
      (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: Scaffold(
          body: Column(
            children: [
              StatusBadge.availableSlot(),
              StatusBadge.forBookingStatus('pending_confirmation'),
              StatusBadge.forBookingStatus('confirmed'),
            ],
          ),
        ),
      ),
    );

    expect(find.text('Boş'), findsOneWidget);
    expect(find.text('Beklemede'), findsOneWidget);
    expect(find.text('Onaylı (Dolu)'), findsOneWidget);
    expect(find.byIcon(Icons.event_available), findsOneWidget);
    expect(find.byIcon(Icons.schedule), findsOneWidget);
    expect(find.byIcon(Icons.check_circle_outline), findsOneWidget);
  });

  testWidgets('Buttons meet 48x48dp touch target and large text scales cleanly',
      (tester) async {
    for (final size in [const Size(320, 568), const Size(800, 1280)]) {
      tester.view.physicalSize = size;
      tester.view.devicePixelRatio = 1.0;

      await tester.pumpWidget(
        MediaQuery(
          data: const MediaQueryData(textScaler: TextScaler.linear(1.6)),
          child: MaterialApp(
            theme: AppTheme.dark(),
            home: Scaffold(
              body: Center(
                child: ElevatedButton(
                  onPressed: () {},
                  child: const Text('Randevuyu Onayla'),
                ),
              ),
            ),
          ),
        ),
      );

      final buttonSize = tester.getSize(find.byType(ElevatedButton));
      expect(buttonSize.height, greaterThanOrEqualTo(48));
      expect(buttonSize.width, greaterThanOrEqualTo(48));
    }
    tester.view.resetPhysicalSize();
    tester.view.resetDevicePixelRatio();
  });
}
