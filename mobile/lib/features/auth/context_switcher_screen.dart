import 'package:barber_platform_mobile/core/auth/session_controller.dart';
import 'package:barber_platform_mobile/core/demo/demo_data_store.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:barber_platform_mobile/features/auth/auth_models.dart';
import 'package:barber_platform_mobile/features/auth/legal_and_support_screen.dart';
import 'package:flutter/material.dart';

/// Allows users with multiple roles/shops to securely switch active context
/// and choose theme preference (Dark default, Light, or System).
class ContextSwitcherScreen extends StatelessWidget {
  const ContextSwitcherScreen({
    super.key,
    required this.sessionController,
    required this.themeController,
  });

  final SessionController sessionController;
  final ThemeController themeController;

  @override
  Widget build(BuildContext context) {
    final user = sessionController.user;
    final memberships = sessionController.activeMemberships;
    final activeContext = sessionController.activeContext;

    return Scaffold(
      appBar: AppBar(title: const Text('Profil ve Bağlam Seçimi')),
      body: ListView(
        padding: const EdgeInsets.all(AppSpacing.md),
        children: [
          if (user != null)
            Card(
              child: ListTile(
                leading: const Icon(Icons.person_outline),
                title: Text(user.displayName),
                subtitle: Text('Aktif Bağlam: ${activeContext.displayLabel}'),
              ),
            ),
          const SizedBox(height: AppSpacing.md),
          Text(
            'Rol / İşletme Bağlamı',
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: AppSpacing.sm),
          Card(
            child: RadioListTile<String>(
              key: const Key('context-customer-radio'),
              value: 'customer',
              groupValue: activeContext.mode == ActiveRoleMode.customer
                  ? 'customer'
                  : activeContext.membership?.shopId,
              title: const Text('Müşteri'),
              subtitle: const Text('Berber keşfet ve randevu al'),
              onChanged: (_) => sessionController.switchToCustomer(),
            ),
          ),
          for (final membership in memberships)
            Card(
              child: RadioListTile<String>(
                key: Key('context-shop-${membership.shopId}'),
                value: membership.shopId,
                groupValue: activeContext.mode == ActiveRoleMode.customer
                    ? 'customer'
                    : activeContext.membership?.shopId,
                title: Text(membership.shopName),
                subtitle: Text(
                  'Rol: ${ActiveRoleContext.shopMember(membership).displayLabel}',
                ),
                onChanged: (shopId) {
                  if (shopId != null) {
                    sessionController.switchToShopMembership(shopId);
                  }
                },
              ),
            ),
          const SizedBox(height: AppSpacing.lg),
          Text(
            'Tema Tercihi',
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: AppSpacing.sm),
          ValueListenableBuilder<ThemeMode>(
            valueListenable: themeController,
            builder: (context, mode, _) {
              return Card(
                child: Column(
                  children: [
                    RadioListTile<ThemeMode>(
                      key: const Key('theme-dark-radio'),
                      value: ThemeMode.dark,
                      groupValue: mode,
                      title: const Text('Koyu Tema (Varsayılan)'),
                      onChanged: (m) {
                        if (m != null) themeController.setThemeMode(m);
                      },
                    ),
                    RadioListTile<ThemeMode>(
                      key: const Key('theme-light-radio'),
                      value: ThemeMode.light,
                      groupValue: mode,
                      title: const Text('Açık Tema'),
                      onChanged: (m) {
                        if (m != null) themeController.setThemeMode(m);
                      },
                    ),
                    RadioListTile<ThemeMode>(
                      key: const Key('theme-system-radio'),
                      value: ThemeMode.system,
                      groupValue: mode,
                      title: const Text('Sistem Teması'),
                      onChanged: (m) {
                        if (m != null) themeController.setThemeMode(m);
                      },
                    ),
                  ],
                ),
              );
            },
          ),
          const SizedBox(height: AppSpacing.lg),
          Text(
            'Ödeme Yöntemlerim',
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: AppSpacing.sm),
          AnimatedBuilder(
            animation: DemoDataStore.instance,
            builder: (context, _) {
              final cards = DemoDataStore.instance.savedCards;
              return Card(
                child: Column(
                  children: [
                    for (final card in cards)
                      ListTile(
                        leading: const Icon(Icons.credit_card_outlined),
                        title: Text('${card.label} (•••• ${card.last4})'),
                        subtitle: Text('${card.brand} • SKT: ${card.expiry}'),
                        trailing: IconButton(
                          tooltip: 'Kartı Sil',
                          icon: const Icon(Icons.delete_outline),
                          onPressed: () =>
                              DemoDataStore.instance.removeCard(card.id),
                        ),
                      ),
                    ListTile(
                      leading: const Icon(Icons.add_card_outlined),
                      title: const Text('Yeni Kart Ekle'),
                      onTap: () => _showAddCardDialog(context),
                    ),
                  ],
                ),
              );
            },
          ),
          const SizedBox(height: AppSpacing.lg),
          Card(
            child: ListTile(
              key: const Key('legal-and-support-button'),
              leading: const Icon(Icons.policy_outlined),
              title: const Text('Gizlilik, İzinler ve Destek'),
              subtitle: const Text(
                'KVKK aydınlatma, izin açıklamaları ve destek adresi',
              ),
              trailing: const Icon(Icons.chevron_right),
              onTap: () {
                Navigator.of(context).push(
                  MaterialPageRoute<void>(
                    builder: (_) => const LegalAndSupportScreen(),
                  ),
                );
              },
            ),
          ),
          const SizedBox(height: AppSpacing.md),
          OutlinedButton.icon(
            key: const Key('logout-button'),
            onPressed: sessionController.logout,
            icon: const Icon(Icons.logout),
            label: const Text('Çıkış Yap'),
          ),
          const SizedBox(height: AppSpacing.sm),
          TextButton.icon(
            key: const Key('delete-account-button'),
            onPressed: () => _confirmDeleteAccount(context),
            icon: const Icon(Icons.delete_forever_outlined),
            style: TextButton.styleFrom(
              foregroundColor: Theme.of(context).colorScheme.error,
            ),
            label: const Text('Hesabımı Sil (KVKK)'),
          ),
        ],
      ),
    );
  }

