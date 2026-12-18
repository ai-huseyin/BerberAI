import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:barber_platform_mobile/features/services/service_catalog_screen.dart';

void main() {
  testWidgets('ServiceCatalogScreen submits draft with category and price', (
    WidgetTester tester,
  ) async {
    ServiceDraft? saved;
    await tester.pumpWidget(
      MaterialApp(
        home: ServiceCatalogScreen(
          onSaveService: (draft) => saved = draft,
        ),
      ),
    );

    await tester.enterText(
      find.byKey(const Key('service-name-field')),
      'Saç + Sakal',
    );
    await tester.enterText(
      find.byKey(const Key('service-duration-field')),
      '45',
    );
    await tester.enterText(
      find.byKey(const Key('service-price-field')),
      '350.00',
    );
    await tester.tap(find.byKey(const Key('save-service-button')));
    await tester.pump();

    expect(saved, isNotNull);
    expect(saved!.name, 'Saç + Sakal');
    expect(saved!.durationMinutes, 45);
    expect(saved!.priceAmount, '350.00');
    expect(saved!.category, ServiceCategoryOption.hair);
  });
}
