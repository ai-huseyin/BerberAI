import 'package:barber_platform_mobile/core/permissions/permission_handler.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:flutter/material.dart';

/// Displays in-app privacy/KVKK disclosures, permission rationales,
/// cancellation/refund terms, and support contact details.
class LegalAndSupportScreen extends StatelessWidget {
  const LegalAndSupportScreen({super.key});

  static const String supportEmail = 'destek@barberplatform.app';
  static const String kvkkEmail = 'kvkk@barberplatform.app';

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Gizlilik, İzinler ve Destek')),
      body: ListView(
        padding: const EdgeInsets.all(AppSpacing.md),
        children: [
          Text(
            'Destek ve İletişim',
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: AppSpacing.sm),
          const Card(
            child: Column(
              children: [
                ListTile(
                  key: Key('support-email-tile'),
                  leading: Icon(Icons.support_agent_outlined),
                  title: Text('Müşteri ve İşletme Desteği'),
                  subtitle: Text(supportEmail),
                ),
                Divider(height: 1),
                ListTile(
                  key: Key('kvkk-email-tile'),
                  leading: Icon(Icons.privacy_tip_outlined),
                  title: Text('KVKK Başvuru Adresi'),
                  subtitle: Text(kvkkEmail),
                ),
              ],
            ),
          ),
          const SizedBox(height: AppSpacing.lg),
          Text(
            'İzin Açıklamaları',
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: AppSpacing.sm),
          Card(
            child: Column(
              children: [
                for (var i = 0; i < PermissionType.values.length; i++) ...[
                  if (i > 0) const Divider(height: 1),
                  ListTile(
                    key: Key('permission-info-${PermissionType.values[i].name}'),
                    leading: Icon(PermissionType.values[i].icon),
                    title: Text(PermissionType.values[i].title),
                    subtitle: Text(
                      '${PermissionType.values[i].rationale}\n'
                      'Reddedilirse: ${PermissionType.values[i].deniedFallbackText}',
                    ),
                  ),
                ],
              ],
            ),
          ),
          const SizedBox(height: AppSpacing.lg),
          Text(
            'KVKK, Gizlilik ve Koşullar',
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: AppSpacing.sm),
          const Card(
            child: Column(
              children: [
                ListTile(
                  key: Key('kvkk-policy-tile'),
                  leading: Icon(Icons.shield_outlined),
                  title: Text('KVKK Aydınlatma ve Veri Saklama'),
                  subtitle: Text(
                    'Telefon numaranız ve kimlik eşleşmeleriniz HMAC-SHA256 '
                    'özet olarak korunur. Hesabınızı sildiğinizde kimlik ve oturum '
                    'verileriniz silinir/anonimleştirilir; vergi mevzuatı gereği '
                    'ödeme defteri kayıtları kimlikten ayrıştırılarak saklanır.',
                  ),
                ),
                Divider(height: 1),
                ListTile(
                  key: Key('terms-cancellation-tile'),
                  leading: Icon(Icons.description_outlined),
                  title: Text('Hizmet, İptal ve İade Koşulları'),
                  subtitle: Text(
                    'Ücretsiz iptal penceresi içindeki iptallerde kapora iadesi '
                    'yapılır; geç iptal veya no-show durumlarında işletme politikası '
                    'uygulanır. Stil Asistanı ve AR önizleme görselleri varsayılan '
                    'olarak sunucuda ham biyometrik veri olarak saklanmaz.',
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
