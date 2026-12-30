import 'package:barber_platform_mobile/core/demo/demo_data_store.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

enum LocationSource { gps, manualPin, manualAddress }

class ShopLocationDraft {
  ShopLocationDraft({
    required this.addressLine,
    required this.city,
    required this.district,
    required this.source,
    this.latitude,
    this.longitude,
  });

  final String addressLine;
  final String city;
  final String district;
  final LocationSource source;
  final double? latitude;
  final double? longitude;
}

class ShopManagementScreen extends StatefulWidget {
  const ShopManagementScreen({
    super.key,
    this.gpsPermissionGranted = false,
    this.onSaveLocation,
    this.onCreateStaffInvite,
    this.shopId = 'demo-shop-1',
    this.apiClient,
    this.isDemoMode = true,
  });

  final bool gpsPermissionGranted;
  final ValueChanged<ShopLocationDraft>? onSaveLocation;
  final ValueChanged<String>? onCreateStaffInvite;
  final String shopId;
  final ApiClient? apiClient;
  final bool isDemoMode;

  @override
  State<ShopManagementScreen> createState() => _ShopManagementScreenState();
}

class _ShopManagementScreenState extends State<ShopManagementScreen> {
  final _addressController = TextEditingController();
  final _cityController = TextEditingController();
  final _districtController = TextEditingController();
  final _latController = TextEditingController();
  final _lonController = TextEditingController();
  late LocationSource _locationSource;
  String _selectedInviteRole = 'staff';
  bool _savingLocation = false;
  bool _creatingInvite = false;
  ShopLocationDraft? _savedLocation;
  final List<Map<String, String>> _invitations = [];

  @override
  void initState() {
    super.initState();
    _locationSource = widget.gpsPermissionGranted
        ? LocationSource.gps
        : LocationSource.manualAddress;
    if (widget.isDemoMode) {
      final store = DemoDataStore.instance;
      _addressController.text = store.shopAddressLine;
      _cityController.text = store.shopCity;
      _districtController.text = store.shopDistrict;
      _invitations.addAll(store.staffInvitations);
    }
  }

  @override
  void dispose() {
    _addressController.dispose();
    _cityController.dispose();
    _districtController.dispose();
    _latController.dispose();
    _lonController.dispose();
    super.dispose();
  }

  Future<void> _saveLocation() async {
    final draft = ShopLocationDraft(
      addressLine: _addressController.text.trim(),
      city: _cityController.text.trim(),
      district: _districtController.text.trim(),
      source: _locationSource,
      latitude: double.tryParse(_latController.text.trim()),
      longitude: double.tryParse(_lonController.text.trim()),
    );
    widget.onSaveLocation?.call(draft);

    if (draft.addressLine.isEmpty || draft.city.isEmpty || draft.district.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Lütfen açık adres, il ve ilçe alanlarını doldurun.')),
      );
      return;
    }

