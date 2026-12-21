import 'package:barber_platform_mobile/core/auth/session_controller.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:barber_platform_mobile/features/auth/auth_models.dart';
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
          OutlinedButton.icon(
            key: const Key('logout-button'),
            onPressed: sessionController.logout,
            icon: const Icon(Icons.logout),
            label: const Text('Çıkış Yap'),
          ),
        ],
      ),
    );
  }
}
