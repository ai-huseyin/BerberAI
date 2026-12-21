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
  });

  final ShopMembershipSummary membership;
  final BarberRepository repository;
  final DateTime? targetDate;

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

  Future<void> _loadCalendar() async {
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

  Future<void> _runAction(Future<BookingRecord> Function() action) async {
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

  @override
  Widget build(BuildContext context) {
    final staffWithProfiles =
        _staffMembers.where((m) => m.staffProfileId != null).toList();

    return Scaffold(
      appBar: AppBar(
        title: Text('${widget.membership.shopName} — Bugünün Takvimi'),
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
            padding: const EdgeInsets.all(AppSpacing.md),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const Wrap(
                  spacing: AppSpacing.sm,
                  runSpacing: AppSpacing.xs,
                  children: [
                    StatusBadge(
                      label: 'Boş',
                      icon: Icons.event_available,
                      color: AppColors.statusAvailable,
                    ),
                    StatusBadge(
                      label: 'Beklemede',
                      icon: Icons.schedule,
                      color: AppColors.statusPending,
                    ),
                    StatusBadge(
                      label: 'Onaylı (Dolu)',
                      icon: Icons.check_circle_outline,
                      color: AppColors.statusBooked,
                    ),
                  ],
                ),
                if (widget.membership.canManageShop &&
                    staffWithProfiles.isNotEmpty) ...[
                  const SizedBox(height: AppSpacing.md),
                  DropdownButtonFormField<String?>(
                    key: const Key('barber-staff-filter'),
                    initialValue: _selectedStaffProfileId,
                    decoration: const InputDecoration(labelText: 'Çalışan Filtresi'),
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
              child: ListView.separated(
                padding: const EdgeInsets.symmetric(horizontal: AppSpacing.md),
                itemCount: _bookings.length,
                separatorBuilder: (_, __) => const SizedBox(height: AppSpacing.sm),
                itemBuilder: (context, index) {
                  final booking = _bookings[index];
                  return Card(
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
                                  '${booking.staffDisplayNameSnapshot ?? 'Berber'} • ${booking.totalServiceMinutes} dk',
                                  style: Theme.of(context).textTheme.titleMedium,
                                ),
                              ),
                              StatusBadge.forBookingStatus(booking.status),
                            ],
                          ),
                          const SizedBox(height: AppSpacing.xs),
                          Text('Tutar: ${booking.subtotal.formatted}'),
                          Text('Başlangıç: ${booking.startAt.toLocal()}'),
                          if (booking.items.isNotEmpty) ...[
                            const SizedBox(height: AppSpacing.xs),
                            Text(
                              booking.items
                                  .map((i) => i.serviceNameSnapshot)
                                  .join(', '),
                            ),
                          ],
                          const SizedBox(height: AppSpacing.sm),
                          Wrap(
                            spacing: AppSpacing.sm,
                            runSpacing: AppSpacing.sm,
                            children: [
                              if (booking.status == 'pending_confirmation') ...[
                                ElevatedButton.icon(
                                  key: Key('confirm-btn-${booking.id}'),
                                  onPressed: () => _runAction(
                                    () => widget.repository.confirmBooking(booking.id),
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
                                  ),
                                  icon: const Icon(Icons.close),
                                  label: const Text('Reddet'),
                                ),
                              ],
                              if (booking.status == 'confirmed') ...[
                                ElevatedButton.icon(
                                  key: Key('complete-btn-${booking.id}'),
                                  onPressed: () => _runAction(
                                    () => widget.repository.completeBooking(booking.id),
                                  ),
                                  icon: const Icon(Icons.done_all),
                                  label: const Text('Tamamlandı'),
                                ),
                                OutlinedButton.icon(
                                  key: Key('noshow-btn-${booking.id}'),
                                  onPressed: () => _runAction(
                                    () => widget.repository.markNoShow(booking.id),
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
                  );
                },
              ),
            ),
          ),
        ],
      ),
    );
  }
}
