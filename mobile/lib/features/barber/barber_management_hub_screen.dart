import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:barber_platform_mobile/features/auth/auth_models.dart';
import 'package:barber_platform_mobile/features/barber/barber_finance_screen.dart';
import 'package:barber_platform_mobile/features/scheduling/schedule_management_screen.dart';
import 'package:barber_platform_mobile/features/services/service_catalog_screen.dart';
import 'package:barber_platform_mobile/features/shops/shop_gallery_screen.dart';
import 'package:barber_platform_mobile/features/shops/shop_management_screen.dart';
import 'package:flutter/material.dart';

/// Entry hub for shop owners/managers/staff to access shop, service, and schedule management.
class BarberManagementHubScreen extends StatelessWidget {
  const BarberManagementHubScreen({
    super.key,
    required this.membership,
    this.apiClient,
    this.isDemoMode = false,
  });

  final ShopMembershipSummary membership;
  final ApiClient? apiClient;
  final bool isDemoMode;

  @override
  Widget build(BuildContext context) {
    final isManagerOrOwner = membership.canManageShop;
    final theme = Theme.of(context);
    final colors = theme.colorScheme;

    return Scaffold(
      appBar: AppBar(title: Text('${membership.shopName} — Yönetim')),
      body: ListView(
        padding: const EdgeInsets.all(AppSpacing.md),
        children: [
          Container(
            padding: const EdgeInsets.all(AppSpacing.md),
            decoration: BoxDecoration(
              gradient: LinearGradient(
                colors: [
                  colors.primary.withValues(alpha: 0.18),
                  AppColors.darkSurface,
                ],
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
              ),
              borderRadius: BorderRadius.circular(AppRadius.lg),
              border: Border.all(
                color: colors.primary.withValues(alpha: 0.4),
              ),
            ),
            child: Row(
              children: [
                CircleAvatar(
                  radius: 24,
                  backgroundColor: colors.primary.withValues(alpha: 0.2),
                  child: Icon(Icons.storefront, color: colors.primary),
                ),
                const SizedBox(width: AppSpacing.md),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        membership.shopName,
                        style: theme.textTheme.titleMedium?.copyWith(
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        'Aktif Ekip: 3 Kalfa • Haftalık Ciro: ₺28.400',
                        style: theme.textTheme.bodySmall?.copyWith(
                          color: AppColors.darkTextSecondary,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: AppSpacing.md),
          if (isManagerOrOwner) ...[
            Card(
              child: ListTile(
                key: const Key('hub-shop-management'),
                leading: Icon(Icons.storefront_outlined, color: colors.primary),
                title: const Text('Dükkan & Kalfa Yönetimi'),
                subtitle: const Text('Konum, adres ve tek kullanımlık davetler'),
                trailing: const Icon(Icons.chevron_right),
                onTap: () {
                  Navigator.of(context).push(
                    MaterialPageRoute<void>(
                      builder: (_) => ShopManagementScreen(
                        shopId: membership.shopId,
                        apiClient: apiClient,
                        isDemoMode: isDemoMode,
                      ),
                    ),
                  );
                },
              ),
            ),
            const SizedBox(height: AppSpacing.sm),
            Card(
              child: ListTile(
                key: const Key('hub-service-catalog'),
                leading:
                    Icon(Icons.design_services_outlined, color: colors.primary),
                title: const Text('Hizmet Kataloğu'),
                subtitle: const Text('Hizmet süreleri, tampon süre ve fiyatlar'),
                trailing: const Icon(Icons.chevron_right),
                onTap: () {
                  Navigator.of(context).push(
                    MaterialPageRoute<void>(
                      builder: (_) => ServiceCatalogScreen(
                        shopId: membership.shopId,
                        apiClient: apiClient,
                        isDemoMode: isDemoMode,
                      ),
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
              leading: Icon(Icons.calendar_month_outlined, color: colors.primary),
              title: const Text('Mesai ve Mola Yönetimi'),
              subtitle: const Text('Haftalık çalışma saatleri ve mola aralıkları'),
              trailing: const Icon(Icons.chevron_right),
              onTap: () {
                Navigator.of(context).push(
                  MaterialPageRoute<void>(
                    builder: (_) => ScheduleManagementScreen(
                      shopId: membership.shopId,
                      apiClient: apiClient,
                      isDemoMode: isDemoMode,
                    ),
                  ),
                );
              },
            ),
          ),
          if (isManagerOrOwner) ...[
            const SizedBox(height: AppSpacing.sm),
            Card(
              child: ListTile(
                key: const Key('hub-shop-gallery'),
                leading: Icon(Icons.photo_library_outlined, color: colors.primary),
                title: const Text('Dükkan Fotoğrafları & Galeri'),
                subtitle: const Text('Kapak fotoğrafı ve salon çalışma galerisi'),
                trailing: const Icon(Icons.chevron_right),
                onTap: () {
                  Navigator.of(context).push(
                    MaterialPageRoute<void>(
                      builder: (_) => ShopGalleryScreen(
                        shopId: membership.shopId,
                        apiClient: apiClient,
                        isDemoMode: isDemoMode,
                      ),
                    ),
                  );
                },
              ),
            ),
            const SizedBox(height: AppSpacing.sm),
            Card(
              child: ListTile(
                key: const Key('hub-finance-iban'),
                leading: Icon(Icons.account_balance_wallet_outlined, color: colors.primary),
                title: const Text('Ödeme, IBAN ve Finans'),
                subtitle: const Text('IBAN ayarları, günlük ve aylık ödeme geçmişi'),
                trailing: const Icon(Icons.chevron_right),
                onTap: () {
                  Navigator.of(context).push(
                    MaterialPageRoute<void>(
                      builder: (_) => BarberFinanceScreen(
                        shopId: membership.shopId,
                        apiClient: apiClient,
                        isDemoMode: isDemoMode,
                      ),
                    ),
                  );
                },
              ),
            ),
          ],
        ],
      ),
    );
  }
}
