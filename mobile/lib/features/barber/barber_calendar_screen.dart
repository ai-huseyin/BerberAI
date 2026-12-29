import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:barber_platform_mobile/core/widgets/async_state_view.dart';
import 'package:barber_platform_mobile/core/widgets/status_badge.dart';
import 'package:barber_platform_mobile/features/auth/auth_models.dart';
import 'package:barber_platform_mobile/features/barber/barber_repository.dart';
import 'package:barber_platform_mobile/features/customer/customer_models.dart';
import 'package:flutter/material.dart';

class BarberCalendarScreen extends StatefulWidget {
  const BarberCalendarScreen({
    super.key,
    required this.membership,
    required this.repository,
    this.targetDate,
    this.isDemoMode = false,
  });

  final ShopMembershipSummary membership;
  final BarberRepository repository;
  final DateTime? targetDate;
  final bool isDemoMode;

  @override
  State<BarberCalendarScreen> createState() => _BarberCalendarScreenState();
}

class _BarberCalendarScreenState extends State<BarberCalendarScreen> {
  AsyncViewState _state = AsyncViewState.loading;
  String? _errorMessage;
  List<BookingRecord> _bookings = const [];
  List<ShopStaffMember> _staffMembers = const [];
  String? _selectedStaffProfileId;
  late DateTime _day;

  @override
  void initState() {
    super.initState();
    _day = widget.targetDate ?? DateTime.now();
    _loadCalendar();
  }

  List<ShopStaffMember> _buildDemoStaff() {
    return const [
      ShopStaffMember(
        membershipId: 'demo-mem-1',
        userId: 'demo-u-1',
        role: 'owner',
        status: 'active',
        staffProfileId: 'staff-kemal',
        displayName: 'Kemal Usta',
      ),
      ShopStaffMember(
        membershipId: 'demo-mem-2',
        userId: 'demo-u-2',
        role: 'staff',
        status: 'active',
        staffProfileId: 'staff-arda',
        displayName: 'Arda Kalfa',
      ),
      ShopStaffMember(
        membershipId: 'demo-mem-3',
        userId: 'demo-u-3',
        role: 'staff',
        status: 'active',
        staffProfileId: 'staff-mert',
        displayName: 'Mert Kalfa',
      ),
    ];
  }

  List<BookingRecord> _buildDemoBookings() {
    final base = DateTime(_day.year, _day.month, _day.day);
    return [
      BookingRecord(
        id: 'demo-b-1',
        shopId: widget.membership.shopId,
        staffProfileId: 'staff-kemal',
        status: 'completed',
        startAt: base.add(const Duration(hours: 9, minutes: 30)),
        endAt: base.add(const Duration(hours: 10, minutes: 15)),
        shopTimezone: 'Europe/Istanbul',
        totalServiceMinutes: 45,
        subtotal: const MoneyValue(amount: '650.00', currency: 'TRY'),
        staffDisplayNameSnapshot: 'Kemal Usta',
        items: const [
          BookingLineItem(
            id: 'li-1',
            serviceId: 's-1',
            serviceNameSnapshot: 'Saç Kesimi & Sakal Tasarımı',
            durationMinutesSnapshot: 45,
            unitPrice: MoneyValue(amount: '650.00', currency: 'TRY'),
          ),
        ],
      ),
      BookingRecord(
        id: 'demo-b-2',
        shopId: widget.membership.shopId,
        staffProfileId: 'staff-arda',
        status: 'confirmed',
        startAt: base.add(const Duration(hours: 11)),
        endAt: base.add(const Duration(hours: 11, minutes: 40)),
        shopTimezone: 'Europe/Istanbul',
        totalServiceMinutes: 40,
        subtotal: const MoneyValue(amount: '450.00', currency: 'TRY'),
        staffDisplayNameSnapshot: 'Arda Kalfa',
        items: const [
          BookingLineItem(
            id: 'li-2',
            serviceId: 's-2',
            serviceNameSnapshot: 'Skin Fade',
            durationMinutesSnapshot: 40,
            unitPrice: MoneyValue(amount: '450.00', currency: 'TRY'),
          ),
        ],
      ),
      BookingRecord(
        id: 'demo-b-3',
        shopId: widget.membership.shopId,
        staffProfileId: 'staff-kemal',
        status: 'pending_confirmation',
        startAt: base.add(const Duration(hours: 14)),
        endAt: base.add(const Duration(hours: 14, minutes: 45)),
        shopTimezone: 'Europe/Istanbul',
        totalServiceMinutes: 45,
        subtotal: const MoneyValue(amount: '750.00', currency: 'TRY'),
        staffDisplayNameSnapshot: 'Kemal Usta',
        items: const [
          BookingLineItem(
            id: 'li-3',
            serviceId: 's-3',
            serviceNameSnapshot: 'VIP Saç + Sıcak Havlu Bakım',
            durationMinutesSnapshot: 45,
            unitPrice: MoneyValue(amount: '750.00', currency: 'TRY'),
          ),
        ],
      ),
      BookingRecord(
        id: 'demo-b-4',
        shopId: widget.membership.shopId,
        staffProfileId: 'staff-mert',
        status: 'confirmed',
        startAt: base.add(const Duration(hours: 16)),
        endAt: base.add(const Duration(hours: 16, minutes: 35)),
        shopTimezone: 'Europe/Istanbul',
        totalServiceMinutes: 35,
        subtotal: const MoneyValue(amount: '400.00', currency: 'TRY'),
        staffDisplayNameSnapshot: 'Mert Kalfa',
        items: const [
          BookingLineItem(
            id: 'li-4',
            serviceId: 's-4',
            serviceNameSnapshot: 'Textured Crop',
            durationMinutesSnapshot: 35,
            unitPrice: MoneyValue(amount: '400.00', currency: 'TRY'),
          ),
        ],
      ),
    ];
  }

