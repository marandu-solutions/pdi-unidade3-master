import 'package:flutter/material.dart';

import '../models/cbir_models.dart';
import '../theme/app_theme.dart';

class ResultCard extends StatefulWidget {
  const ResultCard({
    super.key,
    required this.item,
    required this.imageUrl,
    required this.approach,
    required this.onTap,
  });

  final SearchResultItem item;
  final String imageUrl;
  final String approach;
  final VoidCallback onTap;

  @override
  State<ResultCard> createState() => _ResultCardState();
}

class _ResultCardState extends State<ResultCard> {
  bool _hovered = false;

  @override
  Widget build(BuildContext context) {
    final palette = context.studio;
    final isTop1 = widget.item.rank == 1;
    final approachAccent = widget.approach == 'traditional'
        ? palette.emerald
        : palette.violet;
    final badgeColor = isTop1 ? palette.amber : approachAccent;
    final pct = (widget.item.score * 100).clamp(0.0, 100.0);

    return MouseRegion(
      cursor: SystemMouseCursors.click,
      onEnter: (_) => setState(() => _hovered = true),
      onExit: (_) => setState(() => _hovered = false),
      child: GestureDetector(
        onTap: widget.onTap,
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 180),
          curve: Curves.easeOut,
          transform: Matrix4.translationValues(0, _hovered ? -3 : 0, 0),
          decoration: BoxDecoration(
            color: palette.surface,
            borderRadius: BorderRadius.circular(16),
            border: Border.all(
              color: _hovered
                  ? badgeColor
                  : (isTop1
                      ? palette.amber.withValues(alpha: 0.55)
                      : palette.border),
              width: _hovered || isTop1 ? 1.5 : 1.0,
            ),
            boxShadow: _hovered
                ? [
                    BoxShadow(
                      color: badgeColor.withValues(alpha: 0.18),
                      blurRadius: 18,
                      offset: const Offset(0, 8),
                    ),
                  ]
                : null,
          ),
          clipBehavior: Clip.antiAlias,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Expanded(
                child: Container(
                  color: palette.surfaceElevated,
                  child: Stack(
                    fit: StackFit.expand,
                    children: [
                      Padding(
                        padding: const EdgeInsets.all(8),
                        child: Image.network(
                          widget.imageUrl,
                          fit: BoxFit.contain,
                          loadingBuilder: (_, child, progress) {
                            if (progress == null) return child;
                            return Center(
                              child: SizedBox(
                                width: 22,
                                height: 22,
                                child: CircularProgressIndicator(
                                  strokeWidth: 2,
                                  color: approachAccent,
                                ),
                              ),
                            );
                          },
                          errorBuilder: (_, _, _) => Icon(
                            Icons.broken_image_outlined,
                            color: palette.mutedText,
                          ),
                        ),
                      ),
                      Positioned(
                        top: 8,
                        left: 8,
                        child: Container(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 8,
                            vertical: 4,
                          ),
                          decoration: BoxDecoration(
                            color: badgeColor,
                            borderRadius: BorderRadius.circular(999),
                          ),
                          child: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              if (isTop1) ...[
                                const Icon(
                                  Icons.emoji_events,
                                  size: 12,
                                  color: Colors.black,
                                ),
                                const SizedBox(width: 4),
                              ],
                              Text(
                                '#${widget.item.rank}',
                                style: AppTheme.monoStyle(
                                  fontSize: 11,
                                  fontWeight: FontWeight.w700,
                                  color: isTop1 ? Colors.black : Colors.white,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                      if (widget.item.label.isNotEmpty)
                        Positioned(
                          top: 8,
                          right: 8,
                          child: Container(
                            padding: const EdgeInsets.symmetric(
                              horizontal: 8,
                              vertical: 4,
                            ),
                            decoration: BoxDecoration(
                              color: palette.canvas.withValues(alpha: 0.86),
                              borderRadius: BorderRadius.circular(999),
                              border: Border.all(color: palette.border),
                            ),
                            child: Text(
                              widget.item.label,
                              style: AppTheme.monoStyle(
                                fontSize: 10,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ),
                        ),
                    ],
                  ),
                ),
              ),
              Padding(
                padding: const EdgeInsets.all(12),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      widget.item.filename,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: Theme.of(context).textTheme.titleSmall,
                    ),
                    const SizedBox(height: 8),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text(
                          '${pct.toStringAsFixed(1)}%',
                          style: AppTheme.monoStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w700,
                            color: badgeColor,
                          ),
                        ),
                        Text(
                          'd=${widget.item.distance.toStringAsFixed(3)}',
                          style: AppTheme.monoStyle(
                            fontSize: 10.5,
                            color: palette.mutedText,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    ClipRRect(
                      borderRadius: BorderRadius.circular(999),
                      child: LinearProgressIndicator(
                        value: (pct / 100.0).clamp(0.0, 1.0),
                        minHeight: 6,
                        backgroundColor: palette.border,
                        valueColor: AlwaysStoppedAnimation<Color>(badgeColor),
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

Future<void> showResultDetailDialog({
  required BuildContext context,
  required SearchResultItem item,
  required String imageUrl,
  required String approach,
}) {
  final palette = context.studio;
  final accent = approach == 'traditional' ? palette.emerald : palette.violet;
  final pct = (item.score * 100).clamp(0.0, 100.0);

  return showDialog<void>(
    context: context,
    builder: (ctx) {
      return Dialog(
        backgroundColor: palette.surface,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(20),
          side: BorderSide(color: palette.border),
        ),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 520),
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Row(
                  children: [
                    Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 10,
                        vertical: 4,
                      ),
                      decoration: BoxDecoration(
                        color: accent.withValues(alpha: 0.16),
                        borderRadius: BorderRadius.circular(999),
                        border: Border.all(color: accent),
                      ),
                      child: Text(
                        'Rank #${item.rank}',
                        style: AppTheme.monoStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.w700,
                          color: accent,
                        ),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        item.filename,
                        overflow: TextOverflow.ellipsis,
                        style: Theme.of(ctx).textTheme.titleMedium,
                      ),
                    ),
                    IconButton(
                      onPressed: () => Navigator.of(ctx).pop(),
                      icon: const Icon(Icons.close),
                    ),
                  ],
                ),
                const SizedBox(height: 14),
                Container(
                  height: 240,
                  decoration: BoxDecoration(
                    color: palette.surfaceElevated,
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(color: palette.border),
                  ),
                  padding: const EdgeInsets.all(12),
                  child: Image.network(imageUrl, fit: BoxFit.contain),
                ),
                const SizedBox(height: 16),
                Wrap(
                  spacing: 10,
                  runSpacing: 10,
                  children: [
                    _MetaTile(
                      label: 'Classe (RF07)',
                      value: item.label.isEmpty ? 'sem rótulo' : item.label,
                    ),
                    _MetaTile(
                      label: 'Similaridade',
                      value: '${pct.toStringAsFixed(2)}% (${item.score.toStringAsFixed(4)})',
                    ),
                    _MetaTile(
                      label: 'Distância Cosseno',
                      value: item.distance.toStringAsFixed(6),
                    ),
                    _MetaTile(
                      label: 'Dimensões',
                      value: '${item.width} × ${item.height} px',
                    ),
                    _MetaTile(
                      label: 'Abordagem',
                      value: approach == 'traditional'
                          ? 'Tradicional (34d)'
                          : 'DINOv2 (384d)',
                    ),
                    _MetaTile(
                      label: 'ID na Coleção',
                      value: item.imageId.length > 14
                          ? '${item.imageId.substring(0, 14)}…'
                          : item.imageId,
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
      );
    },
  );
}

class _MetaTile extends StatelessWidget {
  const _MetaTile({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final palette = context.studio;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(
        color: palette.surfaceElevated,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: palette.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            label,
            style: Theme.of(context).textTheme.labelSmall?.copyWith(
                  color: palette.mutedText,
                ),
          ),
          const SizedBox(height: 2),
          Text(
            value,
            style: AppTheme.monoStyle(
              fontSize: 12,
              fontWeight: FontWeight.w600,
            ),
          ),
        ],
      ),
    );
  }
}