    setState(() => _savingLocation = true);
    try {
      if (widget.isDemoMode || widget.apiClient == null) {
        DemoDataStore.instance.updateShopLocation(
          source: _locationSource.name,
          addressLine: draft.addressLine,
          city: draft.city,
          district: draft.district,
        );
      } else {
        await widget.apiClient!.patchJson(
          '/shops/${widget.shopId}',
          body: <String, dynamic>{
            'address_line': draft.addressLine,
            'city': draft.city,
            'district': draft.district,
            if (draft.latitude != null) 'latitude': draft.latitude,
            if (draft.longitude != null) 'longitude': draft.longitude,
          },
        );
      }
      if (!mounted) return;
      setState(() {
        _savedLocation = draft;
        _savingLocation = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Dükkan konumu başarıyla kaydedildi.')),
      );
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _savingLocation = false);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(e.message)),
      );
    }
  }

  Future<void> _createInvite() async {
    widget.onCreateStaffInvite?.call(_selectedInviteRole);
    setState(() => _creatingInvite = true);
    try {
      Map<String, String> invite;
      if (widget.isDemoMode || widget.apiClient == null) {
        invite = DemoDataStore.instance.createStaffInvite(role: _selectedInviteRole);
      } else {
        final json = await widget.apiClient!.postJson(
          '/shops/${widget.shopId}/invitations',
          body: <String, dynamic>{'role': _selectedInviteRole},
        );
        final token = (json['invite_token'] ?? json['token'] ?? '').toString();
        final url = (json['invite_url'] ?? 'https://app.bladeandcrown.tr/davet/$token').toString();
        invite = {
          'token': token,
          'role': _selectedInviteRole,
          'url': url,
          'expires': '72 saat',
        };
      }
      if (!mounted) return;
      setState(() {
        _invitations.insert(0, invite);
        _creatingInvite = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Tek kullanımlık davet linki oluşturuldu.')),
      );
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _creatingInvite = false);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(e.message)),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: const Text('Dükkan ve Personel Yönetimi')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (!widget.gpsPermissionGranted)
            const Card(
              child: Padding(
                padding: EdgeInsets.all(12),
                child: Text(
                  'GPS izni verilmedi. Dükkan adresinizi manuel girebilir veya harita pini ekleyebilirsiniz.',
                ),
              ),
            ),
          const SizedBox(height: 12),
          DropdownButtonFormField<LocationSource>(
            value: _locationSource,
            decoration: const InputDecoration(labelText: 'Konum Kaynağı'),
            items: const [
              DropdownMenuItem(value: LocationSource.gps, child: Text('GPS')),
              DropdownMenuItem(value: LocationSource.manualPin, child: Text('Manuel Pin')),
              DropdownMenuItem(value: LocationSource.manualAddress, child: Text('Manuel Adres')),
            ],
            onChanged: (val) {
              if (val != null) {
                setState(() => _locationSource = val);
              }
            },
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _addressController,
            decoration: const InputDecoration(labelText: 'Açık Adres'),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _cityController,
            decoration: const InputDecoration(labelText: 'İl'),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _districtController,
            decoration: const InputDecoration(labelText: 'İlçe'),
          ),
          if (_locationSource != LocationSource.manualAddress) ...[
            const SizedBox(height: 12),
            TextField(
              controller: _latController,
              decoration: const InputDecoration(labelText: 'Enlem'),
              keyboardType: TextInputType.number,
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _lonController,
              decoration: const InputDecoration(labelText: 'Boylam'),
              keyboardType: TextInputType.number,
            ),
          ],
          const SizedBox(height: 16),
          ElevatedButton.icon(
            onPressed: _savingLocation ? null : _saveLocation,
            icon: const Icon(Icons.location_on_outlined),
            label: Text(_savingLocation ? 'Kaydediliyor...' : 'Konumu Kaydet'),
          ),
          if (_savedLocation != null) ...[
            const SizedBox(height: 12),
            Card(
              child: ListTile(
                leading: const Icon(Icons.check_circle_outline),
                title: Text('${_savedLocation!.district} / ${_savedLocation!.city}'),
                subtitle: Text(_savedLocation!.addressLine),
              ),
            ),
          ],
          const Divider(height: 36),
          Text(
            'Personel Daveti (Tek Kullanımlık ve Süreli)',
            style: theme.textTheme.titleMedium,
          ),
          const SizedBox(height: 12),
          DropdownButtonFormField<String>(
            value: _selectedInviteRole,
            decoration: const InputDecoration(labelText: 'Davet Rolü'),
            items: const [
              DropdownMenuItem(value: 'staff', child: Text('Berber / Kalfa')),
              DropdownMenuItem(value: 'manager', child: Text('Yönetici')),
            ],
            onChanged: (val) {
              if (val != null) {
                setState(() => _selectedInviteRole = val);
              }
            },
          ),
          const SizedBox(height: 12),
          OutlinedButton.icon(
            onPressed: _creatingInvite ? null : _createInvite,
            icon: const Icon(Icons.link),
            label: Text(_creatingInvite ? 'Oluşturuluyor...' : 'Davet Linki Oluştur'),
          ),
          if (_invitations.isNotEmpty) ...[
            const SizedBox(height: 16),
            Text(
              'Oluşturulan Davet Linkleri',
              style: theme.textTheme.titleSmall,
            ),
            const SizedBox(height: 8),
            for (final inv in _invitations)
              Card(
                child: ListTile(
                  leading: const Icon(Icons.person_add_alt_1_outlined),
                  title: Text(
                    inv['role'] == 'manager' ? 'Yönetici Daveti' : 'Berber / Kalfa Daveti',
                  ),
                  subtitle: Text('${inv['url']}\nGeçerlilik: ${inv['expires']}'),
                  isThreeLine: true,
                  trailing: IconButton(
                    tooltip: 'Linki Kopyala',
                    icon: const Icon(Icons.copy),
                    onPressed: () {
                      Clipboard.setData(ClipboardData(text: inv['url'] ?? ''));
                      ScaffoldMessenger.of(context).showSnackBar(
                        const SnackBar(content: Text('Davet linki panoya kopyalandı.')),
                      );
                    },
                  ),
                ),
              ),
          ],
        ],
      ),
    );
  }
}