  Future<void> _loadCalendar() async {
    if (widget.isDemoMode) {
      if (_staffMembers.isEmpty) {
        _staffMembers = _buildDemoStaff();
      }
      final allDemo = _bookings.isEmpty ? _buildDemoBookings() : _bookings;
      final filtered = _selectedStaffProfileId == null
          ? allDemo
          : allDemo
              .where((b) => b.staffProfileId == _selectedStaffProfileId)
              .toList();
      setState(() {
        _bookings = filtered;
        _errorMessage = null;
        _state = filtered.isEmpty ? AsyncViewState.empty : AsyncViewState.ready;
      });
      return;
    }

    setState(() {
      _state = AsyncViewState.loading;
      _errorMessage = null;
    });
    final fromAt = DateTime(_day.year, _day.month, _day.day);
    final toAt = fromAt.add(const Duration(days: 1));
    try {
      if (widget.membership.canManageShop && _staffMembers.isEmpty) {
        _staffMembers =
            await widget.repository.listShopMembers(widget.membership.shopId);
      }
      final bookings = await widget.repository.listShopBookings(
        shopId: widget.membership.shopId,
        staffProfileId: _selectedStaffProfileId,
        fromAt: fromAt,
        toAt: toAt,
      );
      if (!mounted) return;
      setState(() {
        _bookings = bookings;
        _state = bookings.isEmpty ? AsyncViewState.empty : AsyncViewState.ready;
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _errorMessage = e.message;
        _state = e.kind == ApiErrorKind.offline
            ? AsyncViewState.offline
            : AsyncViewState.error;
      });
    }
  }

  Future<void> _runDemoStatusUpdate(String bookingId, String nextStatus) async {
    setState(() {
      _bookings = _bookings.map((b) {
        if (b.id != bookingId) return b;
        return BookingRecord(
          id: b.id,
          shopId: b.shopId,
          staffProfileId: b.staffProfileId,
          status: nextStatus,
          startAt: b.startAt,
          endAt: b.endAt,
          shopTimezone: b.shopTimezone,
          totalServiceMinutes: b.totalServiceMinutes,
          subtotal: b.subtotal,
          staffDisplayNameSnapshot: b.staffDisplayNameSnapshot,
          cancellationReason: b.cancellationReason,
          items: b.items,
        );
      }).toList();
    });
  }

