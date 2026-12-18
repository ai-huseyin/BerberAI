import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:barber_platform_mobile/features/scheduling/schedule_management_screen.dart';

void main() {
  testWidgets('ScheduleManagementScreen emits working hour and break drafts', (
    WidgetTester tester,
  ) async {
    WorkingHourDraft? savedHours;
    BreakDraft? savedBreak;
    await tester.pumpWidget(
      MaterialApp(
        home: ScheduleManagementScreen(
          onSaveWorkingHour: (draft) => savedHours = draft,
          onAddBreak: (draft) => savedBreak = draft,
        ),
      ),
    );

    await tester.tap(find.byKey(const Key('save-hours-button')));
    await tester.pump();
    expect(savedHours, isNotNull);
    expect(savedHours!.dayOfWeek, 0);
    expect(savedHours!.startTime, '09:00');
    expect(savedHours!.endTime, '19:00');
    expect(savedHours!.isClosed, isFalse);

    await tester.tap(find.byKey(const Key('add-break-button')));
    await tester.pump();
    expect(savedBreak, isNotNull);
    expect(savedBreak!.startTime, '12:30');
    expect(savedBreak!.endTime, '13:30');
  });
}
