import 'package:flutter/material.dart';

import '../theme/app_theme.dart';

class StudioBackground extends StatelessWidget {
  const StudioBackground({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    final palette = context.studio;
    final isDark = Theme.of(context).brightness == Brightness.dark;
    return DecoratedBox(
      decoration: BoxDecoration(color: palette.canvas),
      child: Stack(
        fit: StackFit.expand,
        children: [
          IgnorePointer(
            child: CustomPaint(
              painter: _OpticalGridPainter(
                gridColor: palette.gridLine.withValues(
                  alpha: isDark ? 0.50 : 0.65,
                ),
                cyanGlow: palette.cyan.withValues(alpha: isDark ? 0.10 : 0.08),
                violetGlow: palette.violet.withValues(
                  alpha: isDark ? 0.10 : 0.07,
                ),
              ),
            ),
          ),
          child,
        ],
      ),
    );
  }
}

class _OpticalGridPainter extends CustomPainter {
  const _OpticalGridPainter({
    required this.gridColor,
    required this.cyanGlow,
    required this.violetGlow,
  });

  final Color gridColor;
  final Color cyanGlow;
  final Color violetGlow;

  @override
  void paint(Canvas canvas, Size size) {
    final topLeftGlow = Paint()
      ..shader = RadialGradient(
        colors: [cyanGlow, Colors.transparent],
      ).createShader(
        Rect.fromCircle(
          center: Offset(size.width * 0.14, size.height * 0.12),
          radius: size.longestSide * 0.45,
        ),
      );
    canvas.drawRect(Offset.zero & size, topLeftGlow);

    final bottomRightGlow = Paint()
      ..shader = RadialGradient(
        colors: [violetGlow, Colors.transparent],
      ).createShader(
        Rect.fromCircle(
          center: Offset(size.width * 0.88, size.height * 0.86),
          radius: size.longestSide * 0.45,
        ),
      );
    canvas.drawRect(Offset.zero & size, bottomRightGlow);

    const step = 36.0;
    final linePaint = Paint()
      ..color = gridColor
      ..strokeWidth = 0.6;

    for (double x = 0; x <= size.width; x += step) {
      canvas.drawLine(Offset(x, 0), Offset(x, size.height), linePaint);
    }
    for (double y = 0; y <= size.height; y += step) {
      canvas.drawLine(Offset(0, y), Offset(size.width, y), linePaint);
    }
  }

  @override
  bool shouldRepaint(covariant _OpticalGridPainter oldDelegate) {
    return oldDelegate.gridColor != gridColor ||
        oldDelegate.cyanGlow != cyanGlow ||
        oldDelegate.violetGlow != violetGlow;
  }
}
