import 'package:barber_platform_mobile/core/demo/demo_data_store.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:flutter/material.dart';

class BarberFinanceScreen extends StatefulWidget {
  const BarberFinanceScreen({
    super.key,
    required this.shopId,
    this.apiClient,
    this.isDemoMode = true,
  });

  final String shopId;
  final ApiClient? apiClient;
  final bool isDemoMode;

  @override
  State<BarberFinanceScreen> createState() => _BarberFinanceScreenState();
}

class _BarberFinanceScreenState extends State<BarberFinanceScreen> {
  final _ibanController = TextEditingController();
  final _holderController = TextEditingController();
  final _bankController = TextEditingController();
  bool _onlineEnabled = true;
  bool _depositEnabled = true;
  bool _saving = false;

  @override
  void initState() {
    super.initState();
    final store = DemoDataStore.instance;
    _ibanController.text = store.iban;
    _holderController.text = store.accountHolder;
    _bankController.text = store.bankName;
    _onlineEnabled = store.acceptOnlinePayments;
    _depositEnabled = store.acceptDepositPayments;
  }

  @override
  void dispose() {
    _ibanController.dispose();
    _holderController.dispose();
    _bankController.dispose();
    super.dispose();
  }

  Future<void> _saveSettings() async {
    final iban = _ibanController.text.trim().toUpperCase();
    if (!iban.startsWith('TR') || iban.length < 16) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Lütfen geçerli bir TR IBAN numarası girin.')),
      );
      return;
    }

    setState(() => _saving = true);
    if (widget.isDemoMode || widget.apiClient == null) {
      DemoDataStore.instance.saveIbanSettings(
        newIban: iban,
        holder: _holderController.text.trim(),
        bank: _bankController.text.trim(),
        onlineEnabled: _onlineEnabled,
        depositEnabled: _depositEnabled,
      );
    } else {
      try {
        await widget.apiClient!.patchJson(
          '/shops/${widget.shopId}/finance/settings',
          body: <String, dynamic>{
            'iban': iban,
            'account_holder': _holderController.text.trim(),
            'bank_name': _bankController.text.trim(),
            'accept_online_payments': _onlineEnabled,
            'accept_deposit_payments': _depositEnabled,
          },
        );
      } on ApiException {
        DemoDataStore.instance.saveIbanSettings(
          newIban: iban,
          holder: _holderController.text.trim(),
          bank: _bankController.text.trim(),
          onlineEnabled: _onlineEnabled,
          depositEnabled: _depositEnabled,
        );
      }
    }
    if (!mounted) return;
    setState(() => _saving = false);
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Ödeme ve IBAN ayarları kaydedildi.')),
    );
  }

  @override
  Widget build(BuildContext context) {
    final store = DemoDataStore.instance;
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: const Text('Ödeme, IBAN ve Finans')),
      body: AnimatedBuilder(
        animation: store,
        builder: (context, _) {
          final txs = store.transactions;
          return ListView(
            padding: const EdgeInsets.all(AppSpacing.md),
            children: [
              Row(
                children: [
                  Expanded(
                    child: Card(
                      child: Padding(
                        padding: const EdgeInsets.all(AppSpacing.md),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text('Bugünkü Tahsilat', style: theme.textTheme.bodySmall),
                            const SizedBox(height: 4),
                            Text(
                              '₺1.450',
                              style: theme.textTheme.titleLarge?.copyWith(
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: AppSpacing.sm),
                  Expanded(
                    child: Card(
                      child: Padding(
                        padding: const EdgeInsets.all(AppSpacing.md),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text('Aylık Toplam Ciro', style: theme.textTheme.bodySmall),
                            const SizedBox(height: 4),
                            Text(
                              '₺34.800',
                              style: theme.textTheme.titleLarge?.copyWith(
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: AppSpacing.md),
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(AppSpacing.md),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Text('Ödeme ve IBAN Ayarları', style: theme.textTheme.titleMedium),
                      const SizedBox(height: AppSpacing.md),
                      TextField(
                        controller: _holderController,
                        decoration: const InputDecoration(
                          labelText: 'Hesap Sahibi Ad Soyad / Ünvan',
                          prefixIcon: Icon(Icons.person_outline),
                        ),
                      ),
                      const SizedBox(height: AppSpacing.sm),
                      TextField(
                        controller: _bankController,
                        decoration: const InputDecoration(
                          labelText: 'Banka Adı',
                          prefixIcon: Icon(Icons.account_balance_outlined),
                        ),
                      ),
                      const SizedBox(height: AppSpacing.sm),
                      TextField(
                        controller: _ibanController,
                        decoration: const InputDecoration(
                          labelText: 'IBAN Numarası',
                          hintText: 'TR00 0000 ...',
                          prefixIcon: Icon(Icons.credit_card_outlined),
                        ),
                      ),
                      const SizedBox(height: AppSpacing.sm),
                      SwitchListTile(
                        contentPadding: EdgeInsets.zero,
                        title: const Text('Online Kredi/Banka Kartı Ödemesi Al'),
                        value: _onlineEnabled,
                        onChanged: (v) => setState(() => _onlineEnabled = v),
                      ),
                      SwitchListTile(
                        contentPadding: EdgeInsets.zero,
                        title: const Text('Randevuda Ön Ödeme / Kapora (%20) Al'),
                        value: _depositEnabled,
                        onChanged: (v) => setState(() => _depositEnabled = v),
                      ),
                      const SizedBox(height: AppSpacing.sm),
                      ElevatedButton.icon(
                        onPressed: _saving ? null : _saveSettings,
                        icon: const Icon(Icons.save_outlined),
                        label: Text(_saving ? 'Kaydediliyor...' : 'IBAN Ayarlarını Kaydet'),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: AppSpacing.md),
              Text(
                'Günlük ve Aylık Ödeme Geçmişi (${txs.length})',
                style: theme.textTheme.titleMedium,
              ),
              const SizedBox(height: AppSpacing.sm),
              for (final tx in txs)
                Card(
                  child: ListTile(
                    leading: const Icon(Icons.receipt_long_outlined),
                    title: Text('${tx.customerName} • ${tx.amountFormatted}'),
                    subtitle: Text('${tx.methodLabel}\nDurum: ${tx.status}'),
                    isThreeLine: true,
                  ),
                ),
            ],
          );
        },
      ),
    );
  }
}
