import 'package:flutter/material.dart';

enum ServiceCategoryOption {
  hair('Saç', 'hair'),
  beard('Sakal', 'beard'),
  wash('Yıkama', 'wash'),
  blowdry('Fön', 'blowdry'),
  wax('Ağda', 'wax'),
  skincare('Cilt Bakımı', 'skincare'),
  coloring('Boya', 'coloring'),
  general('Genel', 'general');

  const ServiceCategoryOption(this.label, this.apiValue);
  final String label;
  final String apiValue;
}

class ServiceDraft {
  ServiceDraft({
    required this.name,
    required this.category,
    required this.durationMinutes,
    required this.bufferMinutes,
    required this.priceAmount,
    required this.currency,
    this.isActive = true,
    this.description,
  });

  final String name;
  final ServiceCategoryOption category;
  final int durationMinutes;
  final int bufferMinutes;
  final String priceAmount;
  final String currency;
  final bool isActive;
  final String? description;
}

class ServiceCatalogScreen extends StatefulWidget {
  const ServiceCatalogScreen({
    super.key,
    this.onSaveService,
  });

  final ValueChanged<ServiceDraft>? onSaveService;

  @override
  State<ServiceCatalogScreen> createState() => _ServiceCatalogScreenState();
}

class _ServiceCatalogScreenState extends State<ServiceCatalogScreen> {
  final _nameController = TextEditingController();
  final _durationController = TextEditingController(text: '30');
  final _bufferController = TextEditingController(text: '5');
  final _priceController = TextEditingController(text: '250.00');
  final _descController = TextEditingController();

  ServiceCategoryOption _selectedCategory = ServiceCategoryOption.hair;
  bool _isActive = true;

  @override
  void dispose() {
    _nameController.dispose();
    _durationController.dispose();
    _bufferController.dispose();
    _priceController.dispose();
    _descController.dispose();
    super.dispose();
  }

  void _save() {
    final draft = ServiceDraft(
      name: _nameController.text.trim(),
      category: _selectedCategory,
      durationMinutes: int.tryParse(_durationController.text.trim()) ?? 30,
      bufferMinutes: int.tryParse(_bufferController.text.trim()) ?? 5,
      priceAmount: _priceController.text.trim(),
      currency: 'TRY',
      isActive: _isActive,
      description: _descController.text.trim().isEmpty
          ? null
          : _descController.text.trim(),
    );
    widget.onSaveService?.call(draft);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Hizmet Kataloğu')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          DropdownButtonFormField<ServiceCategoryOption>(
            key: const Key('service-category-dropdown'),
            initialValue: _selectedCategory,
            decoration: const InputDecoration(labelText: 'Kategori'),
            items: ServiceCategoryOption.values
                .map(
                  (c) => DropdownMenuItem(value: c, child: Text(c.label)),
                )
                .toList(),
            onChanged: (val) {
              if (val != null) {
                setState(() => _selectedCategory = val);
              }
            },
          ),
          const SizedBox(height: 12),
          TextField(
            key: const Key('service-name-field'),
            controller: _nameController,
            decoration: const InputDecoration(labelText: 'Hizmet Adı'),
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: TextField(
                  key: const Key('service-duration-field'),
                  controller: _durationController,
                  keyboardType: TextInputType.number,
                  decoration: const InputDecoration(labelText: 'Süre (dk)'),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: TextField(
                  key: const Key('service-buffer-field'),
                  controller: _bufferController,
                  keyboardType: TextInputType.number,
                  decoration: const InputDecoration(labelText: 'Buffer (dk)'),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          TextField(
            key: const Key('service-price-field'),
            controller: _priceController,
            keyboardType: TextInputType.number,
            decoration: const InputDecoration(labelText: 'Fiyat (TRY)'),
          ),
          const SizedBox(height: 12),
          TextField(
            key: const Key('service-desc-field'),
            controller: _descController,
            decoration: const InputDecoration(labelText: 'Açıklama'),
          ),
          SwitchListTile(
            key: const Key('service-active-switch'),
            title: const Text('Aktif Hizmet'),
            value: _isActive,
            onChanged: (v) => setState(() => _isActive = v),
          ),
          const SizedBox(height: 16),
          ElevatedButton(
            key: const Key('save-service-button'),
            onPressed: _save,
            child: const Text('Hizmeti Kaydet'),
          ),
        ],
      ),
    );
  }
}
