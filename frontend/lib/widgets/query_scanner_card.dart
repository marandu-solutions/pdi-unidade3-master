import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';

import '../theme/app_theme.dart';

class QueryScannerCard extends StatefulWidget {
  const QueryScannerCard({
    super.key,
    required this.queryBytes,
    required this.queryFilename,
    required this.searchMode,
    required this.isScanning,
    required this.onPickImage,
  });

  final Uint8List? queryBytes;
  final String? queryFilename;
  final String searchMode;
  final bool isScanning;
  final VoidCallback onPickImage;

  @override
  State<QueryScannerCard> createState() => _QueryScannerCardState();
}

class _QueryScannerCardState extends State<QueryScannerCard>
    with SingleTickerProviderStateMixin {
  late final AnimationController _scanController;

  @override
  void initState() {
    super.initState();
    _scanController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1450),
    );
    if (widget.isScanning) {
      _scanController.repeat(reverse: true);
    }
  }

  @override
  void didUpdateWidget(covariant QueryScannerCard oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.isScanning && !_scanController.isAnimating) {
      _scanController.repeat(reverse: true);
    } else if (!widget.isScanning && _scanController.isAnimating) {
      _scanController.stop();
      _scanController.reset();
    }
  }

  @override
  void dispose() {
    _scanController.dispose();
    super.dispose();
  }

  Color _beamColor(StudioPalette palette) {
    switch (widget.searchMode) {
      case 'traditional':
        return palette.emerald;
      case 'deep':
        return palette.violet;
      default:
        return palette.cyan;
    }
  }

  String _scanTelemetryLabel() {
    switch (widget.searchMode) {
      case 'traditional':
        return 'SEGMENTANDO EM CIE LAB + OTSU...';
      case 'deep':
        return 'INFERÊNCIA DINOv2 ViT-S/14...';
      default:
        return 'EXECUTANDO COMPARAÇÃO PARALELA...';
    }
  }

  @override
  Widget build(BuildContext context) {
    final palette = context.studio;
    final accent = _beamColor(palette);

    return InkWell(
      onTap: widget.isScanning ? null : widget.onPickImage,
      borderRadius: BorderRadius.circular(14),
      child: Container(
        height: 188,
        decoration: BoxDecoration(
          color: palette.surfaceElevated,
          borderRadius: BorderRadius.circular(14),
          border: Border.all(
            color: widget.queryBytes != null
                ? accent.withValues(alpha: 0.55)
                : palette.border,
            width: widget.queryBytes != null ? 1.4 : 1.0,
          ),
        ),
        clipBehavior: Clip.antiAlias,
        child: Stack(
          fit: StackFit.expand,
          children: [
            if (widget.queryBytes != null)
              Padding(
                padding: const EdgeInsets.fromLTRB(18, 16, 18, 44),
                child: Image.memory(widget.queryBytes!, fit: BoxFit.contain),
              )
            else
              Center(
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 20),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Container(
                        width: 52,
                        height: 52,
                        decoration: BoxDecoration(
                          color: palette.cyan.withValues(alpha: 0.12),
                          shape: BoxShape.circle,
                          border: Border.all(
                            color: palette.cyan.withValues(alpha: 0.35),
                          ),
                        ),
                        child: Icon(
                          Icons.center_focus_strong,
                          color: palette.cyan,
                          size: 26,
                        ),
                      )
                          .animate()
                          .scale(
                            begin: const Offset(0.92, 0.92),
                            end: const Offset(1.0, 1.0),
                            duration: 380.ms,
                          )
                          .fadeIn(),
                      const SizedBox(height: 12),
                      Text(
                        'Selecionar Imagem de Consulta',
                        style: Theme.of(context).textTheme.titleSmall,
                        textAlign: TextAlign.center,
                      ),
                      const SizedBox(height: 4),
                      Text(
                        'Suporta imagens externas à coleção (RF08)',
                        style: Theme.of(context).textTheme.bodySmall?.copyWith(
                              color: palette.mutedText,
                            ),
                        textAlign: TextAlign.center,
                      ),
                    ],
                  ),
                ),
              ),
            IgnorePointer(
              child: CustomPaint(
                painter: _ViewfinderBracketsPainter(
                  color: widget.queryBytes != null
                      ? accent
                      : palette.mutedText.withValues(alpha: 0.45),
                ),
              ),
            ),
            if (widget.queryFilename != null)
              Positioned(
                left: 10,
                bottom: 10,
                right: 10,
                child: Row(
                  children: [
                    Expanded(
                      child: Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 10,
                          vertical: 5,
                        ),
                        decoration: BoxDecoration(
                          color: palette.canvas.withValues(alpha: 0.84),
                          borderRadius: BorderRadius.circular(8),
                          border: Border.all(color: palette.border),
                        ),
                        child: Text(
                          widget.queryFilename!,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: AppTheme.monoStyle(fontSize: 11),
                        ),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 8,
                        vertical: 5,
                      ),
                      decoration: BoxDecoration(
                        color: accent.withValues(alpha: 0.16),
                        borderRadius: BorderRadius.circular(8),
                        border: Border.all(
                          color: accent.withValues(alpha: 0.55),
                        ),
                      ),
                      child: Text(
                        'Trocar',
                        style: AppTheme.monoStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.w600,
                          color: accent,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            if (widget.isScanning)
              AnimatedBuilder(
                animation: _scanController,
                builder: (context, _) {
                  final pos = _scanController.value;
                  return Stack(
                    fit: StackFit.expand,
                    children: [
                      ColoredBox(
                        color: palette.canvas.withValues(alpha: 0.35),
                      ),
                      FractionallySizedBox(
                        alignment: Alignment(0, pos * 2 - 1),
                        heightFactor: 0.14,
                        child: DecoratedBox(
                          decoration: BoxDecoration(
                            gradient: LinearGradient(
                              begin: Alignment.topCenter,
                              end: Alignment.bottomCenter,
                              colors: [
                                accent.withValues(alpha: 0.0),
                                accent.withValues(alpha: 0.45),
                                accent,
                                accent.withValues(alpha: 0.0),
                              ],
                              stops: const [0.0, 0.45, 0.52, 1.0],
                            ),
                          ),
                        ),
                      ),
                      Center(
                        child: Container(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 12,
                            vertical: 6,
                          ),
                          decoration: BoxDecoration(
                            color: palette.canvas.withValues(alpha: 0.90),
                            borderRadius: BorderRadius.circular(999),
                            border: Border.all(color: accent),
                          ),
                          child: Text(
                            _scanTelemetryLabel(),
                            style: AppTheme.monoStyle(
                              fontSize: 10.5,
                              fontWeight: FontWeight.w700,
                              color: accent,
                            ),
                          ),
                        ),
                      ),
                    ],
                  );
                },
              ),
          ],
        ),
      ),
    );
  }
}

class _ViewfinderBracketsPainter extends CustomPainter {
  const _ViewfinderBracketsPainter({required this.color});

  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    const inset = 10.0;
    const arm = 16.0;
    final paint = Paint()
      ..color = color
      ..strokeWidth = 2.0
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;

    final left = inset;
    final top = inset;
    final right = size.width - inset;
    final bottom = size.height - inset;

    final path = Path()
      ..moveTo(left, top + arm)
      ..lineTo(left, top)
      ..lineTo(left + arm, top)
      ..moveTo(right - arm, top)
      ..lineTo(right, top)
      ..lineTo(right, top + arm)
      ..moveTo(left, bottom - arm)
      ..lineTo(left, bottom)
      ..lineTo(left + arm, bottom)
      ..moveTo(right - arm, bottom)
      ..lineTo(right, bottom)
      ..lineTo(right, bottom - arm);

    canvas.drawPath(path, paint);
  }

  @override
  bool shouldRepaint(covariant _ViewfinderBracketsPainter oldDelegate) {
    return oldDelegate.color != color;
  }
}
