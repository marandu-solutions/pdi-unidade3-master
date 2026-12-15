import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/material.dart';

import '../models/cbir_models.dart';
import '../theme/app_theme.dart';

enum InspectorViewMode { split, overlay, mask }

class SegmentationInspector extends StatefulWidget {
  const SegmentationInspector({
    super.key,
    required this.response,
  });

  final SearchResponse response;

  @override
  State<SegmentationInspector> createState() => _SegmentationInspectorState();
}

class _SegmentationInspectorState extends State<SegmentationInspector> {
  InspectorViewMode _viewMode = InspectorViewMode.split;
  double _splitFraction = 0.52;

  Uint8List? _decode(String? b64) {
    if (b64 == null || b64.isEmpty) return null;
    try {
      return base64Decode(b64);
    } catch (_) {
      return null;
    }
  }

  @override
  Widget build(BuildContext context) {
    final palette = context.studio;
    final overlayBytes = _decode(widget.response.segmentationOverlayB64);
    final maskBytes = _decode(widget.response.segmentationMaskB64);

    if (overlayBytes == null && maskBytes == null) {
      return const SizedBox.shrink();
    }

    final meta = widget.response.segmentationMeta;
    final blocks = widget.response.descriptorBlocks ?? const {};

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Container(
                  padding: const EdgeInsets.all(7),
                  decoration: BoxDecoration(
                    color: palette.emerald.withValues(alpha: 0.14),
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(
                      color: palette.emerald.withValues(alpha: 0.45),
                    ),
                  ),
                  child: Icon(
                    Icons.auto_fix_high,
                    size: 16,
                    color: palette.emerald,
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Segmentação & Descritores (RN04)',
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                      if (meta != null)
                        Text(
                          '${meta.methodUsed} • Área ${(meta.foregroundRatio * 100).toStringAsFixed(1)}%',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: AppTheme.monoStyle(
                            fontSize: 10.5,
                            color: palette.mutedText,
                          ),
                        ),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            SegmentedButton<InspectorViewMode>(
              showSelectedIcon: false,
              style: const ButtonStyle(
                visualDensity: VisualDensity.compact,
                tapTargetSize: MaterialTapTargetSize.shrinkWrap,
              ),
              segments: const [
                ButtonSegment(
                  value: InspectorViewMode.split,
                  label: Text('Split'),
                ),
                ButtonSegment(
                  value: InspectorViewMode.overlay,
                  label: Text('Contorno'),
                ),
                ButtonSegment(
                  value: InspectorViewMode.mask,
                  label: Text('Máscara'),
                ),
              ],
              selected: {_viewMode},
              onSelectionChanged: (v) => setState(() => _viewMode = v.first),
            ),
            const SizedBox(height: 12),
            Container(
              height: 210,
              width: double.infinity,
              decoration: BoxDecoration(
                color: palette.surfaceElevated,
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: palette.border),
              ),
              clipBehavior: Clip.antiAlias,
              child: _buildViewport(overlayBytes, maskBytes, palette),
            ),
            if (blocks.isNotEmpty) ...[
              const SizedBox(height: 14),
              _DescriptorBreakdownBar(blocks: blocks),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildViewport(
    Uint8List? overlayBytes,
    Uint8List? maskBytes,
    StudioPalette palette,
  ) {
    if (_viewMode == InspectorViewMode.overlay || maskBytes == null) {
      return Stack(
        fit: StackFit.expand,
        children: [
          if (overlayBytes != null)
            Padding(
              padding: const EdgeInsets.all(10),
              child: Image.memory(overlayBytes, fit: BoxFit.contain),
            ),
          _tag('CONTORNO & ROI', Alignment.topLeft, palette.emerald, palette),
        ],
      );
    }

    if (_viewMode == InspectorViewMode.mask || overlayBytes == null) {
      return Stack(
        fit: StackFit.expand,
        children: [
          Padding(
            padding: const EdgeInsets.all(10),
            child: Image.memory(maskBytes, fit: BoxFit.contain),
          ),
          _tag('MÁSCARA BINÁRIA', Alignment.topRight, palette.cyan, palette),
        ],
      );
    }

    return Stack(
      fit: StackFit.expand,
      children: [
        Center(
          child: AspectRatio(
            aspectRatio: 1.0,
            child: LayoutBuilder(
              builder: (context, constraints) {
                final width = constraints.maxWidth;
                void updateSplit(Offset localPos) {
                  if (width <= 0) return;
                  setState(() {
                    _splitFraction = (localPos.dx / width).clamp(0.08, 0.92);
                  });
                }

                final dividerX = width * _splitFraction;
                return GestureDetector(
                  behavior: HitTestBehavior.opaque,
                  onTapDown: (d) => updateSplit(d.localPosition),
                  onHorizontalDragUpdate: (d) => updateSplit(d.localPosition),
                  child: Stack(
                    fit: StackFit.expand,
                    children: [
                      Image.memory(maskBytes, fit: BoxFit.contain),
                      ClipRect(
                        clipper: _HorizontalSplitClipper(_splitFraction),
                        child: Image.memory(overlayBytes, fit: BoxFit.contain),
                      ),
                      Positioned(
                        left: dividerX - 1,
                        top: 0,
                        bottom: 0,
                        child: Container(
                          width: 2,
                          color: palette.cyan,
                        ),
                      ),
                      Positioned(
                        left: dividerX - 15,
                        top: 0,
                        bottom: 0,
                        child: Center(
                          child: Container(
                            width: 30,
                            height: 30,
                            decoration: BoxDecoration(
                              color: palette.surface,
                              shape: BoxShape.circle,
                              border:
                                  Border.all(color: palette.cyan, width: 1.8),
                              boxShadow: [
                                BoxShadow(
                                  color: palette.cyan.withValues(alpha: 0.35),
                                  blurRadius: 10,
                                ),
                              ],
                            ),
                            child: Icon(
                              Icons.compare_arrows,
                              size: 16,
                              color: palette.cyan,
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                );
              },
            ),
          ),
        ),
        _tag('CONTORNO', Alignment.topLeft, palette.emerald, palette),
        _tag('MÁSCARA', Alignment.topRight, palette.cyan, palette),
        Positioned(
          bottom: 6,
          left: 0,
          right: 0,
          child: Center(
            child: IgnorePointer(
              child: Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 10,
                  vertical: 3,
                ),
                decoration: BoxDecoration(
                  color: palette.canvas.withValues(alpha: 0.80),
                  borderRadius: BorderRadius.circular(999),
                ),
                child: Text(
                  'Arraste para comparar',
                  style: AppTheme.monoStyle(
                    fontSize: 10,
                    color: palette.mutedText,
                  ),
                ),
              ),
            ),
          ),
        ),
      ],
    );
  }

  Widget _tag(
    String text,
    Alignment alignment,
    Color color,
    StudioPalette palette,
  ) {
    return Align(
      alignment: alignment,
      child: Padding(
        padding: const EdgeInsets.all(8),
        child: IgnorePointer(
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 3),
            decoration: BoxDecoration(
              color: palette.canvas.withValues(alpha: 0.84),
              borderRadius: BorderRadius.circular(6),
              border: Border.all(color: color.withValues(alpha: 0.65)),
            ),
            child: Text(
              text,
              style: AppTheme.monoStyle(
                fontSize: 9.5,
                fontWeight: FontWeight.w700,
                color: color,
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _HorizontalSplitClipper extends CustomClipper<Rect> {
  const _HorizontalSplitClipper(this.fraction);

  final double fraction;

  @override
  Rect getClip(Size size) {
    return Rect.fromLTWH(0, 0, size.width * fraction, size.height);
  }

  @override
  bool shouldReclip(covariant _HorizontalSplitClipper oldClipper) {
    return oldClipper.fraction != fraction;
  }
}

class _DescriptorBreakdownBar extends StatelessWidget {
  const _DescriptorBreakdownBar({required this.blocks});

  final Map<String, int> blocks;

  @override
  Widget build(BuildContext context) {
    final palette = context.studio;
    final total = blocks.values.fold<int>(0, (acc, v) => acc + v);
    if (total <= 0) return const SizedBox.shrink();

    final specs = <String, ({String label, Color color})>{
      'boundary_region': (label: 'Fronteira/Região', color: palette.cyan),
      'signature_moments': (label: 'Assinatura', color: palette.amber),
      'hu_moments': (label: 'Hu', color: palette.emerald),
      'texture_statistical': (label: 'Text. Estatística', color: palette.violet),
      'texture_cooccurrence': (
        label: 'Coocorrência (GLCM)',
        color: const Color(0xFFF43F5E),
      ),
    };

    final entries = blocks.entries.toList();

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Flexible(
              child: Text(
                'Composição dos Descritores',
                overflow: TextOverflow.ellipsis,
                style: Theme.of(context).textTheme.labelMedium,
              ),
            ),
            const SizedBox(width: 8),
            Text(
              '${total}d L2-normalizado',
              style: AppTheme.monoStyle(
                fontSize: 10.5,
                color: palette.emerald,
                fontWeight: FontWeight.w600,
              ),
            ),
          ],
        ),
        const SizedBox(height: 6),
        ClipRRect(
          borderRadius: BorderRadius.circular(999),
          child: SizedBox(
            height: 9,
            child: Row(
              children: entries.map((e) {
                final color = specs[e.key]?.color ?? palette.cyan;
                return Expanded(
                  flex: e.value.clamp(1, 100),
                  child: Container(
                    margin: const EdgeInsets.only(right: 1.5),
                    color: color,
                  ),
                );
              }).toList(),
            ),
          ),
        ),
        const SizedBox(height: 8),
        Wrap(
          spacing: 10,
          runSpacing: 5,
          children: entries.map((e) {
            final spec = specs[e.key];
            final color = spec?.color ?? palette.cyan;
            final label = spec?.label ?? e.key;
            return Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  width: 8,
                  height: 8,
                  decoration: BoxDecoration(
                    color: color,
                    shape: BoxShape.circle,
                  ),
                ),
                const SizedBox(width: 4),
                Text(
                  '$label (${e.value}d)',
                  style: AppTheme.monoStyle(
                    fontSize: 10.5,
                    color: palette.mutedText,
                  ),
                ),
              ],
            );
          }).toList(),
        ),
      ],
    );
  }
}
