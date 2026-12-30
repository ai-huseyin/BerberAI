import 'dart:convert';

import 'package:barber_platform_mobile/core/demo/demo_data_store.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/core/permissions/permission_handler.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:barber_platform_mobile/core/widgets/async_state_view.dart';
import 'package:barber_platform_mobile/features/customer/customer_models.dart';
import 'package:barber_platform_mobile/features/customer/customer_repository.dart';
import 'package:flutter/material.dart';

class _DemoShopMeta {
  const _DemoShopMeta({
    required this.rating,
    required this.reviewCount,
    required this.priceTag,
    required this.freeSlots,
    required this.specialty,
  });

  final double rating;
  final int reviewCount;
  final String priceTag;
  final List<String> freeSlots;
  final String specialty;
}

class ShopDiscoveryScreen extends StatefulWidget {
  const ShopDiscoveryScreen({
    super.key,
    required this.repository,
    required this.onSelectShop,
    this.permissionGateway,
    this.isDemoMode = false,
    this.onOpenStyleAssistant,
  });

  final CustomerRepository repository;
  final ValueChanged<ShopSummary> onSelectShop;
  final PermissionGateway? permissionGateway;
  final bool isDemoMode;
  final VoidCallback? onOpenStyleAssistant;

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

  static const List<ShopSummary> _demoShops = [
    ShopSummary(
      id: 'demo-shop-1',
      name: 'Moda Blade Studio',
      slug: 'moda-blade-studio',
      city: 'İstanbul',
      district: 'Kadıköy',
      timezone: 'Europe/Istanbul',
      latitude: 40.9829,
      longitude: 29.0287,
      distanceMeters: 420,
    ),
    ShopSummary(
      id: 'demo-shop-2',
      name: "Nişantaşı Gentleman's Club",
      slug: 'nisantasi-gentlemans-club',
      city: 'İstanbul',
      district: 'Şişli',
      timezone: 'Europe/Istanbul',
      latitude: 41.0512,
      longitude: 28.9942,
      distanceMeters: 1250,
    ),
    ShopSummary(
      id: 'demo-shop-3',
      name: 'Karaköy Fade Lab',
      slug: 'karakoy-fade-lab',
      city: 'İstanbul',
      district: 'Beyoğlu',
      timezone: 'Europe/Istanbul',
      latitude: 41.0226,
      longitude: 28.9765,
      distanceMeters: 1850,
    ),
    ShopSummary(
      id: 'demo-shop-4',
      name: 'Bağdat Caddesi Makas',
      slug: 'bagdat-caddesi-makas',
      city: 'İstanbul',
      district: 'Kadıköy',
      timezone: 'Europe/Istanbul',
      latitude: 40.9634,
      longitude: 29.0641,
      distanceMeters: 2400,
    ),
  ];

  static const Map<String, _DemoShopMeta> _demoMetaById = {
    'demo-shop-1': _DemoShopMeta(
      rating: 4.9,
      reviewCount: 214,
      priceTag: '₺450+',
      freeSlots: ['14:00', '14:45', '16:15', '17:30'],
      specialty: 'Skin Fade • Sakal Tasarımı',
    ),
    'demo-shop-2': _DemoShopMeta(
      rating: 4.8,
      reviewCount: 168,
      priceTag: '₺600+',
      freeSlots: ['13:30', '15:00', '18:00'],
      specialty: 'Klasik Makas • Sıcak Havlu',
    ),
    'demo-shop-3': _DemoShopMeta(
      rating: 4.9,
      reviewCount: 95,
      priceTag: '₺400+',
      freeSlots: ['14:15', '15:45', '17:00'],
      specialty: 'Textured Crop • Taper Fade',
    ),
    'demo-shop-4': _DemoShopMeta(
      rating: 4.7,
      reviewCount: 142,
      priceTag: '₺420+',
      freeSlots: ['16:00', '17:15', '19:00'],
      specialty: 'Saç & Bakım Paketi',
    ),
  };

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
    if (widget.isDemoMode) {
      final cityFilter = _cityController.text.trim().toLowerCase();
      final districtFilter = _districtController.text.trim().toLowerCase();
      final filtered = _demoShops.where((shop) {
        final cityOk = cityFilter.isEmpty ||
            shop.city.toLowerCase().contains(cityFilter);
        final districtOk = districtFilter.isEmpty ||
            shop.district.toLowerCase().contains(districtFilter);
        return cityOk && districtOk;
      }).toList();
      setState(() {
        _shops = filtered;
        _errorMessage = null;
        _viewState = filtered.isEmpty ? AsyncViewState.empty : AsyncViewState.ready;
      });
      return;
    }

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

