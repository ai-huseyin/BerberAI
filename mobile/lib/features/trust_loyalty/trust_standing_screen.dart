import 'package:barber_platform_mobile/core/widgets/async_state_view.dart';
import 'package:barber_platform_mobile/features/trust_loyalty/trust_loyalty_models.dart';
import 'package:barber_platform_mobile/features/trust_loyalty/trust_loyalty_repository.dart';
import 'package:flutter/material.dart';

class TrustStandingScreen extends StatefulWidget {
  const TrustStandingScreen({
    super.key,
    required this.shopId,
    required this.shopName,
    required this.repository,
  });

  final String shopId;
  final String shopName;
  final TrustLoyaltyRepository repository;

  @override
  State<TrustStandingScreen> createState() => _TrustStandingScreenState();
}

class _TrustStandingScreenState extends State<TrustStandingScreen> {
  CustomerTrustSummary? _summary;
  Object? _error;
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final res = await widget.repository.getTrustSummary(widget.shopId);
      if (!mounted) return;
      setState(() {
        _summary = res;
        _loading = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e;
        _loading = false;
      });
    }
  }

  Future<void> _openDisputeDialog(TrustRiskEventItem event) async {
    final controller = TextEditingController();
    final submitted = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Kayda İtiraz Et'),
        content: TextField(
          controller: controller,
          maxLines: 3,
          decoration: const InputDecoration(
            labelText: 'İtiraz gerekçeniz',
            hintText: 'Örn. İşletmeye zamanında ulaştım veya önceden bilgi verdim.',
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Vazgeç'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('Gönder'),
          ),
        ],
      ),
    );
    if (submitted == true && controller.text.trim().length >= 5) {
      await widget.repository.disputeRiskEvent(
        riskEventId: event.id,
        reason: controller.text.trim(),
      );
      await _load();
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text('${widget.shopName} • Güven & İptal Kuralları')),
      body: AsyncStateView(
        state: _loading
            ? AsyncViewState.loading
            : (_error != null ? AsyncViewState.error : AsyncViewState.ready),
        message: _error?.toString(),
        onRetry: _load,
        child: _summary == null
            ? const SizedBox.shrink()
            : ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(16),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            _summary!.depositRequiredForNextBooking
                                ? 'Kapora Şartı Aktif'
                                : 'Kaporasız Randevu Uygunluğu',
                            style: Theme.of(context).textTheme.titleMedium,
                          ),
                          const SizedBox(height: 6),
                          Text(_summary!.depositReason),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(height: 16),
                  Text(
                    'Davranış ve İptal Kuralları',
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  const SizedBox(height: 8),
                  ..._summary!.behaviorRules.map(
                    (rule) => Card(
                      child: ListTile(
                        title: Text(rule.title),
                        subtitle: Text(rule.description),
                      ),
                    ),
                  ),
                  const SizedBox(height: 16),
                  Text(
                    'Aktif Risk Kayıtları',
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  const SizedBox(height: 8),
                  if (_summary!.activeRiskEvents.isEmpty)
                    const Text('Aktif risk kaydınız bulunmuyor.')
                  else
                    ..._summary!.activeRiskEvents.map(
                      (ev) => Card(
                        child: ListTile(
                          title: Text(ev.explanation),
                          subtitle: Text('Durum: ${ev.status}'),
                          trailing: ev.canDispute
                              ? TextButton(
                                  onPressed: () => _openDisputeDialog(ev),
                                  child: const Text('İtiraz Et'),
                                )
                              : null,
                        ),
                      ),
                    ),
                ],
              ),
      ),
    );
  }
}
