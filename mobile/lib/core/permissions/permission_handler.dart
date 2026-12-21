import 'package:flutter/material.dart';

enum PermissionType {
  location(
    title: 'Konum İzni',
    rationale: 'Yakınınızdaki berber dükkanlarını mesafeye göre sıralamak için konum iznine ihtiyaç duyuyoruz.',
    deniedFallbackText: 'Konum izni verilmedi. Şehir ve ilçe seçerek manuel arama yapabilirsiniz.',
    icon: Icons.location_on_outlined,
  ),
  camera(
    title: 'Kamera İzni',
    rationale: 'Dükkan fotoğrafı yüklemek veya stil referansı çekmek için kamera erişimi gerekir.',
    deniedFallbackText: 'Kamera izni verilmedi. Galeriden fotoğraf seçebilir veya bu adımı atlayabilirsiniz.',
    icon: Icons.camera_alt_outlined,
  ),
  notifications(
    title: 'Bildirim İzni',
    rationale: 'Randevu onayı, hatırlatma ve sıra güncellemelerini anında iletmek için bildirim izni gerekir.',
    deniedFallbackText: 'Bildirim izni kapalı. Randevu durumunuzu Randevularım ekranından takip edebilirsiniz.',
    icon: Icons.notifications_outlined,
  );

  const PermissionType({
    required this.title,
    required this.rationale,
    required this.deniedFallbackText,
    required this.icon,
  });

  final String title;
  final String rationale;
  final String deniedFallbackText;
  final IconData icon;
}

enum PermissionOutcome { granted, denied }

/// Platform permission gateway abstraction for just-in-time requests.
abstract interface class PermissionGateway {
  Future<PermissionOutcome> request(PermissionType type);
}

/// Default in-app rationale + confirmation gateway.
class DialogPermissionGateway implements PermissionGateway {
  DialogPermissionGateway({required this.context});

  final BuildContext context;

  @override
  Future<PermissionOutcome> request(PermissionType type) async {
    final approved = await showDialog<bool>(
      context: context,
      builder: (dialogContext) {
        return AlertDialog(
          icon: Icon(type.icon, size: 32),
          title: Text(type.title),
          content: Text(type.rationale),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(false),
              child: const Text('Şimdi Değil'),
            ),
            ElevatedButton(
              onPressed: () => Navigator.of(dialogContext).pop(true),
              child: const Text('İzin Ver'),
            ),
          ],
        );
      },
    );
    return approved == true ? PermissionOutcome.granted : PermissionOutcome.denied;
  }
}
