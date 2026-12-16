import 'package:flutter/material.dart';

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
  });

  final bool gpsPermissionGranted;
  final ValueChanged<ShopLocationDraft>? onSaveLocation;
  final ValueChanged<String>? onCreateStaffInvite;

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

  @override
  void initState() {
    super.initState();
    _locationSource = widget.gpsPermissionGranted
        ? LocationSource.gps
        : LocationSource.manualAddress;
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

  void _saveLocation() {
    final draft = ShopLocationDraft(
      addressLine: _addressController.text.trim(),
      city: _cityController.text.trim(),
      district: _districtController.text.trim(),
      source: _locationSource,
      latitude: double.tryParse(_latController.text.trim()),
      longitude: double.tryParse(_lonController.text.trim()),
    );
    widget.onSaveLocation?.call(draft);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Shop & Staff Management')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (!widget.gpsPermissionGranted)
            const Card(
              child: Padding(
                padding: EdgeInsets.all(12),
                child: Text(
                  'GPS permission denied. Enter your shop address manually or drop a manual pin.',
                ),
              ),
            ),
          const SizedBox(height: 12),
          DropdownButtonFormField<LocationSource>(
            initialValue: _locationSource,
            decoration: const InputDecoration(labelText: 'Location Source'),
            items: const [
              DropdownMenuItem(value: LocationSource.gps, child: Text('GPS')),
              DropdownMenuItem(value: LocationSource.manualPin, child: Text('Manual Pin')),
              DropdownMenuItem(value: LocationSource.manualAddress, child: Text('Manual Address')),
            ],
            onChanged: (val) {
              if (val != null) {
                setState(() => _locationSource = val);
              }
            },
          ),
          TextField(
            controller: _addressController,
            decoration: const InputDecoration(labelText: 'Address Line'),
          ),
          TextField(
            controller: _cityController,
            decoration: const InputDecoration(labelText: 'City'),
          ),
          TextField(
            controller: _districtController,
            decoration: const InputDecoration(labelText: 'District'),
          ),
          if (_locationSource != LocationSource.manualAddress) ...[
            TextField(
              controller: _latController,
              decoration: const InputDecoration(labelText: 'Latitude'),
              keyboardType: TextInputType.number,
            ),
            TextField(
              controller: _lonController,
              decoration: const InputDecoration(labelText: 'Longitude'),
              keyboardType: TextInputType.number,
            ),
          ],
          const SizedBox(height: 12),
          ElevatedButton(
            onPressed: _saveLocation,
            child: const Text('Save Location'),
          ),
          const Divider(height: 32),
          const Text('Staff Invitation (Single-Use & Time-Limited)'),
          DropdownButtonFormField<String>(
            initialValue: _selectedInviteRole,
            decoration: const InputDecoration(labelText: 'Invite Role'),
            items: const [
              DropdownMenuItem(value: 'staff', child: Text('Barber / Staff')),
              DropdownMenuItem(value: 'manager', child: Text('Manager')),
            ],
            onChanged: (val) {
              if (val != null) {
                setState(() => _selectedInviteRole = val);
              }
            },
          ),
          const SizedBox(height: 12),
          OutlinedButton(
            onPressed: () => widget.onCreateStaffInvite?.call(_selectedInviteRole),
            child: const Text('Generate Invite Link'),
          ),
        ],
      ),
    );
  }
}
