import 'package:barber_platform_mobile/core/demo/demo_data_store.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/features/customer/customer_models.dart';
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
    this.shopId = 'demo-shop-1',
    this.apiClient,
    this.isDemoMode = true,
  });

  final ValueChanged<ServiceDraft>? onSaveService;
  final String shopId;
  final ApiClient? apiClient;
  final bool isDemoMode;

  @override
  State<ServiceCatalogScreen> createState() => _ServiceCatalogScreenState();
}

class _ServiceCatalogScreenState extends State<ServiceCatalogScreen> {
  final _nameController = TextEditingController();
  final _durationController = TextEditingController(text: '30');
  final _bufferController = TextEditingController(text: '5');
  final _priceController = TextEditingController(text: '250');
  final _descController = TextEditingController();

  ServiceCategoryOption _selectedCategory = ServiceCategoryOption.hair;
  bool _isActive = true;
  bool _isSaving = false;
  String? _editingServiceId;
  List<ServiceItem> _services = const [];

  @override
  void initState() {
    super.initState();
    _loadServices();
  }

  Future<void> _loadServices() async {
    if (widget.isDemoMode || widget.apiClient == null) {
      setState(() {
        _services = DemoDataStore.instance.listServices(widget.shopId);
      });
      return;
    }
    try {
      final list = await widget.apiClient!.getJsonList('/shops/${widget.shopId}/services');
      if (!mounted) return;
      setState(() {
        _services = list
            .map((e) => ServiceItem.fromJson(e as Map<String, dynamic>))
            .toList();
      });
    } on ApiException {
      // Keep existing list on load error
    }
  }

  @override
  void dispose() {
    _nameController.dispose();
    _durationController.dispose();
    _bufferController.dispose();
    _priceController.dispose();
    _descController.dispose();
    super.dispose();
  }

  Future<void> _save() async {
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

    if (draft.name.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Lütfen hizmet adını girin.')),
      );
      return;
    }

    setState(() => _isSaving = true);
    try {
      if (widget.isDemoMode || widget.apiClient == null) {
        DemoDataStore.instance.upsertService(
          shopId: widget.shopId,
          id: _editingServiceId,
          name: draft.name,
          category: draft.category.apiValue,
          durationMinutes: draft.durationMinutes,
          bufferMinutes: draft.bufferMinutes,
          priceAmount: draft.priceAmount,
        );
      } else {
        final body = <String, dynamic>{
          'name': draft.name,
          'category': draft.category.apiValue,
          'duration_minutes': draft.durationMinutes,
          'buffer_minutes': draft.bufferMinutes,
          'price_amount': draft.priceAmount,
          'currency': draft.currency,
          'is_active': draft.isActive,
          if (draft.description != null) 'description': draft.description,
        };
        if (_editingServiceId != null) {
          await widget.apiClient!.patchJson(
            '/shops/${widget.shopId}/services/$_editingServiceId',
            body: body,
          );
        } else {
          await widget.apiClient!.postJson(
            '/shops/${widget.shopId}/services',
            body: body,
          );
        }
      }
      if (!mounted) return;
      _editingServiceId = null;
      _nameController.clear();
      _descController.clear();
      setState(() => _isSaving = false);
      await _loadServices();
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Hizmet başarıyla kaydedildi.')),
      );
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _isSaving = false);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(e.message)),
      );
    }
  }

  void _startEdit(ServiceItem item) {
    setState(() {
      _editingServiceId = item.id;
      _nameController.text = item.name;
      _durationController.text = item.durationMinutes.toString();
      _bufferController.text = item.bufferMinutes.toString();
      _priceController.text = item.priceAmount;
      _isActive = item.isActive;
      _selectedCategory = ServiceCategoryOption.values.firstWhere(
        (c) => c.apiValue == item.category,
        orElse: () => ServiceCategoryOption.general,
      );
    });
  }

  Future<void> _deleteService(ServiceItem item) async {
    if (widget.isDemoMode || widget.apiClient == null) {
      DemoDataStore.instance.deleteService(widget.shopId, item.id);
      await _loadServices();
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('${item.name} silindi.')),
      );
      return;
    }
    try {
      await widget.apiClient!.patchJson(
        '/shops/${widget.shopId}/services/${item.id}',
        body: <String, dynamic>{'is_active': false},
      );
      await _loadServices();
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('${item.name} pasife alındı.')),
      );
    } on ApiException catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
    }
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
            value: _selectedCategory,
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
                  decoration: const InputDecoration(labelText: 'Tampon Süre (dk)'),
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
            onPressed: _isSaving ? null : _save,
            child: Text(_editingServiceId != null ? 'Hizmeti Güncelle' : 'Hizmeti Kaydet'),
          ),
          if (_services.isNotEmpty) ...[
            const Divider(height: 32),
            Text(
              'Kayıtlı Hizmetler (${_services.length})',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const SizedBox(height: 8),
            for (final srv in _services)
              Card(
                child: ListTile(
                  title: Text(srv.name),
                  subtitle: Text(
                    '${srv.durationMinutes} dk (+${srv.bufferMinutes} dk tampon) • ${srv.priceAmount} ${srv.currency}',
                  ),
                  trailing: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      IconButton(
                        tooltip: 'Düzenle',
                        icon: const Icon(Icons.edit_outlined),
                        onPressed: () => _startEdit(srv),
                      ),
                      IconButton(
                        tooltip: 'Sil',
                        icon: const Icon(Icons.delete_outline),
                        onPressed: () => _deleteService(srv),
                      ),
                    ],
                  ),
                ),
              ),
          ],
        ],
      ),
    );
  }
}
