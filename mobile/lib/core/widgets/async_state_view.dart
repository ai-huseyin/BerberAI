import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:flutter/material.dart';

enum AsyncViewState {
  loading,
  empty,
  error,
  offline,
  permissionDenied,
  validation,
  ready,
}

/// Reusable accessible state presenter covering loading, empty, error, offline,
/// permission denied, validation, and retry flows.
class AsyncStateView extends StatelessWidget {
  const AsyncStateView({
    super.key,
    required this.state,
    required this.child,
    this.title,
    this.message,
    this.onRetry,
    this.retryLabel = 'Tekrar Dene',
    this.secondaryActionLabel,
    this.onSecondaryAction,
  });

  final AsyncViewState state;
  final Widget child;
  final String? title;
  final String? message;
  final VoidCallback? onRetry;
  final String retryLabel;
  final String? secondaryActionLabel;
  final VoidCallback? onSecondaryAction;

  @override
  Widget build(BuildContext context) {
    if (state == AsyncViewState.ready) {
      return child;
    }

    if (state == AsyncViewState.loading) {
      return Semantics(
        liveRegion: true,
        label: message ?? 'Yükleniyor',
        child: Center(
          child: Padding(
            padding: const EdgeInsets.all(AppSpacing.lg),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const CircularProgressIndicator(),
                const SizedBox(height: AppSpacing.md),
                Text(
                  message ?? 'Yükleniyor...',
                  textAlign: TextAlign.center,
                ),
              ],
            ),
          ),
        ),
      );
    }

    final (IconData icon, String defaultTitle, Color accent) = switch (state) {
      AsyncViewState.empty => (
          Icons.inbox_outlined,
          'Kayıt Bulunamadı',
          AppColors.statusNeutral,
        ),
      AsyncViewState.error => (
          Icons.error_outline,
          'Bir Hata Oluştu',
          AppColors.statusDanger,
        ),
      AsyncViewState.offline => (
          Icons.wifi_off_outlined,
          'Bağlantı Yok',
          AppColors.statusPending,
        ),
      AsyncViewState.permissionDenied => (
          Icons.lock_outline,
          'İzin Gerekli',
          AppColors.statusPending,
        ),
      AsyncViewState.validation => (
          Icons.warning_amber_rounded,
          'Bilgileri Kontrol Edin',
          AppColors.statusPending,
        ),
      _ => (Icons.info_outline, 'Bilgi', AppColors.statusNeutral),
    };

    return Semantics(
      liveRegion: true,
      child: Center(
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.lg),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 420),
            child: Card(
              child: Padding(
                padding: const EdgeInsets.all(AppSpacing.lg),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(icon, size: 40, color: accent),
                    const SizedBox(height: AppSpacing.md),
                    Text(
                      title ?? defaultTitle,
                      style: Theme.of(context).textTheme.titleMedium,
                      textAlign: TextAlign.center,
                    ),
                    if (message != null && message!.isNotEmpty) ...[
                      const SizedBox(height: AppSpacing.sm),
                      Text(
                        message!,
                        textAlign: TextAlign.center,
                        style: Theme.of(context).textTheme.bodyMedium,
                      ),
                    ],
                    if (onRetry != null || onSecondaryAction != null) ...[
                      const SizedBox(height: AppSpacing.md),
                      Wrap(
                        spacing: AppSpacing.sm,
                        runSpacing: AppSpacing.sm,
                        alignment: WrapAlignment.center,
                        children: [
                          if (onRetry != null)
                            ElevatedButton.icon(
                              onPressed: onRetry,
                              icon: const Icon(Icons.refresh),
                              label: Text(retryLabel),
                            ),
                          if (onSecondaryAction != null &&
                              secondaryActionLabel != null)
                            OutlinedButton(
                              onPressed: onSecondaryAction,
                              child: Text(secondaryActionLabel!),
                            ),
                        ],
                      ),
                    ],
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