  _DemoShopMeta _metaForShop(ShopSummary shop, int index) {
    final existing = _demoMetaById[shop.id];
    if (existing != null) return existing;
    const fallbackSlots = [
      ['14:00', '15:30', '17:00'],
      ['13:45', '16:15', '18:30'],
      ['15:00', '16:45', '19:15'],
    ];
    return _DemoShopMeta(
      rating: 4.8,
      reviewCount: 64 + (index * 19),
      priceTag: '₺350+',
      freeSlots: fallbackSlots[index % fallbackSlots.length],
      specialty: 'Saç & Sakal Tasarımı',
    );
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final colors = theme.colorScheme;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Yakınımdaki Berberler'),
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
            padding: const EdgeInsets.fromLTRB(
              AppSpacing.md,
              AppSpacing.xs,
              AppSpacing.md,
              AppSpacing.sm,
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (widget.onOpenStyleAssistant != null) ...[
                  InkWell(
                    onTap: widget.onOpenStyleAssistant,
                    borderRadius: BorderRadius.circular(AppRadius.lg),
                    child: Container(
                      padding: const EdgeInsets.all(AppSpacing.md),
                      decoration: BoxDecoration(
                        gradient: LinearGradient(
                          colors: [
                            colors.primary.withValues(alpha: 0.22),
                            AppColors.darkSurfaceElevated,
                          ],
                          begin: Alignment.topLeft,
                          end: Alignment.bottomRight,
                        ),
                        borderRadius: BorderRadius.circular(AppRadius.lg),
                        border: Border.all(
                          color: colors.primary.withValues(alpha: 0.45),
                        ),
                      ),
                      child: Row(
                        children: [
                          Container(
                            padding: const EdgeInsets.all(10),
                            decoration: BoxDecoration(
                              color: colors.primary.withValues(alpha: 0.2),
                              borderRadius: BorderRadius.circular(AppRadius.md),
                            ),
                            child: Icon(
                              Icons.auto_awesome,
                              color: colors.primary,
                            ),
                          ),
                          const SizedBox(width: AppSpacing.md),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  'Akıllı Stil Asistanı',
                                  style: theme.textTheme.titleMedium?.copyWith(
                                    fontWeight: FontWeight.w700,
                                  ),
                                ),
                                const SizedBox(height: 2),
                                Text(
                                  'Yüz şekline göre kesim önerisi al ve berbere aktar',
                                  style: theme.textTheme.bodySmall?.copyWith(
                                    color: AppColors.darkTextSecondary,
                                  ),
                                ),
                              ],
                            ),
                          ),
                          Icon(
                            Icons.arrow_forward_ios_rounded,
                            size: 16,
                            color: colors.primary,
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(height: AppSpacing.sm + 4),
                ],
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
                          prefixIcon: Icon(Icons.location_city_outlined),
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
                          prefixIcon: Icon(Icons.place_outlined),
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
    final theme = Theme.of(context);
    final colors = theme.colorScheme;

    return ListView.separated(
      padding: const EdgeInsets.fromLTRB(
        AppSpacing.md,
        AppSpacing.xs,
        AppSpacing.md,
        AppSpacing.lg,
      ),
      itemCount: _shops.length,
      separatorBuilder: (_, __) => const SizedBox(height: AppSpacing.sm + 4),
      itemBuilder: (context, index) {
        final shop = _shops[index];
        final meta = _metaForShop(shop, index);
        final distanceLabel = shop.distanceMeters != null
            ? (shop.distanceMeters! >= 1000
                ? '${(shop.distanceMeters! / 1000).toStringAsFixed(1)} km'
                : '${shop.distanceMeters!.round()} m')
            : null;

        return Card(
          child: InkWell(
            key: Key('shop-card-${shop.id}'),
            borderRadius: BorderRadius.circular(AppRadius.lg),
            onTap: () => widget.onSelectShop(shop),
            child: Padding(
              padding: const EdgeInsets.all(AppSpacing.md),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  if (DemoDataStore.instance.getCoverPhoto(shop.id) != null) ...[
                    ClipRRect(
                      borderRadius: BorderRadius.circular(AppRadius.md),
                      child: Image.memory(
                        base64Decode(
                          DemoDataStore.instance
                              .getCoverPhoto(shop.id)!
                              .split(',')
                              .last,
                        ),
                        height: 120,
                        width: double.infinity,
                        fit: BoxFit.cover,
                      ),
                    ),
                    const SizedBox(height: AppSpacing.sm),
                  ],
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Container(
                        width: 52,
                        height: 52,
                        decoration: BoxDecoration(
                          color: colors.primary.withValues(alpha: 0.14),
                          borderRadius: BorderRadius.circular(AppRadius.md),
                          border: Border.all(
                            color: colors.primary.withValues(alpha: 0.4),
                          ),
                        ),
                        child: Icon(
                          Icons.content_cut_rounded,
                          color: colors.primary,
                          size: 26,
                        ),
                      ),
                      const SizedBox(width: AppSpacing.md),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              children: [
                                Expanded(
                                  child: Text(
                                    shop.name,
                                    style: theme.textTheme.titleMedium?.copyWith(
                                      fontWeight: FontWeight.w700,
                                    ),
                                  ),
                                ),
                                Container(
                                  padding: const EdgeInsets.symmetric(
                                    horizontal: 8,
                                    vertical: 3,
                                  ),
                                  decoration: BoxDecoration(
                                    color: colors.primary.withValues(alpha: 0.16),
                                    borderRadius:
                                        BorderRadius.circular(AppRadius.pill),
                                  ),
                                  child: Row(
                                    mainAxisSize: MainAxisSize.min,
                                    children: [
                                      Icon(
                                        Icons.star_rounded,
                                        size: 15,
                                        color: colors.primary,
                                      ),
                                      const SizedBox(width: 3),
                                      Text(
                                        '${meta.rating} (${meta.reviewCount})',
                                        style: theme.textTheme.labelSmall
                                            ?.copyWith(
                                          color: colors.primary,
                                          fontWeight: FontWeight.w700,
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: 4),
                            Text(
                              '${shop.district}, ${shop.city}'
                              '${distanceLabel != null ? ' • $distanceLabel' : ''}'
                              ' • ${meta.priceTag}',
                              style: theme.textTheme.bodySmall?.copyWith(
                                color: AppColors.darkTextSecondary,
                              ),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              meta.specialty,
                              style: theme.textTheme.bodySmall?.copyWith(
                                color: AppColors.darkTextSecondary,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: AppSpacing.sm + 4),
                  Row(
                    children: [
                      const Icon(
                        Icons.schedule,
                        size: 14,
                        color: AppColors.statusAvailable,
                      ),
                      const SizedBox(width: 6),
                      Text(
                        'Boş Saatler:',
                        style: theme.textTheme.labelSmall?.copyWith(
                          color: AppColors.statusAvailable,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      const SizedBox(width: AppSpacing.sm),
                      Expanded(
                        child: SingleChildScrollView(
                          scrollDirection: Axis.horizontal,
                          child: Row(
                            children: [
                              for (final slot in meta.freeSlots) ...[
                                Container(
                                  margin: const EdgeInsets.only(right: 6),
                                  padding: const EdgeInsets.symmetric(
                                    horizontal: 10,
                                    vertical: 4,
                                  ),
                                  decoration: BoxDecoration(
                                    color: AppColors.statusAvailable
                                        .withValues(alpha: 0.14),
                                    borderRadius:
                                        BorderRadius.circular(AppRadius.sm),
                                    border: Border.all(
                                      color: AppColors.statusAvailable
                                          .withValues(alpha: 0.4),
                                    ),
                                  ),
                                  child: Text(
                                    slot,
                                    style: theme.textTheme.labelSmall?.copyWith(
                                      color: AppColors.statusAvailable,
                                      fontWeight: FontWeight.w700,
                                    ),
                                  ),
                                ),
                              ],
                            ],
                          ),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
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
