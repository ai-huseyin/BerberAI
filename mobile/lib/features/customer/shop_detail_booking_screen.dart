import 'dart:convert';

import 'package:barber_platform_mobile/core/demo/demo_data_store.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:barber_platform_mobile/core/widgets/async_state_view.dart';
import 'package:barber_platform_mobile/core/widgets/status_badge.dart';
import 'package:barber_platform_mobile/features/customer/customer_models.dart';
import 'package:barber_platform_mobile/features/customer/customer_repository.dart';
import 'package:barber_platform_mobile/features/reviews/review_models.dart';
import 'package:barber_platform_mobile/features/reviews/review_repository.dart';
import 'package:barber_platform_mobile/features/reviews/write_review_screen.dart';
import 'package:barber_platform_mobile/features/style_assistant/style_assistant_models.dart';
import 'package:flutter/material.dart';

class ShopDetailBookingScreen extends StatefulWidget {
  const ShopDetailBookingScreen({
    super.key,
    required this.shopId,
    required this.repository,
    required this.onBookingCreated,
    this.reviewRepository,
    this.initialDate,
    this.initialHairModel,
  });

  final String shopId;
  final CustomerRepository repository;
  final ValueChanged<BookingRecord> onBookingCreated;
  final ReviewRepository? reviewRepository;
  final DateTime? initialDate;
  final HairModelBookingDraft? initialHairModel;

  @override
  State<ShopDetailBookingScreen> createState() =>
      _ShopDetailBookingScreenState();
}

class _ShopDetailBookingScreenState extends State<ShopDetailBookingScreen> {
  AsyncViewState _pageState = AsyncViewState.loading;
  String? _pageError;

  ShopDetail? _shop;
  List<ServiceItem> _services = const [];
  final Set<String> _selectedServiceIds = <String>{};
  String? _selectedStaffId;
  late DateTime _selectedDate;

  AsyncViewState _slotsState = AsyncViewState.empty;
  String? _slotsError;
  ShopSlotsAvailability? _availability;
  AvailabilitySlot? _selectedSlot;

  bool _isSubmitting = false;
  String? _submitError;
  HairModelBookingDraft? _selectedHairModel;
  late final TextEditingController _hairStyleNameController;
  late final TextEditingController _hairStyleNotesController;
  String _paymentMethod = 'in_shop';
  final _cardHolderController = TextEditingController();
  final _cardNumberController = TextEditingController();
  final _cardExpiryController = TextEditingController();
  final _cardCvvController = TextEditingController();
  List<PublicReviewItem> _reviews = const [];

  @override
  void initState() {
    super.initState();
    _selectedDate = widget.initialDate ?? DateTime.now();
    _selectedHairModel = widget.initialHairModel;
    _hairStyleNameController =
        TextEditingController(text: _selectedHairModel?.styleName ?? '');
    _hairStyleNotesController =
        TextEditingController(text: _selectedHairModel?.notes ?? '');
    _loadInitial();
  }

  @override
  void dispose() {
    _hairStyleNameController.dispose();
    _hairStyleNotesController.dispose();
    _cardHolderController.dispose();
    _cardNumberController.dispose();
    _cardExpiryController.dispose();
    _cardCvvController.dispose();
    super.dispose();
  }

  String get _dateIso {
    String two(int n) => n.toString().padLeft(2, '0');
    return '${_selectedDate.year}-${two(_selectedDate.month)}-${two(_selectedDate.day)}';
  }

  Future<void> _loadInitial() async {
    setState(() {
      _pageState = AsyncViewState.loading;
      _pageError = null;
    });
    try {
      final shop = await widget.repository.getShopDetail(widget.shopId);
      final services = await widget.repository.listShopServices(widget.shopId);
      List<PublicReviewItem> reviews = const [];
      if (widget.reviewRepository != null) {
        try {
          reviews = await widget.reviewRepository!.listShopReviews(widget.shopId);
        } catch (_) {}
      }
      if (!mounted) return;
      setState(() {
        _shop = shop;
        _services = services;
        _reviews = reviews;
        _pageState = AsyncViewState.ready;
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _pageError = e.message;
        _pageState = e.kind == ApiErrorKind.offline
            ? AsyncViewState.offline
            : AsyncViewState.error;
      });
    }
  }

  Future<void> _loadSlots() async {
    if (_selectedServiceIds.isEmpty) {
      setState(() {
        _availability = null;
        _selectedSlot = null;
        _slotsState = AsyncViewState.validation;
        _slotsError = 'Müsait saatleri görmek için en az bir hizmet seçin.';
      });
      return;
    }

    setState(() {
      _slotsState = AsyncViewState.loading;
      _slotsError = null;
      _selectedSlot = null;
    });
    try {
      final availability = await widget.repository.getAvailableSlots(
        shopId: widget.shopId,
        dateIso: _dateIso,
        serviceIds: _selectedServiceIds.toList(),
        staffProfileId: _selectedStaffId,
      );
      if (!mounted) return;
      setState(() {
        _availability = availability;
        _slotsState = availability.slots.isEmpty
            ? AsyncViewState.empty
            : AsyncViewState.ready;
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _slotsError = e.message;
        _slotsState = e.kind == ApiErrorKind.offline
            ? AsyncViewState.offline
            : AsyncViewState.error;
      });
    }
  }

