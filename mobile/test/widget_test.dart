import 'package:barber_platform_mobile/main.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('renders foundation placeholder', (WidgetTester tester) async {
    await tester.pumpWidget(const BarberPlatformApp());
    expect(find.text('Barber Platform Mobile — Phase 01 Foundation'), findsOneWidget);
  });
}
