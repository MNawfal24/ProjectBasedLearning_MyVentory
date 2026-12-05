import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

/// Token visual mengikuti design system StokKu/MyVentory untuk tampilan mobile.
class AppTheme {
  static const Color primary = Color(0xFF0061A4);
  static const Color brandBlue = Color(0xFF2196F3);
  static const Color secondary = Color(0xFF2196F3);
  static const Color blueTint = Color(0xFFEAF1FF);
  static const Color blueSoft = Color(0xFFD1E4FF);

  static const Color background = Color(0xFFF8F9FF);
  static const Color surface = Color(0xFFFFFFFF);
  static const Color textPrimary = Color(0xFF181C22);
  static const Color textSecondary = Color(0xFF404752);
  static const Color danger = Color(0xFFBA1A1A);
  static const Color warning = Color(0xFFB45309);
  static const Color success = Color(0xFF15803D);
  static const Color successContainer = Color(0xFFDCFCE7);
  static const Color onSuccessContainer = Color(0xFF14532D);

  static const Color surfaceAlt = Color(0xFFF1F3FC);
  static const Color border = Color(0xFFBFC7D4);

  static const Color darkBackground = Color(0xFF0F1419);
  static const Color darkSurface = Color(0xFF1C2026);
  static const Color darkSurfaceAlt = Color(0xFF262A30);
  static const Color darkTextPrimary = Color(0xFFDFE2EA);
  static const Color darkTextSecondary = Color(0xFFBFC7D4);
  static const Color darkBorder = Color(0xFF404752);

  static const double radius = 16;
  static const double radiusSmall = 12;

  static TextStyle _base(TextStyle style, {FontWeight? weight, Color? color}) {
    return GoogleFonts.mulish(
      textStyle: style,
      fontWeight: weight,
      color: color,
    );
  }