  Future<void> _submitBooking() async {
    final slot = _selectedSlot;
    if (slot == null || _selectedServiceIds.isEmpty) return;

    setState(() {
      _isSubmitting = true;
      _submitError = null;
    });

    final idempotencyKey =
        'mob-${widget.shopId}-${slot.staffProfileId}-${slot.startAtUtc.millisecondsSinceEpoch}';

    final hairModelPayload = _selectedHairModel != null &&
            _hairStyleNameController.text.trim().isNotEmpty
        ? _selectedHairModel!.copyWith(
            styleName: _hairStyleNameController.text.trim(),
            notes: _hairStyleNotesController.text.trim(),
          )
        : null;

    try {
      final booking = await widget.repository.createBooking(
        shopId: widget.shopId,
        serviceIds: _selectedServiceIds.toList(),
        startAtUtc: slot.startAtUtc,
        staffProfileId: slot.staffProfileId,
        idempotencyKey: idempotencyKey,
        hairModel: hairModelPayload,
        paymentMethod: _paymentMethod,
      );
      if (!mounted) return;
      setState(() => _isSubmitting = false);
      widget.onBookingCreated(booking);
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _isSubmitting = false;
        _submitError = e.message;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(_shop?.name ?? 'Dükkan Detayı')),
      body: AsyncStateView(
        state: _pageState,
        message: _pageError,
        onRetry: _loadInitial,
        child: _shop == null
            ? const SizedBox.shrink()
            : ListView(
                padding: const EdgeInsets.all(AppSpacing.md),
                children: [
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(AppSpacing.md),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          if (DemoDataStore.instance.getCoverPhoto(widget.shopId) != null) ...[
                            ClipRRect(
                              borderRadius: BorderRadius.circular(AppRadius.md),
                              child: Image.memory(
                                base64Decode(
                                  DemoDataStore.instance
                                      .getCoverPhoto(widget.shopId)!
                                      .split(',')
                                      .last,
                                ),
                                height: 170,
                                width: double.infinity,
                                fit: BoxFit.cover,
                              ),
                            ),
                            const SizedBox(height: AppSpacing.md),
                          ],
                          Text(
                            _shop!.name,
                            style: Theme.of(context).textTheme.titleLarge,
                          ),
                          const SizedBox(height: AppSpacing.xs),
                          Text('${_shop!.addressLine} (${_shop!.district}, ${_shop!.city})'),
                          if (_shop!.description != null) ...[
                            const SizedBox(height: AppSpacing.sm),
                            Text(_shop!.description!),
                          ],
                          if (DemoDataStore.instance.getGalleryPhotos(widget.shopId).isNotEmpty) ...[
                            const SizedBox(height: AppSpacing.md),
                            Text(
                              'Salon Galerisi',
                              style: Theme.of(context).textTheme.titleSmall,
                            ),
                            const SizedBox(height: AppSpacing.xs),
                            SizedBox(
                              height: 84,
                              child: ListView.separated(
                                scrollDirection: Axis.horizontal,
                                itemCount: DemoDataStore.instance
                                    .getGalleryPhotos(widget.shopId)
                                    .length,
                                separatorBuilder: (_, __) => const SizedBox(width: 8),
                                itemBuilder: (context, idx) {
                                  final data = DemoDataStore.instance
                                      .getGalleryPhotos(widget.shopId)[idx];
                                  return ClipRRect(
                                    borderRadius: BorderRadius.circular(8),
                                    child: Image.memory(
                                      base64Decode(data.split(',').last),
                                      width: 84,
                                      height: 84,
                                      fit: BoxFit.cover,
                                    ),
                                  );
                                },
                              ),
                            ),
                          ],
                        ],
                      ),
                    ),
                  ),
                  if (_selectedHairModel != null) ...[
                    const SizedBox(height: AppSpacing.md),
                    Card(
                      key: const Key('selected-hair-model-card'),
                      child: Padding(
                        padding: const EdgeInsets.all(AppSpacing.md),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              children: [
                                Expanded(
                                  child: Text(
                                    'Stil Asistanı Referansı (Değiştirilebilir)',
                                    style:
                                        Theme.of(context).textTheme.titleSmall,
                                  ),
                                ),
                                TextButton(
                                  key: const Key('clear-hair-model-button'),
                                  onPressed: () {
                                    setState(() {
                                      _selectedHairModel = null;
                                      _hairStyleNameController.clear();
                                      _hairStyleNotesController.clear();
                                    });
                                  },
                                  child: const Text('Kaldır'),
                                ),
                              ],
                            ),
                            const SizedBox(height: AppSpacing.xs),
                            TextFormField(
                              key: const Key('hair-model-name-field'),
                              controller: _hairStyleNameController,
                              decoration: const InputDecoration(
                                labelText: 'Model Adı',
                              ),
                            ),
                            const SizedBox(height: AppSpacing.sm),
                            TextFormField(
                              key: const Key('hair-model-notes-field'),
                              controller: _hairStyleNotesController,
                              decoration: const InputDecoration(
                                labelText: 'Berbere Not',
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ],
                  const SizedBox(height: AppSpacing.md),
                  Text('1. Hizmet Seçimi', style: Theme.of(context).textTheme.titleMedium),
                  const SizedBox(height: AppSpacing.sm),
                  if (_services.isEmpty)
                    const Text('Bu işletmede aktif hizmet tanımlı değil.')
                  else
                    for (final service in _services)
                      CheckboxListTile(
                        key: Key('service-checkbox-${service.id}'),
                        value: _selectedServiceIds.contains(service.id),
                        title: Text(service.name),
                        subtitle: Text(
                          '${service.durationMinutes} dk • ${service.priceAmount} ${service.currency}',
                        ),
                        onChanged: (checked) {
                          setState(() {
                            if (checked == true) {
                              _selectedServiceIds.add(service.id);
                            } else {
                              _selectedServiceIds.remove(service.id);
                            }
                          });
                          _loadSlots();
                        },
                      ),
                  const SizedBox(height: AppSpacing.md),
                  Text('2. Usta Seçimi', style: Theme.of(context).textTheme.titleMedium),
                  const SizedBox(height: AppSpacing.sm),
                  DropdownButtonFormField<String?>(
                    key: const Key('staff-dropdown'),
                    value: _selectedStaffId,
                    decoration: const InputDecoration(labelText: 'Usta'),
                    items: [
                      const DropdownMenuItem<String?>(
                        value: null,
                        child: Text('Fark Etmez (Müsait İlk Usta)'),
                      ),
                      for (final staff in _shop!.staff)
                        DropdownMenuItem<String?>(
                          value: staff.id,
                          child: Text(staff.displayName),
                        ),
                    ],
                    onChanged: (value) {
                      setState(() => _selectedStaffId = value);
                      if (_selectedServiceIds.isNotEmpty) {
                        _loadSlots();
                      }
                    },
                  ),
                  const SizedBox(height: AppSpacing.md),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(
                        '3. Boş Saatler ($_dateIso)',
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                      OutlinedButton.icon(
                        key: const Key('refresh-slots-button'),
                        onPressed: _loadSlots,
                        icon: const Icon(Icons.refresh),
                        label: const Text('Saatleri Yenile'),
                      ),
                    ],
                  ),
                  if (_availability != null) ...[
                    const SizedBox(height: AppSpacing.sm),
                    Card(
                      key: const Key('server-quote-summary'),
                      child: Padding(
                        padding: const EdgeInsets.all(AppSpacing.sm + 4),
                        child: Text(
                          'Sunucu Hesabı: ${_availability!.totalServiceMinutes} dk • Toplam ${_availability!.subtotal.formatted}',
                          style: Theme.of(context).textTheme.titleSmall,
                        ),
                      ),
                    ),
                  ],
                  const SizedBox(height: AppSpacing.sm),
                  AsyncStateView(
                    state: _slotsState,
                    message: _slotsError ??
                        (_slotsState == AsyncViewState.empty
                            ? 'Seçilen tarih ve hizmetler için boş saat yok.'
                            : null),
                    onRetry: _loadSlots,
                    child: _availability == null
                        ? const SizedBox.shrink()
                        : Wrap(
                            spacing: AppSpacing.sm,
                            runSpacing: AppSpacing.sm,
                            children: [
                              for (final slot in _availability!.slots)
                                ChoiceChip(
                                  key: Key(
                                    'slot-${slot.staffProfileId}-${slot.startAtUtc.millisecondsSinceEpoch}',
                                  ),
                                  selected: _selectedSlot == slot,
                                  label: Row(
                                    mainAxisSize: MainAxisSize.min,
                                    children: [
                                      Text('${slot.localTimeRange} (${slot.staffDisplayName})'),
                                      const SizedBox(width: AppSpacing.xs),
                                      StatusBadge.availableSlot(),
                                    ],
                                  ),
                                  onSelected: (_) => setState(() => _selectedSlot = slot),
                                ),
                            ],
                          ),
                  ),
                  const SizedBox(height: AppSpacing.md),
                  Text('4. Ödeme Yöntemi', style: Theme.of(context).textTheme.titleMedium),
                  const SizedBox(height: AppSpacing.sm),
                  Card(
                    child: Column(
                      children: [
                        RadioListTile<String>(
                          value: 'in_shop',
                          groupValue: _paymentMethod,
                          title: const Text('Dükkanda Nakit / Kart'),
                          subtitle: const Text('Ödemeyi hizmet sonrası işletmede yapın'),
                          onChanged: (v) => setState(() => _paymentMethod = v ?? 'in_shop'),
                        ),
                        RadioListTile<String>(
                          value: 'online_card',
                          groupValue: _paymentMethod,
                          title: const Text('Online Kredi / Banka Kartı'),
                          subtitle: const Text('Güvenli kart formu ile anında ödeyin'),
                          onChanged: (v) => setState(() => _paymentMethod = v ?? 'online_card'),
                        ),
                        RadioListTile<String>(
                          value: 'deposit',
                          groupValue: _paymentMethod,
                          title: const Text('Ön Ödeme / Kapora (%20)'),
                          subtitle: Text(
                            _availability != null
                                ? 'Kapora tutarı: ${((double.tryParse(_availability!.subtotal.amount) ?? 0) * 0.2).toStringAsFixed(0)} TRY'
                                : 'Toplam tutarın %20 kadarı kapora alınır',
                          ),
                          onChanged: (v) => setState(() => _paymentMethod = v ?? 'deposit'),
                        ),
                        if (_paymentMethod == 'online_card' || _paymentMethod == 'deposit')
                          Padding(
                            padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
                            child: Column(
                              children: [
                                TextField(
                                  controller: _cardHolderController,
                                  decoration: const InputDecoration(labelText: 'Kart Üzerindeki İsim'),
                                ),
                                const SizedBox(height: 8),
                                TextField(
                                  controller: _cardNumberController,
                                  keyboardType: TextInputType.number,
                                  decoration: const InputDecoration(
                                    labelText: 'Kart Numarası',
                                    hintText: '4543 •••• •••• 4821',
                                  ),
                                ),
                                const SizedBox(height: 8),
                                Row(
                                  children: [
                                    Expanded(
                                      child: TextField(
                                        controller: _cardExpiryController,
                                        decoration: const InputDecoration(labelText: 'SKT (AA/YY)'),
                                      ),
                                    ),
                                    const SizedBox(width: 12),
                                    Expanded(
                                      child: TextField(
                                        controller: _cardCvvController,
                                        keyboardType: TextInputType.number,
                                        obscureText: true,
                                        decoration: const InputDecoration(labelText: 'CVV'),
                                      ),
                                    ),
                                  ],
                                ),
                              ],
                            ),
                          ),
                      ],
                    ),
                  ),
                  if (_submitError != null) ...[
                    const SizedBox(height: AppSpacing.md),
                    AsyncStateView(
                      state: AsyncViewState.error,
                      message: _submitError,
                      onRetry: _submitBooking,
                      child: const SizedBox.shrink(),
                    ),
                  ],
                  const SizedBox(height: AppSpacing.lg),
                  ElevatedButton(
                    key: const Key('confirm-booking-button'),
                    onPressed: (_selectedSlot == null || _isSubmitting)
                        ? null
                        : _submitBooking,
                    child: Text(
                      _isSubmitting
                          ? 'Randevu Oluşturuluyor...'
                          : 'Randevuyu Onayla',
                    ),
                  ),
                  const Divider(height: 36),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(
                        'Müşteri Yorumları (${_reviews.length})',
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                      if (widget.reviewRepository != null)
                        TextButton.icon(
                          onPressed: () async {
                            await Navigator.of(context).push(
                              MaterialPageRoute<void>(
                                builder: (_) => WriteReviewScreen(
                                  repository: widget.reviewRepository!,
                                  bookingId: 'shop-${widget.shopId}',
                                  shopId: widget.shopId,
                                ),
                              ),
                            );
                            _loadInitial();
                          },
                          icon: const Icon(Icons.rate_review_outlined),
                          label: const Text('Yorum Yap'),
                        ),
                    ],
                  ),
                  if (_reviews.isEmpty)
                    const Padding(
                      padding: EdgeInsets.symmetric(vertical: 12),
                      child: Text('Henüz yorum yapılmamış. İlk yorumu siz yazın!'),
                    )
                  else
                    for (final rev in _reviews)
                      Card(
                        child: ListTile(
                          leading: CircleAvatar(
                            child: Text('${rev.rating}★'),
                          ),
                          title: Text(rev.authorPseudonym),
                          subtitle: Text(
                            rev.commentText ?? 'Puanlama yapıldı.',
                          ),
                        ),
                      ),
                ],
              ),
      ),
    );
  }
}
