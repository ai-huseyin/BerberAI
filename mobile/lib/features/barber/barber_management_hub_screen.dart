import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:barber_platform_mobile/features/auth/auth_models.dart';
import 'package:barber_platform_mobile/features/scheduling/schedule_management_screen.dart';
import 'package:barber_platform_mobile/features/services/service_catalog_screen.dart';
import 'package:barber_platform_mobile/features/shops/shop_management_screen.dart';
import 'package:flutter/material.dart';

/// Entry hub for shop owners/managers/staff to access shop, service, and schedule management.
class BarberManagementHubScreen extends StatelessWidget {
  const BarberManagementHubScreen({
    super.key,
    required this.membership,
  });

  final ShopMembershipSummary membership;

  @override
  Widget build(BuildContext context) {
    final isManagerOrOwner = membership.canManageShop;

    return Scaffold(
      appBar: AppBar(title: Text('${membership.shopName} — Yönetim')),
      body: ListView(
        padding: const EdgeInsets.all(AppSpacing.md),
        children: [
          if (isManagerOrOwner) ...[
            Card(
              child: ListTile(
                key: const Key('hub-shop-management'),
                leading: const Icon(Icons.storefront_outlined),
                title: const Text('Dükkan & Çalışan Yönetimi'),
                subtitle: const Text('Konum, adres ve tek kullanımlık davetler'),
                trailing: const Icon(Icons.chevron_right),
                onTap: () {
                  Navigator.of(context).push(
                    MaterialPageRoute<void>(
                      builder: (_) => const ShopManagementScreen(),
                    ),
                  );
                },
              ),
            ),
            const SizedBox(height: AppSpacing.sm),
            Card(
              child: ListTile(
                key: const Key('hub-service-catalog'),
                leading: const Icon(Icons.design_services_outlined),
                title: const Text('Hizmet Kataloğu'),
                subtitle: const Text('Hizmet süreleri, buffer ve fiyatlar'),
                trailing: const Icon(Icons.chevron_right),
                onTap: () {
                  Navigator.of(context).push(
                    MaterialPageRoute<void>(
                      builder: (_) => const ServiceCatalogScreen(),
                    ),
                  );
                },
              ),
            ),
            const SizedBox(height: AppSpacing.sm),
          ],
          Card(
            child: ListTile(
              key: const Key('hub-schedule-management'),
              leading: const Icon(Icons.calendar_month_outlined),
              title: const Text('Mesai ve Mola Yönetimi'),
              subtitle: const Text('Haftalık çalışma saatleri ve mola aralıkları'),
              trailing: const Icon(Icons.chevron_right),
              onTap: () {
                Navigator.of(context).push(
                  MaterialPageRoute<void>(
                    builder: (_) => const ScheduleManagementScreen(),
                  ),
                );
              },
            ),
          ),
        ],
      ),
    );
  }
}
