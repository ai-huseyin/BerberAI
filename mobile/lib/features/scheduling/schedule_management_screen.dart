import 'package:flutter/material.dart';

class WorkingHourDraft {
  WorkingHourDraft({
    required this.dayOfWeek,
    required this.startTime,
    required this.endTime,
    required this.isClosed,
  });

  final int dayOfWeek;
  final String startTime;
  final String endTime;
  final bool isClosed;
}

class BreakDraft {
  BreakDraft({
    required this.dayOfWeek,
    required this.startTime,
    required this.endTime,
    required this.label,
  });

  final int dayOfWeek;
  final String startTime;
  final String endTime;
  final String label;
}

class ScheduleManagementScreen extends StatefulWidget {
  const ScheduleManagementScreen({
    super.key,
    this.onSaveWorkingHour,
    this.onAddBreak,
  });

  final ValueChanged<WorkingHourDraft>? onSaveWorkingHour;
  final ValueChanged<BreakDraft>? onAddBreak;

  @override
  State<ScheduleManagementScreen> createState() =>
      _ScheduleManagementScreenState();
}

class _ScheduleManagementScreenState extends State<ScheduleManagementScreen> {
  static const _dayLabels = [
    'Pazartesi',
    'Salı',
    'Çarşamba',
    'Perşembe',
    'Cuma',
    'Cumartesi',
    'Pazar',
  ];

  int _selectedDay = 0;
  bool _isClosed = false;
  final _startController = TextEditingController(text: '09:00');
  final _endController = TextEditingController(text: '19:00');
  final _breakStartController = TextEditingController(text: '12:30');
  final _breakEndController = TextEditingController(text: '13:30');
  final _breakLabelController = TextEditingController(text: 'Öğle Molası');

  @override
  void dispose() {
    _startController.dispose();
    _endController.dispose();
    _breakStartController.dispose();
    _breakEndController.dispose();
    _breakLabelController.dispose();
    super.dispose();
  }

  void _saveHours() {
    widget.onSaveWorkingHour?.call(
      WorkingHourDraft(
        dayOfWeek: _selectedDay,
        startTime: _startController.text.trim(),
        endTime: _endController.text.trim(),
        isClosed: _isClosed,
      ),
    );
  }

  void _addBreak() {
    widget.onAddBreak?.call(
      BreakDraft(
        dayOfWeek: _selectedDay,
        startTime: _breakStartController.text.trim(),
        endTime: _breakEndController.text.trim(),
        label: _breakLabelController.text.trim(),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Mesai ve Mola Yönetimi')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          DropdownButtonFormField<int>(
            key: const Key('schedule-day-dropdown'),
            initialValue: _selectedDay,
            decoration: const InputDecoration(labelText: 'Gün'),
            items: List.generate(
              7,
              (index) => DropdownMenuItem(
                value: index,
                child: Text(_dayLabels[index]),
              ),
            ),
            onChanged: (val) {
              if (val != null) {
                setState(() => _selectedDay = val);
              }
            },
          ),
          SwitchListTile(
            key: const Key('schedule-closed-switch'),
            title: const Text('Kapalı'),
            value: _isClosed,
            onChanged: (v) => setState(() => _isClosed = v),
          ),
          Row(
            children: [
              Expanded(
                child: TextField(
                  key: const Key('schedule-start-field'),
                  controller: _startController,
                  enabled: !_isClosed,
                  decoration: const InputDecoration(labelText: 'Başlangıç'),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: TextField(
                  key: const Key('schedule-end-field'),
                  controller: _endController,
                  enabled: !_isClosed,
                  decoration: const InputDecoration(labelText: 'Bitiş'),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          ElevatedButton(
            key: const Key('save-hours-button'),
            onPressed: _saveHours,
            child: const Text('Mesaiyi Kaydet'),
          ),
          const Divider(height: 32),
          TextField(
            key: const Key('break-label-field'),
            controller: _breakLabelController,
            decoration: const InputDecoration(labelText: 'Mola Adı'),
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: TextField(
                  key: const Key('break-start-field'),
                  controller: _breakStartController,
                  decoration: const InputDecoration(labelText: 'Mola Başlangıç'),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: TextField(
                  key: const Key('break-end-field'),
                  controller: _breakEndController,
                  decoration: const InputDecoration(labelText: 'Mola Bitiş'),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          OutlinedButton(
            key: const Key('add-break-button'),
            onPressed: _addBreak,
            child: const Text('Mola Ekle'),
          ),
        ],
      ),
    );
  }
}