  static ThemeData get lightTheme {
    final base = ThemeData(
      useMaterial3: true,
      scaffoldBackgroundColor: background,
      colorScheme: ColorScheme.fromSeed(
        seedColor: primary,
        primary: primary,
        secondary: brandBlue,
        surface: surface,
        error: danger,
        surfaceContainerLowest: background,
      ),
      fontFamily: GoogleFonts.mulish().fontFamily,
    );

    return base.copyWith(
      textTheme: GoogleFonts.mulishTextTheme(base.textTheme).copyWith(
        headlineLarge: _base(base.textTheme.headlineLarge ?? const TextStyle(),
            weight: FontWeight.w800, color: textPrimary),
        headlineMedium: _base(
            base.textTheme.headlineMedium ?? const TextStyle(),
            weight: FontWeight.w700,
            color: textPrimary),
        headlineSmall: _base(base.textTheme.headlineSmall ?? const TextStyle(),
            weight: FontWeight.w700, color: textPrimary),
        titleLarge: _base(base.textTheme.titleLarge ?? const TextStyle(),
            weight: FontWeight.w700, color: textPrimary),
        titleMedium: _base(base.textTheme.titleMedium ?? const TextStyle(),
            weight: FontWeight.w700, color: textPrimary),
        bodyLarge: _base(base.textTheme.bodyLarge ?? const TextStyle(),
            color: textPrimary),
        bodyMedium: _base(base.textTheme.bodyMedium ?? const TextStyle(),
            color: textPrimary),
        bodySmall: _base(base.textTheme.bodySmall ?? const TextStyle(),
            color: textSecondary),
        labelLarge: _base(base.textTheme.labelLarge ?? const TextStyle(),
            weight: FontWeight.w600, color: textPrimary),
      ),
      appBarTheme: const AppBarTheme(
        backgroundColor: background,
        foregroundColor: textPrimary,
        elevation: 0,
        centerTitle: false,
      ),
      cardTheme: CardThemeData(
        color: surface,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(radius),
        ),
      ),
      dividerTheme: const DividerThemeData(color: Color(0x1ABFC7D4)),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: surface,
        contentPadding:
            const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(radiusSmall),
          borderSide: BorderSide.none,
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(radiusSmall),
          borderSide: BorderSide(color: border.withValues(alpha: 0.6)),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(radiusSmall),
          borderSide: const BorderSide(color: brandBlue, width: 1.5),
        ),
      ),
    );
  }

  static ThemeData get darkTheme {
    final base = ThemeData(
      useMaterial3: true,
      brightness: Brightness.dark,
      scaffoldBackgroundColor: darkBackground,
      colorScheme: ColorScheme.fromSeed(
        seedColor: primary,
        brightness: Brightness.dark,
        primary: Color(0xFF9ECAFF),
        secondary: brandBlue,
        surface: darkSurface,
        surfaceContainerLowest: darkBackground,
      ),
      fontFamily: GoogleFonts.mulish().fontFamily,
    );

    return base.copyWith(
      textTheme: GoogleFonts.mulishTextTheme(base.textTheme).copyWith(
        headlineLarge: _base(base.textTheme.headlineLarge ?? const TextStyle(),
            weight: FontWeight.w800, color: darkTextPrimary),
        headlineMedium: _base(
            base.textTheme.headlineMedium ?? const TextStyle(),
            weight: FontWeight.w700,
            color: darkTextPrimary),
        headlineSmall: _base(base.textTheme.headlineSmall ?? const TextStyle(),
            weight: FontWeight.w700, color: darkTextPrimary),
        titleLarge: _base(base.textTheme.titleLarge ?? const TextStyle(),
            weight: FontWeight.w700, color: darkTextPrimary),
        titleMedium: _base(base.textTheme.titleMedium ?? const TextStyle(),
            weight: FontWeight.w700, color: darkTextPrimary),
        bodyLarge: _base(base.textTheme.bodyLarge ?? const TextStyle(),
            color: darkTextPrimary),
        bodyMedium: _base(base.textTheme.bodyMedium ?? const TextStyle(),
            color: darkTextPrimary),
        bodySmall: _base(base.textTheme.bodySmall ?? const TextStyle(),
            color: darkTextSecondary),
        labelLarge: _base(base.textTheme.labelLarge ?? const TextStyle(),
            weight: FontWeight.w600, color: darkTextPrimary),
      ),
      appBarTheme: const AppBarTheme(
        backgroundColor: darkBackground,
        foregroundColor: darkTextPrimary,
        elevation: 0,
        centerTitle: false,
      ),
      cardTheme: CardThemeData(
        color: darkSurface,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(radius),
        ),
      ),
      dividerTheme: const DividerThemeData(color: Color(0x33404752)),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: darkSurface,
        contentPadding:
            const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(radiusSmall),
          borderSide: BorderSide.none,
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(radiusSmall),
          borderSide: const BorderSide(color: darkBorder),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(radiusSmall),
          borderSide: const BorderSide(color: brandBlue, width: 1.5),
        ),
      ),
    );
  }
}

/// Warna adaptif yang mengikuti mode terang/gelap tema aktif.
extension AppThemeContext on BuildContext {
  bool get isDarkMode => Theme.of(this).brightness == Brightness.dark;

  Color get appTextPrimary =>
      isDarkMode ? AppTheme.darkTextPrimary : AppTheme.textPrimary;

  Color get appTextSecondary =>
      isDarkMode ? AppTheme.darkTextSecondary : AppTheme.textSecondary;

  Color get appSurface => isDarkMode ? AppTheme.darkSurface : AppTheme.surface;

  Color get appSurfaceAlt =>
      isDarkMode ? AppTheme.darkSurfaceAlt : AppTheme.surfaceAlt;

  Color get appBorder => isDarkMode ? AppTheme.darkBorder : AppTheme.border;

  Color get appBlueTint => isDarkMode
      ? AppTheme.brandBlue.withValues(alpha: 0.16)
      : AppTheme.blueTint;

  Color get appBlueSoft => isDarkMode
      ? AppTheme.brandBlue.withValues(alpha: 0.28)
      : AppTheme.blueSoft;

  List<Color> get appPageGradient => isDarkMode
      ? const [AppTheme.darkBackground, AppTheme.darkSurface]
      : const [AppTheme.background, AppTheme.background];
}
