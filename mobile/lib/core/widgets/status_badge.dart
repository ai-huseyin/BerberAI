import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:flutter/material.dart';

/// Visual + textual + icon status indicator.
/// Color is NEVER the sole indicator of state (accessible for color blindness & screen readers).
class StatusBadge extends StatelessWidget {
  const StatusBadge({
    super.key,
    required this.label,
    required this.icon,
    required this.color,
    this.semanticPrefix = 'Durum',
  });

  factory StatusBadge.forBookingStatus(String status) {
    return switch (status) {
      'pending_confirmation' => const StatusBadge(
          label: 'Beklemede',
          icon: Icons.schedule,
          color: AppColors.statusPending,
        ),
      'confirmed' => const StatusBadge(
          label: 'Onaylı (Dolu)',
          icon: Icons.check_circle_outline,
          color: AppColors.statusBooked,
        ),
      'completed' => const StatusBadge(
          label: 'Tamamlandı',
          icon: Icons.verified_outlined,
          color: AppColors.statusAvailable,
        ),
      'rejected' => const StatusBadge(
          label: 'Reddedildi',
          icon: Icons.block,
          color: AppColors.statusDanger,
        ),
      'cancelled_by_customer' || 'cancelled_by_shop' => const StatusBadge(
          label: 'İptal Edildi',
          icon: Icons.cancel_outlined,
          color: AppColors.statusDanger,
        ),
      'no_show' => const StatusBadge(
          label: 'Gelmedi',
          icon: Icons.person_off_outlined,
          color: AppColors.statusDanger,
        ),
      'expired' => const StatusBadge(
          label: 'Süresi Doldu',
          icon: Icons.hourglass_disabled,
          color: AppColors.statusNeutral,
        ),
      _ => StatusBadge(
          label: status,
          icon: Icons.info_outline,
          color: AppColors.statusNeutral,
        ),
    };
  }

  factory StatusBadge.availableSlot() {
    return const StatusBadge(
      label: 'Boş',
      icon: Icons.event_available,
      color: AppColors.statusAvailable,
      semanticPrefix: 'Slot durumu',
    );
  }

  final String label;
  final IconData icon;
  final Color color;
  final String semanticPrefix;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      label: '$semanticPrefix: $label',
      child: Container(
        padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.sm + 2,
          vertical: AppSpacing.xs + 2,
        ),
        decoration: BoxDecoration(
          color: color.withValues(alpha: 0.16),
          borderRadius: BorderRadius.circular(AppRadius.pill),
          border: Border.all(color: color),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 16, color: color),
            const SizedBox(width: AppSpacing.xs),
            Text(
              label,
              style: Theme.of(context).textTheme.labelMedium?.copyWith(
                    color: color,
                    fontWeight: FontWeight.w700,
                  ),
            ),
          ],
        ),
      ),
    );
  }
}
