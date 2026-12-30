import 'package:barber_platform_mobile/core/demo/demo_data_store.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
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
    this.shopId = 'demo-shop-1',
    this.apiClient,
    this.isDemoMode = true,
  });

  final ValueChanged<WorkingHourDraft>? onSaveWorkingHour;
  final ValueChanged<BreakDraft>? onAddBreak;
  final String shopId;
  final ApiClient? apiClient;
  final bool isDemoMode;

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
  bool _isSaving = false;
  final _startController = TextEditingController(text: '09:00');
  final _endController = TextEditingController(text: '19:00');
  final _breakStartController = TextEditingController(text: '12:30');
  final _breakEndController = TextEditingController(text: '13:30');
  final _breakLabelController = TextEditingController(text: 'Öğle Molası');

  final Map<int, WorkingHourDraft> _savedHours = {};
  final List<({String id, BreakDraft draft})> _savedBreaks = [];

  @override
  void initState() {
    super.initState();
    if (widget.isDemoMode) {
      final store = DemoDataStore.instance;
      for (final entry in store.workingHoursByDay.entries) {
        final dayIdx = entry.key - 1;
        if (dayIdx >= 0 && dayIdx < 7) {
          _savedHours[dayIdx] = WorkingHourDraft(
            dayOfWeek: dayIdx,
            startTime: entry.value['start'] as String? ?? '09:00',
            endTime: entry.value['end'] as String? ?? '19:00',
            isClosed: !(entry.value['isWorking'] as bool? ?? true),
          );
        }
      }
      for (final brk in store.breaks) {
        _savedBreaks.add((
          id: brk.id,
          draft: BreakDraft(
            dayOfWeek: _selectedDay,
            startTime: brk.startTime,
            endTime: brk.endTime,
            label: brk.title,
          ),
        ));
      }
    }
  }

  @override
  void dispose() {
    _startController.dispose();
    _endController.dispose();
    _breakStartController.dispose();
    _breakEndController.dispose();
    _breakLabelController.dispose();
    super.dispose();
  }

  Future<void> _saveHours() async {
    final draft = WorkingHourDraft(
      dayOfWeek: _selectedDay,
      startTime: _startController.text.trim(),
      endTime: _endController.text.trim(),
      isClosed: _isClosed,
    );
    widget.onSaveWorkingHour?.call(draft);

    setState(() => _isSaving = true);
    try {
      if (widget.isDemoMode || widget.apiClient == null) {
        DemoDataStore.instance.saveWorkingHours(
          _selectedDay + 1,
          !_isClosed,
          draft.startTime,
          draft.endTime,
        );
      } else {
        await widget.apiClient!.postJson(
          '/shops/${widget.shopId}/working-hours',
          body: <String, dynamic>{
            'day_of_week': _selectedDay + 1,
            'start_time': draft.startTime,
            'end_time': draft.endTime,
            'is_closed': draft.isClosed,
          },
        );
      }
      if (!mounted) return;
      setState(() {
        _savedHours[_selectedDay] = draft;
        _isSaving = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('${_dayLabels[_selectedDay]} mesai saatleri kaydedildi.'),
        ),
      );
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _isSaving = false);
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
    }
  }

  Future<void> _addBreak() async {
    final draft = BreakDraft(
      dayOfWeek: _selectedDay,
      startTime: _breakStartController.text.trim(),
      endTime: _breakEndController.text.trim(),
      label: _breakLabelController.text.trim(),
    );
    widget.onAddBreak?.call(draft);

    setState(() => _isSaving = true);
    try {
      String id = 'brk-${DateTime.now().millisecondsSinceEpoch}';
      if (widget.isDemoMode || widget.apiClient == null) {
        DemoDataStore.instance.addBreak(
          draft.label.isEmpty ? 'Mola' : draft.label,
          draft.startTime,
          draft.endTime,
          false,
        );
        id = DemoDataStore.instance.breaks.first.id;
      } else {
        await widget.apiClient!.postJson(
          '/shops/${widget.shopId}/breaks',
          body: <String, dynamic>{
            'day_of_week': _selectedDay + 1,
            'start_time': draft.startTime,
            'end_time': draft.endTime,
            'label': draft.label,
          },
        );
      }
      if (!mounted) return;
      setState(() {
        _savedBreaks.insert(0, (id: id, draft: draft));
        _isSaving = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Mola başarıyla eklendi.')),
      );
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _isSaving = false);
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
    }
  }

  void _removeBreak(String id) {
    if (widget.isDemoMode || widget.apiClient == null) {
      DemoDataStore.instance.removeBreak(id);
    }
    setState(() {
      _savedBreaks.removeWhere((b) => b.id == id);
    });
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Mola kaldırıldı.')),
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
            value: _selectedDay,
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
                setState(() {
                  _selectedDay = val;
                  final existing = _savedHours[val];
                  if (existing != null) {
                    _isClosed = existing.isClosed;
                    _startController.text = existing.startTime;
                    _endController.text = existing.endTime;
                  }
                });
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
            onPressed: _isSaving ? null : _saveHours,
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
            onPressed: _isSaving ? null : _addBreak,
            child: const Text('Mola Ekle'),
          ),
          if (_savedHours.isNotEmpty) ...[
            const Divider(height: 32),
            Text(
              'Kayıtlı Mesai Saatleri',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const SizedBox(height: 8),
            for (final entry in _savedHours.entries)
              Card(
                child: ListTile(
                  leading: const Icon(Icons.schedule),
                  title: Text(_dayLabels[entry.key]),
                  subtitle: Text(
                    entry.value.isClosed
                        ? 'Kapalı'
                        : '${entry.value.startTime} - ${entry.value.endTime}',
                  ),
                ),
              ),
          ],
          if (_savedBreaks.isNotEmpty) ...[
            const SizedBox(height: 16),
            Text(
              'Kayıtlı Molalar (${_savedBreaks.length})',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const SizedBox(height: 8),
            for (final brk in _savedBreaks)
              Card(
                child: ListTile(
                  leading: const Icon(Icons.coffee_outlined),
                  title: Text(brk.draft.label.isEmpty ? 'Mola' : brk.draft.label),
                  subtitle: Text(
                    '${_dayLabels[brk.draft.dayOfWeek]} • ${brk.draft.startTime} - ${brk.draft.endTime}',
                  ),
                  trailing: IconButton(
                    tooltip: 'Molayı Sil',
                    icon: const Icon(Icons.delete_outline),
                    onPressed: () => _removeBreak(brk.id),
                  ),
                ),
              ),
          ],
        ],
      ),
    );
  }
}
