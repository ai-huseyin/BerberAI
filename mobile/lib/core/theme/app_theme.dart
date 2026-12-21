import 'package:flutter/material.dart';

/// Spacing design tokens (8pt grid).
abstract final class AppSpacing {
  static const double xs = 4;
  static const double sm = 8;
  static const double md = 16;
  static const double lg = 24;
  static const double xl = 32;
}

/// Border radius design tokens.
abstract final class AppRadius {
  static const double sm = 8;
  static const double md = 12;
  static const double lg = 16;
  static const double pill = 999;
}

/// High-contrast semantic color tokens for dark and light modes.
abstract final class AppColors {
  // Brand & surfaces (Dark default)
  static const Color darkBackground = Color(0xFF0F172A);
  static const Color darkSurface = Color(0xFF1E293B);
  static const Color darkSurfaceElevated = Color(0xFF334155);
  static const Color darkTextPrimary = Color(0xFFF8FAFC);
  static const Color darkTextSecondary = Color(0xFFCBD5E1);

  // Light mode surfaces
  static const Color lightBackground = Color(0xFFF8FAFC);
  static const Color lightSurface = Color(0xFFFFFFFF);
  static const Color lightSurfaceElevated = Color(0xFFE2E8F0);
  static const Color lightTextPrimary = Color(0xFF0F172A);
  static const Color lightTextSecondary = Color(0xFF475569);

  // Accent
  static const Color primary = Color(0xFFD97706);
  static const Color primaryOnDark = Color(0xFFF59E0B);

  // Semantic status colors (always paired with icon + text)
  static const Color statusAvailable = Color(0xFF16A34A);
  static const Color statusPending = Color(0xFFD97706);
  static const Color statusBooked = Color(0xFF2563EB);
  static const Color statusDanger = Color(0xFFDC2626);
  static const Color statusNeutral = Color(0xFF64748B);
}

/// Theme preference controller defaulting to Dark Mode per Phase 07 spec.
class ThemeController extends ValueNotifier<ThemeMode> {
  ThemeController({ThemeMode initialMode = ThemeMode.dark}) : super(initialMode);

  void setThemeMode(ThemeMode mode) {
    if (value != mode) {
      value = mode;
    }
  }
}

/// Material 3 accessible theme definitions for Dark (default) and Light modes.
abstract final class AppTheme {
  static const Size _minTouchTarget = Size(48, 48);

  static ThemeData dark() {
    const scheme = ColorScheme.dark(
      primary: AppColors.primaryOnDark,
      onPrimary: Color(0xFF0F172A),
      secondary: Color(0xFF38BDF8),
      onSecondary: Color(0xFF0F172A),
      surface: AppColors.darkSurface,
      onSurface: AppColors.darkTextPrimary,
      error: Color(0xFFF87171),
      onError: Color(0xFF0F172A),
      outline: Color(0xFF475569),
    );

    return _buildTheme(
      scheme: scheme,
      scaffoldBackgroundColor: AppColors.darkBackground,
      cardColor: AppColors.darkSurface,
    );
  }

  static ThemeData light() {
    const scheme = ColorScheme.light(
      primary: AppColors.primary,
      onPrimary: Colors.white,
      secondary: Color(0xFF0284C7),
      onSecondary: Colors.white,
      surface: AppColors.lightSurface,
      onSurface: AppColors.lightTextPrimary,
      error: AppColors.statusDanger,
      onError: Colors.white,
      outline: Color(0xFFCBD5E1),
    );

    return _buildTheme(
      scheme: scheme,
      scaffoldBackgroundColor: AppColors.lightBackground,
      cardColor: AppColors.lightSurface,
    );
  }

  static ThemeData _buildTheme({
    required ColorScheme scheme,
    required Color scaffoldBackgroundColor,
    required Color cardColor,
  }) {
    return ThemeData(
      useMaterial3: true,
      colorScheme: scheme,
      scaffoldBackgroundColor: scaffoldBackgroundColor,
      cardTheme: CardThemeData(
        color: cardColor,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppRadius.md),
          side: BorderSide(color: scheme.outline.withValues(alpha: 0.45)),
        ),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          minimumSize: _minTouchTarget,
          padding: const EdgeInsets.symmetric(
            horizontal: AppSpacing.md,
            vertical: AppSpacing.sm + 4,
          ),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(AppRadius.sm),
          ),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          minimumSize: _minTouchTarget,
          padding: const EdgeInsets.symmetric(
            horizontal: AppSpacing.md,
            vertical: AppSpacing.sm + 4,
          ),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(AppRadius.sm),
          ),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          minimumSize: _minTouchTarget,
        ),
      ),
      iconButtonTheme: IconButtonThemeData(
        style: IconButton.styleFrom(
          minimumSize: _minTouchTarget,
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(AppRadius.sm),
        ),
        contentPadding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.md,
          vertical: AppSpacing.sm + 6,
        ),
      ),
    );
  }
}
