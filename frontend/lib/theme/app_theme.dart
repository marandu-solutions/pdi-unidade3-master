import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

@immutable
class StudioPalette extends ThemeExtension<StudioPalette> {
  const StudioPalette({
    required this.canvas,
    required this.surface,
    required this.surfaceElevated,
    required this.border,
    required this.cyan,
    required this.emerald,
    required this.violet,
    required this.amber,
    required this.mutedText,
    required this.gridLine,
  });

  final Color canvas;
  final Color surface;
  final Color surfaceElevated;
  final Color border;
  final Color cyan;
  final Color emerald;
  final Color violet;
  final Color amber;
  final Color mutedText;
  final Color gridLine;

  static const dark = StudioPalette(
    canvas: Color(0xFF0A0E17),
    surface: Color(0xFF111827),
    surfaceElevated: Color(0xFF161F32),
    border: Color(0xFF243047),
    cyan: Color(0xFF22D3EE),
    emerald: Color(0xFF10B981),
    violet: Color(0xFFA855F7),
    amber: Color(0xFFF59E0B),
    mutedText: Color(0xFF94A3B8),
    gridLine: Color(0xFF1E293B),
  );

  static const light = StudioPalette(
    canvas: Color(0xFFF4F7FB),
    surface: Color(0xFFFFFFFF),
    surfaceElevated: Color(0xFFEDF2F8),
    border: Color(0xFFD5DFEC),
    cyan: Color(0xFF0891B2),
    emerald: Color(0xFF059669),
    violet: Color(0xFF7C3AED),
    amber: Color(0xFFD97706),
    mutedText: Color(0xFF475569),
    gridLine: Color(0xFFE2E8F0),
  );

  @override
  StudioPalette copyWith({
    Color? canvas,
    Color? surface,
    Color? surfaceElevated,
    Color? border,
    Color? cyan,
    Color? emerald,
    Color? violet,
    Color? amber,
    Color? mutedText,
    Color? gridLine,
  }) {
    return StudioPalette(
      canvas: canvas ?? this.canvas,
      surface: surface ?? this.surface,
      surfaceElevated: surfaceElevated ?? this.surfaceElevated,
      border: border ?? this.border,
      cyan: cyan ?? this.cyan,
      emerald: emerald ?? this.emerald,
      violet: violet ?? this.violet,
      amber: amber ?? this.amber,
      mutedText: mutedText ?? this.mutedText,
      gridLine: gridLine ?? this.gridLine,
    );
  }

  @override
  StudioPalette lerp(ThemeExtension<StudioPalette>? other, double t) {
    if (other is! StudioPalette) return this;
    return StudioPalette(
      canvas: Color.lerp(canvas, other.canvas, t)!,
      surface: Color.lerp(surface, other.surface, t)!,
      surfaceElevated: Color.lerp(surfaceElevated, other.surfaceElevated, t)!,
      border: Color.lerp(border, other.border, t)!,
      cyan: Color.lerp(cyan, other.cyan, t)!,
      emerald: Color.lerp(emerald, other.emerald, t)!,
      violet: Color.lerp(violet, other.violet, t)!,
      amber: Color.lerp(amber, other.amber, t)!,
      mutedText: Color.lerp(mutedText, other.mutedText, t)!,
      gridLine: Color.lerp(gridLine, other.gridLine, t)!,
    );
  }
}

extension StudioPaletteContext on BuildContext {
  StudioPalette get studio =>
      Theme.of(this).extension<StudioPalette>() ?? StudioPalette.dark;
}

class AppTheme {
  static TextStyle monoStyle({
    double fontSize = 12,
    FontWeight fontWeight = FontWeight.w500,
    Color? color,
  }) {
    return GoogleFonts.jetBrainsMono(
      fontSize: fontSize,
      fontWeight: fontWeight,
      color: color,
    );
  }

  static TextStyle displayStyle({
    double fontSize = 20,
    FontWeight fontWeight = FontWeight.w700,
    Color? color,
    double? letterSpacing,
  }) {
    return GoogleFonts.spaceGrotesk(
      fontSize: fontSize,
      fontWeight: fontWeight,
      color: color,
      letterSpacing: letterSpacing,
    );
  }

  static ThemeData dark() => _buildTheme(Brightness.dark, StudioPalette.dark);

  static ThemeData light() =>
      _buildTheme(Brightness.light, StudioPalette.light);

  static ThemeData _buildTheme(Brightness brightness, StudioPalette palette) {
    final isDark = brightness == Brightness.dark;
    final baseText = isDark
        ? ThemeData.dark().textTheme
        : ThemeData.light().textTheme;
    final textTheme = GoogleFonts.interTextTheme(baseText).copyWith(
      headlineSmall: GoogleFonts.spaceGrotesk(
        fontWeight: FontWeight.w700,
        fontSize: 22,
      ),
      titleLarge: GoogleFonts.spaceGrotesk(
        fontWeight: FontWeight.w700,
        fontSize: 18,
      ),
      titleMedium: GoogleFonts.spaceGrotesk(
        fontWeight: FontWeight.w600,
        fontSize: 15,
      ),
      titleSmall: GoogleFonts.spaceGrotesk(
        fontWeight: FontWeight.w600,
        fontSize: 13.5,
      ),
    );

    final colorScheme = ColorScheme.fromSeed(
      seedColor: palette.cyan,
      brightness: brightness,
      primary: palette.cyan,
      secondary: palette.emerald,
      tertiary: palette.violet,
      surface: palette.surface,
    );

    return ThemeData(
      useMaterial3: true,
      brightness: brightness,
      colorScheme: colorScheme,
      scaffoldBackgroundColor: palette.canvas,
      textTheme: textTheme,
      extensions: [palette],
      cardTheme: CardThemeData(
        color: palette.surface.withValues(alpha: isDark ? 0.92 : 0.98),
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: BorderSide(color: palette.border),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: palette.surfaceElevated,
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(color: palette.border),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(color: palette.border),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(color: palette.cyan, width: 1.5),
        ),
      ),
      sliderTheme: SliderThemeData(
        activeTrackColor: palette.cyan,
        inactiveTrackColor: palette.border,
        thumbColor: palette.cyan,
        overlayColor: palette.cyan.withValues(alpha: 0.18),
        valueIndicatorColor: palette.surfaceElevated,
        valueIndicatorTextStyle: monoStyle(
          fontSize: 12,
          color: isDark ? Colors.white : Colors.black87,
        ),
      ),
      dividerTheme: DividerThemeData(color: palette.border, thickness: 1),
    );
  }
}
