import 'package:barber_platform_mobile/features/shops/shop_management_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('falls back to manual address when GPS permission is denied', (
    WidgetTester tester,
  ) async {
    ShopLocationDraft? saved;
    await tester.pumpWidget(
      MaterialApp(
        home: ShopManagementScreen(
          gpsPermissionGranted: false,
          onSaveLocation: (draft) => saved = draft,
        ),
      ),
    );

    expect(
      find.text(
        'GPS permission denied. Enter your shop address manually or drop a manual pin.',
      ),
      findsOneWidget,
    );

    await tester.enterText(find.byType(TextField).at(0), 'Bahariye Cad. No 12');
    await tester.enterText(find.byType(TextField).at(1), 'Istanbul');
    await tester.enterText(find.byType(TextField).at(2), 'Kadikoy');
    await tester.tap(find.text('Save Location'));
    await tester.pump();

    expect(saved, isNotNull);
    expect(saved!.source, LocationSource.manualAddress);
    expect(saved!.city, 'Istanbul');
  });
}