  Future<void> _confirmDeleteAccount(BuildContext context) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) {
        return AlertDialog(
          title: const Text('Hesabı Kalıcı Olarak Sil'),
          content: const Text(
            'Hesabınız ve kimlik bilgileriniz KVKK kapsamında kalıcı olarak '
            'silinecek/anonimleştirilecek ve tüm oturumlarınız kapatılacaktır. '
            'Yasal saklama kapsamındaki finansal kayıtlar kimliğinizden '
            'ayrıştırılarak tutulur. Devam etmek istiyor musunuz?',
          ),
          actions: [
            TextButton(
              key: const Key('delete-account-cancel'),
              onPressed: () => Navigator.of(dialogContext).pop(false),
              child: const Text('Vazgeç'),
            ),
            ElevatedButton(
              key: const Key('delete-account-confirm'),
              onPressed: () => Navigator.of(dialogContext).pop(true),
              child: const Text('Hesabımı Sil'),
            ),
          ],
        );
      },
    );
    if (confirmed != true || !context.mounted) {
      return;
    }
    try {
      await sessionController.deleteAccount(reason: 'user_in_app_request');
    } on ApiException catch (e) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(e.message)),
        );
      }
    }
  }

  Future<void> _showAddCardDialog(BuildContext context) async {
    final labelCtrl = TextEditingController();
    final numberCtrl = TextEditingController();
    final expiryCtrl = TextEditingController(text: '12/28');

    await showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Yeni Ödeme Kartı Ekle'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
              controller: labelCtrl,
              decoration: const InputDecoration(labelText: 'Kart Adı (ör. İş Kartım)'),
            ),
            const SizedBox(height: 8),
            TextField(
              controller: numberCtrl,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(labelText: 'Kart Numarası'),
            ),
            const SizedBox(height: 8),
            TextField(
              controller: expiryCtrl,
              decoration: const InputDecoration(labelText: 'Son Kullanma (AA/YY)'),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(),
            child: const Text('Vazgeç'),
          ),
          ElevatedButton(
            onPressed: () {
              if (numberCtrl.text.trim().length >= 4) {
                DemoDataStore.instance.addCard(
                  label: labelCtrl.text.trim(),
                  cardNumber: numberCtrl.text.trim(),
                  expiry: expiryCtrl.text.trim(),
                );
              }
              Navigator.of(ctx).pop();
            },
            child: const Text('Kaydet'),
          ),
        ],
      ),
    );
  }
}