  Future<void> _runAction(
    Future<BookingRecord> Function() action, {
    String? demoBookingId,
    String? demoNextStatus,
  }) async {
    if (widget.isDemoMode &&
        demoBookingId != null &&
        demoNextStatus != null) {
      await _runDemoStatusUpdate(demoBookingId, demoNextStatus);
      return;
    }
    try {
      await action();
      await _loadCalendar();
    } on ApiException catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(e.message)),
      );
    }
  }

  String _formatHour(DateTime dt) {
    final local = dt.toLocal();
    final h = local.hour.toString().padLeft(2, '0');
    final m = local.minute.toString().padLeft(2, '0');
    return '$h:$m';
  }

  @override
  Widget build(BuildContext context) {
    final staffWithProfiles =
        _staffMembers.where((m) => m.staffProfileId != null).toList();
    final totalRevenue = _bookings.fold<double>(
      0,
      (sum, b) =>
          sum +
          (b.status == 'cancelled' || b.status == 'rejected'
              ? 0
              : (double.tryParse(b.subtotal.amount) ?? 0)),
    );
    final displayRevenue = widget.isDemoMode && totalRevenue == 0
        ? 4850.0
        : totalRevenue;
    final occupancy = widget.isDemoMode ? '%84' : '${(_bookings.length * 10).clamp(0, 100)}%';

    return Scaffold(
      appBar: AppBar(
        title: Text('${widget.membership.shopName} — Takvim'),
        actions: [
          IconButton(
            key: const Key('refresh-barber-calendar'),
            tooltip: 'Takvimi Yenile',
            onPressed: _loadCalendar,
            icon: const Icon(Icons.refresh),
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
                // Revenue & Occupancy KPI Row
                Row(
                  children: [
                    Expanded(
                      child: _KpiCard(
                        icon: Icons.payments_outlined,
                        label: 'Bugünkü Gelir',
                        value: '₺${displayRevenue.toStringAsFixed(0)}',
                        accent: AppColors.primaryOnDark,
                      ),
                    ),
                    const SizedBox(width: AppSpacing.sm),
                    Expanded(
                      child: _KpiCard(
                        icon: Icons.event_available_outlined,
                        label: 'Randevular',
                        value: '${_bookings.length}',
                        accent: AppColors.statusAvailable,
                      ),
                    ),
                    const SizedBox(width: AppSpacing.sm),
                    Expanded(
                      child: _KpiCard(
                        icon: Icons.trending_up_rounded,
                        label: 'Doluluk',
                        value: occupancy,
                        accent: AppColors.statusBooked,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: AppSpacing.sm + 4),

                // Kalfa / Staff Strip
                if (staffWithProfiles.isNotEmpty) ...[
                  SingleChildScrollView(
                    scrollDirection: Axis.horizontal,
                    child: Row(
                      children: [
                        for (final member in staffWithProfiles)
                          Container(
                            margin: const EdgeInsets.only(right: AppSpacing.sm),
                            padding: const EdgeInsets.symmetric(
                              horizontal: 12,
                              vertical: 6,
                            ),
                            decoration: BoxDecoration(
                              color: AppColors.darkSurface,
                              borderRadius:
                                  BorderRadius.circular(AppRadius.pill),
                              border: Border.all(
                                color: AppColors.primaryOnDark
                                    .withValues(alpha: 0.35),
                              ),
                            ),
                            child: Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                const CircleAvatar(
                                  radius: 10,
                                  backgroundColor: AppColors.primaryOnDark,
                                  child: Icon(
                                    Icons.person,
                                    size: 12,
                                    color: AppColors.darkBackground,
                                  ),
                                ),
                                const SizedBox(width: 6),
                                Text(
                                  member.displayName ?? 'Kalfa',
                                  style: Theme.of(context)
                                      .textTheme
                                      .labelMedium
                                      ?.copyWith(fontWeight: FontWeight.w600),
                                ),
                              ],
                            ),
                          ),
                      ],
                    ),
                  ),
                  const SizedBox(height: AppSpacing.sm + 2),
                ],

                const Wrap(
                  spacing: AppSpacing.sm,
                  runSpacing: AppSpacing.xs,
                  children: [
                    StatusBadge(
                      label: 'Boş (Yeşil)',
                      icon: Icons.event_available,
                      color: AppColors.statusAvailable,
                    ),
                    StatusBadge(
                      label: 'Beklemede',
                      icon: Icons.schedule,
                      color: AppColors.statusPending,
                    ),
                    StatusBadge(
                      label: 'Dolu (Kırmızı)',
                      icon: Icons.event_busy,
                      color: AppColors.statusDanger,
                    ),
                  ],
                ),
                if (widget.membership.canManageShop &&
                    staffWithProfiles.isNotEmpty) ...[
                  const SizedBox(height: AppSpacing.sm + 4),
                  DropdownButtonFormField<String?>(
                    key: const Key('barber-staff-filter'),
                    value: _selectedStaffProfileId,
                    decoration:
                        const InputDecoration(labelText: 'Çalışan Filtresi'),
                    items: [
                      const DropdownMenuItem<String?>(
                        value: null,
                        child: Text('Tüm Çalışanlar'),
                      ),
                      for (final member in staffWithProfiles)
                        DropdownMenuItem<String?>(
                          value: member.staffProfileId,
                          child: Text(member.displayName ?? 'Çalışan'),
                        ),
                    ],
                    onChanged: (val) {
                      setState(() => _selectedStaffProfileId = val);
                      _loadCalendar();
                    },
                  ),
                ],
              ],
            ),
          ),
          Expanded(
            child: AsyncStateView(
              state: _state,
              message: _errorMessage ??
                  (_state == AsyncViewState.empty
                      ? 'Bugün için kayıtlı randevu yok (Tüm slotlar boş).'
                      : null),
              onRetry: _loadCalendar,
              child: ListView(
                padding: const EdgeInsets.fromLTRB(
                  AppSpacing.md,
                  0,
                  AppSpacing.md,
                  AppSpacing.lg,
                ),
                children: [
                  // Red / Green Hourly Timeline Strip
                  _HourlyRedGreenStrip(bookings: _bookings),
                  const SizedBox(height: AppSpacing.md),
                  for (final booking in _bookings) ...[
                    Card(
                      key: Key('barber-booking-card-${booking.id}'),
                      child: Padding(
                        padding: const EdgeInsets.all(AppSpacing.md),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Expanded(
                                  child: Text(
                                    '${_formatHour(booking.startAt)} • ${booking.staffDisplayNameSnapshot ?? 'Berber'} (${booking.totalServiceMinutes} dk)',
                                    style: Theme.of(context)
                                        .textTheme
                                        .titleMedium
                                        ?.copyWith(fontWeight: FontWeight.w700),
                                  ),
                                ),
                                StatusBadge.forBookingStatus(booking.status),
                              ],
                            ),
                            const SizedBox(height: AppSpacing.xs),
                            Text(
                              'Tutar: ${booking.subtotal.formatted}',
                              style: Theme.of(context)
                                  .textTheme
                                  .bodyMedium
                                  ?.copyWith(
                                    color: AppColors.primaryOnDark,
                                    fontWeight: FontWeight.w600,
                                  ),
                            ),
                            if (booking.items.isNotEmpty) ...[
                              const SizedBox(height: AppSpacing.xs),
                              Text(
                                booking.items
                                    .map((i) => i.serviceNameSnapshot)
                                    .join(', '),
                                style: Theme.of(context)
                                    .textTheme
                                    .bodySmall
                                    ?.copyWith(
                                      color: AppColors.darkTextSecondary,
                                    ),
                              ),
                            ],
                            const SizedBox(height: AppSpacing.sm),
                            Wrap(
                              spacing: AppSpacing.sm,
                              runSpacing: AppSpacing.sm,
                              children: [
                                if (booking.status ==
                                    'pending_confirmation') ...[
                                  ElevatedButton.icon(
                                    key: Key('confirm-btn-${booking.id}'),
                                    onPressed: () => _runAction(
                                      () => widget.repository
                                          .confirmBooking(booking.id),
                                      demoBookingId: booking.id,
                                      demoNextStatus: 'confirmed',
                                    ),
                                    icon: const Icon(Icons.check),
                                    label: const Text('Onayla'),
                                  ),
                                  OutlinedButton.icon(
                                    key: Key('reject-btn-${booking.id}'),
                                    onPressed: () => _runAction(
                                      () => widget.repository.rejectBooking(
                                        booking.id,
                                        reason: 'Usta uygun değil',
                                      ),
                                      demoBookingId: booking.id,
                                      demoNextStatus: 'rejected',
                                    ),
                                    icon: const Icon(Icons.close),
                                    label: const Text('Reddet'),
                                  ),
                                ],
                                if (booking.status == 'confirmed') ...[
                                  ElevatedButton.icon(
                                    key: Key('complete-btn-${booking.id}'),
                                    onPressed: () => _runAction(
                                      () => widget.repository
                                          .completeBooking(booking.id),
                                      demoBookingId: booking.id,
                                      demoNextStatus: 'completed',
                                    ),
                                    icon: const Icon(Icons.done_all),
                                    label: const Text('Tamamlandı'),
                                  ),
                                  OutlinedButton.icon(
                                    key: Key('noshow-btn-${booking.id}'),
                                    onPressed: () => _runAction(
                                      () => widget.repository
                                          .markNoShow(booking.id),
                                      demoBookingId: booking.id,
                                      demoNextStatus: 'no_show',
                                    ),
                                    icon: const Icon(Icons.person_off_outlined),
                                    label: const Text('Gelmedi'),
                                  ),
                                ],
                              ],
                            ),
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(height: AppSpacing.sm),
                  ],
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _KpiCard extends StatelessWidget {
  const _KpiCard({
    required this.icon,
    required this.label,
    required this.value,
    required this.accent,
  });

  final IconData icon;
  final String label;
  final String value;
  final Color accent;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(AppSpacing.sm + 4),
      decoration: BoxDecoration(
        color: AppColors.darkSurface,
        borderRadius: BorderRadius.circular(AppRadius.md),
        border: Border.all(color: accent.withValues(alpha: 0.35)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, size: 18, color: accent),
          const SizedBox(height: 6),
          Text(
            value,
            style: Theme.of(context).textTheme.titleMedium?.copyWith(
                  fontWeight: FontWeight.w800,
                ),
          ),
          Text(
            label,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: Theme.of(context).textTheme.labelSmall?.copyWith(
                  color: AppColors.darkTextSecondary,
                ),
          ),
        ],
      ),
    );
  }
}

class _HourlyRedGreenStrip extends StatelessWidget {
  const _HourlyRedGreenStrip({required this.bookings});

  final List<BookingRecord> bookings;

  @override
  Widget build(BuildContext context) {
    final busyHours = bookings
        .where((b) => b.status != 'cancelled' && b.status != 'rejected')
        .map((b) => b.startAt.toLocal().hour)
        .toSet();

    const hours = [9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          'Saatlik Doluluk (Kırmızı: Dolu • Yeşil: Boş)',
          style: Theme.of(context).textTheme.labelMedium?.copyWith(
                color: AppColors.darkTextSecondary,
                fontWeight: FontWeight.w600,
              ),
        ),
        const SizedBox(height: AppSpacing.xs + 2),
        SingleChildScrollView(
          scrollDirection: Axis.horizontal,
          child: Row(
            children: [
              for (final h in hours)
                Container(
                  margin: const EdgeInsets.only(right: 6),
                  padding: const EdgeInsets.symmetric(
                    horizontal: 10,
                    vertical: 8,
                  ),
                  decoration: BoxDecoration(
                    color: (busyHours.contains(h)
                            ? AppColors.statusDanger
                            : AppColors.statusAvailable)
                        .withValues(alpha: 0.16),
                    borderRadius: BorderRadius.circular(AppRadius.sm),
                    border: Border.all(
                      color: (busyHours.contains(h)
                              ? AppColors.statusDanger
                              : AppColors.statusAvailable)
                          .withValues(alpha: 0.5),
                    ),
                  ),
                  child: Column(
                    children: [
                      Text(
                        '${h.toString().padLeft(2, '0')}:00',
                        style: Theme.of(context).textTheme.labelSmall?.copyWith(
                              fontWeight: FontWeight.w700,
                            ),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        busyHours.contains(h) ? 'Dolu' : 'Boş',
                        style: Theme.of(context).textTheme.labelSmall?.copyWith(
                              color: busyHours.contains(h)
                                  ? AppColors.statusDanger
                                  : AppColors.statusAvailable,
                              fontWeight: FontWeight.w700,
                            ),
                      ),
                    ],
                  ),
                ),
            ],
          ),
        ),
      ],
    );
  }
}
