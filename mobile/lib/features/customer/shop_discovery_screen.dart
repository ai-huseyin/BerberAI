import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/core/permissions/permission_handler.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:barber_platform_mobile/core/widgets/async_state_view.dart';
import 'package:barber_platform_mobile/features/customer/customer_models.dart';
import 'package:barber_platform_mobile/features/customer/customer_repository.dart';
import 'package:flutter/material.dart';

class ShopDiscoveryScreen extends StatefulWidget {
  const ShopDiscoveryScreen({
    super.key,
    required this.repository,
    required this.onSelectShop,
    this.permissionGateway,
  });

  final CustomerRepository repository;
  final ValueChanged<ShopSummary> onSelectShop;
  final PermissionGateway? permissionGateway;

  @override
  State<ShopDiscoveryScreen> createState() => _ShopDiscoveryScreenState();
}

class _ShopDiscoveryScreenState extends State<ShopDiscoveryScreen> {
  final _cityController = TextEditingController();
  final _districtController = TextEditingController();

  AsyncViewState _viewState = AsyncViewState.loading;
  String? _errorMessage;
  List<ShopSummary> _shops = const [];
  bool _mapMode = false;
  bool _locationDenied = false;
  bool _locationGranted = false;

  @override
  void initState() {
    super.initState();
    _loadShops();
  }

  @override
  void dispose() {
    _cityController.dispose();
    _districtController.dispose();
    super.dispose();
  }

  Future<void> _requestLocation() async {
    final gateway = widget.permissionGateway ??
        DialogPermissionGateway(context: context);
    final outcome = await gateway.request(PermissionType.location);
    if (!mounted) return;
    if (outcome == PermissionOutcome.granted) {
      setState(() {
        _locationGranted = true;
        _locationDenied = false;
      });
      await _loadShops();
    } else {
      setState(() {
        _locationGranted = false;
        _locationDenied = true;
      });
    }
  }

  Future<void> _loadShops() async {
    setState(() {
      _viewState = AsyncViewState.loading;
      _errorMessage = null;
    });
    try {
      final shops = await widget.repository.listPublicShops(
        city: _cityController.text,
        district: _districtController.text,
      );
      if (!mounted) return;
      setState(() {
        _shops = shops;
        _viewState = shops.isEmpty ? AsyncViewState.empty : AsyncViewState.ready;
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _errorMessage = e.message;
        _viewState = e.kind == ApiErrorKind.offline
            ? AsyncViewState.offline
            : AsyncViewState.error;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Berber Keşfet'),
        actions: [
          IconButton(
            key: const Key('toggle-map-view-button'),
            tooltip: _mapMode ? 'Liste Görünümü' : 'Harita Görünümü',
            onPressed: () => setState(() => _mapMode = !_mapMode),
            icon: Icon(_mapMode ? Icons.list : Icons.map_outlined),
          ),
        ],
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(AppSpacing.md),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (_locationDenied)
                  Card(
                    key: const Key('location-denied-banner'),
                    child: Padding(
                      padding: const EdgeInsets.all(AppSpacing.sm + 4),
                      child: Row(
                        children: [
                          const Icon(Icons.location_off_outlined),
                          const SizedBox(width: AppSpacing.sm),
                          Expanded(
                            child: Text(PermissionType.location.deniedFallbackText),
                          ),
                        ],
                      ),
                    ),
                  ),
                Row(
                  children: [
                    Expanded(
                      child: TextField(
                        key: const Key('search-city-field'),
                        controller: _cityController,
                        textInputAction: TextInputAction.next,
                        decoration: const InputDecoration(
                          labelText: 'Şehir',
                          hintText: 'İstanbul',
                        ),
                      ),
                    ),
                    const SizedBox(width: AppSpacing.sm),
                    Expanded(
                      child: TextField(
                        key: const Key('search-district-field'),
                        controller: _districtController,
                        textInputAction: TextInputAction.search,
                        onSubmitted: (_) => _loadShops(),
                        decoration: const InputDecoration(
                          labelText: 'İlçe',
                          hintText: 'Kadıköy',
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: AppSpacing.sm),
                Wrap(
                  spacing: AppSpacing.sm,
                  runSpacing: AppSpacing.sm,
                  children: [
                    ElevatedButton.icon(
                      key: const Key('manual-search-button'),
                      onPressed: _loadShops,
                      icon: const Icon(Icons.search),
                      label: const Text('Ara'),
                    ),
                    OutlinedButton.icon(
                      key: const Key('use-location-button'),
                      onPressed: _requestLocation,
                      icon: Icon(
                        _locationGranted
                            ? Icons.my_location
                            : Icons.location_searching,
                      ),
                      label: Text(
                        _locationGranted ? 'Konum Aktif' : 'Yakınımdakiler',
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),
          Expanded(
            child: AsyncStateView(
              state: _viewState,
              message: _errorMessage ??
                  (_viewState == AsyncViewState.empty
                      ? 'Seçilen bölgede aktif berber bulunamadı.'
                      : null),
              onRetry: _loadShops,
              child: _mapMode ? _buildMapOverview() : _buildList(),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildList() {
    return ListView.separated(
      padding: const EdgeInsets.symmetric(horizontal: AppSpacing.md),
      itemCount: _shops.length,
      separatorBuilder: (_, __) => const SizedBox(height: AppSpacing.sm),
      itemBuilder: (context, index) {
        final shop = _shops[index];
        return Card(
          child: ListTile(
            key: Key('shop-card-${shop.id}'),
            leading: const CircleAvatar(child: Icon(Icons.content_cut)),
            title: Text(shop.name),
            subtitle: Text('${shop.district}, ${shop.city}'),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => widget.onSelectShop(shop),
          ),
        );
      },
    );
  }

  Widget _buildMapOverview() {
    return ListView(
      key: const Key('shop-map-overview'),
      padding: const EdgeInsets.all(AppSpacing.md),
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(AppSpacing.md),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Harita Pin Özeti (${_shops.length} işletme)',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                const SizedBox(height: AppSpacing.sm),
                for (final shop in _shops)
                  ListTile(
                    leading: const Icon(Icons.place_outlined),
                    title: Text(shop.name),
                    subtitle: Text(
                      shop.latitude != null && shop.longitude != null
                          ? '${shop.district}, ${shop.city} • ${shop.latitude!.toStringAsFixed(4)}, ${shop.longitude!.toStringAsFixed(4)}'
                          : '${shop.district}, ${shop.city}',
                    ),
                    trailing: TextButton(
                      onPressed: () => widget.onSelectShop(shop),
                      child: const Text('Seç'),
                    ),
                  ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
