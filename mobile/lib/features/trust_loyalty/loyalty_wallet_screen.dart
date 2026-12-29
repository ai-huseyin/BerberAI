import 'package:barber_platform_mobile/core/widgets/async_state_view.dart';
import 'package:barber_platform_mobile/features/trust_loyalty/trust_loyalty_models.dart';
import 'package:barber_platform_mobile/features/trust_loyalty/trust_loyalty_repository.dart';
import 'package:flutter/material.dart';

class LoyaltyWalletScreen extends StatefulWidget {
  const LoyaltyWalletScreen({
    super.key,
    required this.shopId,
    required this.shopName,
    required this.repository,
  });

  final String shopId;
  final String shopName;
  final TrustLoyaltyRepository repository;

  @override
  State<LoyaltyWalletScreen> createState() => _LoyaltyWalletScreenState();
}

class _LoyaltyWalletScreenState extends State<LoyaltyWalletScreen> {
  LoyaltySummary? _summary;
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
      final res = await widget.repository.getLoyaltySummary(widget.shopId);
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

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text('${widget.shopName} • Sadakat Puanlarım')),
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
                      padding: const EdgeInsets.all(20),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'Mevcut Puan Bakiyesi',
                            style: Theme.of(context).textTheme.titleMedium,
                          ),
                          const SizedBox(height: 8),
                          Text(
                            '${_summary!.account.pointsBalance} Puan',
                            style: Theme.of(context).textTheme.headlineMedium,
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(height: 16),
                  Text(
                    'Kullanılabilir Ödüller',
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  const SizedBox(height: 8),
                  if (_summary!.availableRewards.isEmpty)
                    const Text('Bu işletmede henüz tanımlı ödül bulunmuyor.')
                  else
                    ..._summary!.availableRewards.map(
                      (r) => Card(
                        child: ListTile(
                          title: Text(r.name),
                          subtitle: r.description != null ? Text(r.description!) : null,
                          trailing: Chip(label: Text('${r.pointsCost} Puan')),
                        ),
                      ),
                    ),
                  const SizedBox(height: 16),
                  Text(
                    'Puan Hareket Geçmişi',
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  const SizedBox(height: 8),
                  if (_summary!.transactions.isEmpty)
                    const Text('Henüz puan hareketi yok.')
                  else
                    ..._summary!.transactions.map(
                      (tx) => ListTile(
                        leading: Icon(
                          tx.pointsDelta >= 0 ? Icons.add_circle_outline : Icons.remove_circle_outline,
                        ),
                        title: Text(tx.note),
                        subtitle: Text(tx.txType),
                        trailing: Text(
                          '${tx.pointsDelta >= 0 ? '+' : ''}${tx.pointsDelta}',
                          style: TextStyle(
                            fontWeight: FontWeight.bold,
                            color: tx.pointsDelta >= 0 ? Colors.green : Colors.red,
                          ),
                        ),
                      ),
                    ),
                ],
              ),
      ),
    );
  }
}
