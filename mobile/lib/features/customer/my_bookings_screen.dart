import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:barber_platform_mobile/core/widgets/async_state_view.dart';
import 'package:barber_platform_mobile/core/widgets/status_badge.dart';
import 'package:barber_platform_mobile/features/customer/customer_models.dart';
import 'package:barber_platform_mobile/features/customer/customer_repository.dart';
import 'package:barber_platform_mobile/features/reviews/review_repository.dart';
import 'package:barber_platform_mobile/features/reviews/write_review_screen.dart';
import 'package:flutter/material.dart';

class MyBookingsScreen extends StatefulWidget {
  const MyBookingsScreen({
    super.key,
    required this.repository,
    this.reviewRepository,
  });

  final CustomerRepository repository;
  final ReviewRepository? reviewRepository;

  @override
  State<MyBookingsScreen> createState() => _MyBookingsScreenState();
}

class _MyBookingsScreenState extends State<MyBookingsScreen> {
  AsyncViewState _state = AsyncViewState.loading;
  String? _errorMessage;
  List<BookingRecord> _bookings = const [];
  bool _upcomingOnly = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _state = AsyncViewState.loading;
      _errorMessage = null;
    });
    try {
      final list = await widget.repository.listMyBookings(
        upcomingOnly: _upcomingOnly,
        historyOnly: !_upcomingOnly,
      );
      if (!mounted) return;
      setState(() {
        _bookings = list;
        _state = list.isEmpty ? AsyncViewState.empty : AsyncViewState.ready;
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

  Future<void> _cancelBooking(BookingRecord booking) async {
    try {
      await widget.repository.cancelBooking(
        bookingId: booking.id,
        reason: 'Müşteri tarafından iptal edildi',
      );
      await _load();
    } on ApiException catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(e.message)),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Randevularım'),
        actions: [
          IconButton(
            key: const Key('refresh-my-bookings'),
            tooltip: 'Yenile',
            onPressed: _load,
            icon: const Icon(Icons.refresh),
          ),
        ],
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(AppSpacing.md),
            child: SegmentedButton<bool>(
              segments: const [
                ButtonSegment(value: true, label: Text('Yaklaşan')),
                ButtonSegment(value: false, label: Text('Geçmiş')),
              ],
              selected: <bool>{_upcomingOnly},
              onSelectionChanged: (selection) {
                setState(() => _upcomingOnly = selection.first);
                _load();
              },
            ),
          ),
          Expanded(
            child: AsyncStateView(
              state: _state,
              message: _errorMessage ??
                  (_state == AsyncViewState.empty
                      ? 'Gösterilecek randevu bulunamadı.'
                      : null),
              onRetry: _load,
              child: ListView.separated(
                padding: const EdgeInsets.symmetric(horizontal: AppSpacing.md),
                itemCount: _bookings.length,
                separatorBuilder: (_, __) => const SizedBox(height: AppSpacing.sm),
                itemBuilder: (context, index) {
                  final booking = _bookings[index];
                  return Card(
                    key: Key('my-booking-card-${booking.id}'),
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
                                  booking.staffDisplayNameSnapshot ?? 'Usta',
                                  style: Theme.of(context).textTheme.titleMedium,
                                ),
                              ),
                              StatusBadge.forBookingStatus(booking.status),
                            ],
                          ),
                          const SizedBox(height: AppSpacing.xs),
                          Text(
                            'Süre: ${booking.totalServiceMinutes} dk • Tutar: ${booking.subtotal.formatted}',
                          ),
                          Text('Başlangıç: ${booking.startAt.toLocal()}'),
                          if (booking.items.isNotEmpty) ...[
                            const SizedBox(height: AppSpacing.xs),
                            Text(
                              booking.items
                                  .map((i) => i.serviceNameSnapshot)
                                  .join(', '),
                            ),
                          ],
                          if (booking.canCustomerCancel) ...[
                            const SizedBox(height: AppSpacing.sm),
                            OutlinedButton.icon(
                              key: Key('cancel-booking-${booking.id}'),
                              onPressed: () => _cancelBooking(booking),
                              icon: const Icon(Icons.cancel_outlined),
                              label: const Text('Randevuyu İptal Et'),
                            ),
                          ],
                          if (booking.status == 'completed' &&
                              widget.reviewRepository != null) ...[
                            const SizedBox(height: AppSpacing.sm),
                            FilledButton.icon(
                              key: Key('review-booking-${booking.id}'),
                              onPressed: () {
                                Navigator.of(context).push(
                                  MaterialPageRoute<void>(
                                    builder: (_) => WriteReviewScreen(
                                      repository: widget.reviewRepository!,
                                      bookingId: booking.id,
                                      shopId: booking.shopId,
                                    ),
                                  ),
                                );
                              },
                              icon: const Icon(Icons.rate_review_outlined),
                              label: const Text('Değerlendir / Yorum Yap'),
                            ),
                          ],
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
