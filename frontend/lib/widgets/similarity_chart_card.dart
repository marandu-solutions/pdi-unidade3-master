import 'dart:math' as math;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../models/cbir_models.dart';
import '../theme/app_theme.dart';

class SimilarityChartCard extends StatelessWidget {
  const SimilarityChartCard({
    super.key,
    this.primaryResponse,
    this.traditionalResponse,
    this.deepResponse,
  });

  final SearchResponse? primaryResponse;
  final SearchResponse? traditionalResponse;
  final SearchResponse? deepResponse;

  ({double minY, double interval}) _computeAxisBounds(List<double> values) {
    if (values.isEmpty) return (minY: 0.0, interval: 20.0);
    final lowest = values.reduce(math.min);
    final rawFloor = ((lowest - 10.0) / 10.0).floor() * 10.0;
    final minY = rawFloor.clamp(0.0, 80.0);
    final interval = (100.0 - minY) > 50.0 ? 20.0 : 10.0;
    return (minY: minY, interval: interval);
  }

  @override
  Widget build(BuildContext context) {
    final isCompare = traditionalResponse != null && deepResponse != null;
    if (!isCompare &&
        (primaryResponse == null || primaryResponse!.results.isEmpty)) {
      return const SizedBox.shrink();
    }
    if (isCompare &&
        traditionalResponse!.results.isEmpty &&
        deepResponse!.results.isEmpty) {
      return const SizedBox.shrink();
    }

    final palette = context.studio;

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Wrap(
              spacing: 12,
              runSpacing: 8,
              alignment: WrapAlignment.spaceBetween,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(Icons.insights, size: 18, color: palette.cyan),
                    const SizedBox(width: 8),
                    Text(
                      isCompare
                          ? 'Curva Tradicional × DINOv2'
                          : 'Perfil de Similaridade Top-${primaryResponse!.results.length}',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                  ],
                ),
                if (isCompare)
                  Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      _LegendDot(
                        color: palette.emerald,
                        label: 'PDI',
                      ),
                      const SizedBox(width: 12),
                      _LegendDot(
                        color: palette.violet,
                        label: 'DINOv2',
                      ),
                    ],
                  ),
              ],
            ),
            const SizedBox(height: 16),
            SizedBox(
              height: 210,
              child: isCompare
                  ? _buildComparisonLineChart(context, palette)
                  : _buildSingleBarChart(context, palette, primaryResponse!),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildSingleBarChart(
    BuildContext context,
    StudioPalette palette,
    SearchResponse response,
  ) {
    final accent = response.approach == 'traditional'
        ? palette.emerald
        : palette.violet;
    final items = response.results;
    final scores = items
        .map((e) => (e.score * 100).clamp(0.0, 100.0))
        .toList();
    final bounds = _computeAxisBounds(scores);

    return BarChart(
      BarChartData(
        minY: bounds.minY,
        maxY: 100,
        gridData: FlGridData(
          show: true,
          drawVerticalLine: false,
          horizontalInterval: bounds.interval,
          getDrawingHorizontalLine: (_) => FlLine(
            color: palette.border.withValues(alpha: 0.7),
            strokeWidth: 0.8,
          ),
        ),
        borderData: FlBorderData(show: false),
        titlesData: FlTitlesData(
          topTitles: const AxisTitles(
            sideTitles: SideTitles(showTitles: false),
          ),
          rightTitles: const AxisTitles(
            sideTitles: SideTitles(showTitles: false),
          ),
          leftTitles: AxisTitles(
            sideTitles: SideTitles(
              showTitles: true,
              reservedSize: 40,
              interval: bounds.interval,
              getTitlesWidget: (val, _) => Text(
                '${val.toInt()}%',
                style: AppTheme.monoStyle(
                  fontSize: 10,
                  color: palette.mutedText,
                ),
              ),
            ),
          ),
          bottomTitles: AxisTitles(
            sideTitles: SideTitles(
              showTitles: true,
              getTitlesWidget: (val, _) {
                final idx = val.toInt();
                if (idx < 0 || idx >= items.length) {
                  return const SizedBox.shrink();
                }
                return Padding(
                  padding: const EdgeInsets.only(top: 6),
                  child: Text(
                    '#${items[idx].rank}',
                    style: AppTheme.monoStyle(
                      fontSize: 10.5,
                      color: idx == 0 ? palette.amber : palette.mutedText,
                      fontWeight: idx == 0 ? FontWeight.w700 : FontWeight.w500,
                    ),
                  ),
                );
              },
            ),
          ),
        ),
        barTouchData: BarTouchData(
          touchTooltipData: BarTouchTooltipData(
            getTooltipColor: (_) => palette.surfaceElevated,
            getTooltipItem: (group, _, rod, _) {
              final item = items[group.x];
              return BarTooltipItem(
                '#${item.rank} ${item.filename}\n${rod.toY.toStringAsFixed(1)}%',
                AppTheme.monoStyle(fontSize: 11, color: accent),
              );
            },
          ),
        ),
        barGroups: [
          for (var i = 0; i < items.length; i++)
            BarChartGroupData(
              x: i,
              barRods: [
                BarChartRodData(
                  toY: scores[i],
                  width: items.length > 8 ? 16 : 28,
                  borderRadius: const BorderRadius.vertical(
                    top: Radius.circular(6),
                  ),
                  gradient: LinearGradient(
                    begin: Alignment.bottomCenter,
                    end: Alignment.topCenter,
                    colors: [
                      (i == 0 ? palette.amber : accent).withValues(alpha: 0.55),
                      i == 0 ? palette.amber : accent,
                    ],
                  ),
                ),
              ],
            ),
        ],
      ),
      duration: const Duration(milliseconds: 450),
      curve: Curves.easeOutCubic,
    );
  }

  Widget _buildComparisonLineChart(
    BuildContext context,
    StudioPalette palette,
  ) {
    final tradItems = traditionalResponse!.results;
    final deepItems = deepResponse!.results;
    final maxRank = math.max(tradItems.length, deepItems.length);

    final tradSpots = [
      for (final item in tradItems)
        FlSpot(
          item.rank.toDouble(),
          (item.score * 100).clamp(0.0, 100.0),
        ),
    ];
    final deepSpots = [
      for (final item in deepItems)
        FlSpot(
          item.rank.toDouble(),
          (item.score * 100).clamp(0.0, 100.0),
        ),
    ];

    final allScores = [
      ...tradSpots.map((s) => s.y),
      ...deepSpots.map((s) => s.y),
    ];
    final bounds = _computeAxisBounds(allScores);

    return LineChart(
      LineChartData(
        minX: 1,
        maxX: math.max(2, maxRank).toDouble(),
        minY: bounds.minY,
        maxY: 100,
        gridData: FlGridData(
          show: true,
          drawVerticalLine: false,
          horizontalInterval: bounds.interval,
          getDrawingHorizontalLine: (_) => FlLine(
            color: palette.border.withValues(alpha: 0.7),
            strokeWidth: 0.8,
          ),
        ),
        borderData: FlBorderData(show: false),
        titlesData: FlTitlesData(
          topTitles: const AxisTitles(
            sideTitles: SideTitles(showTitles: false),
          ),
          rightTitles: const AxisTitles(
            sideTitles: SideTitles(showTitles: false),
          ),
          leftTitles: AxisTitles(
            sideTitles: SideTitles(
              showTitles: true,
              reservedSize: 40,
              interval: bounds.interval,
              getTitlesWidget: (val, _) => Text(
                '${val.toInt()}%',
                style: AppTheme.monoStyle(
                  fontSize: 10,
                  color: palette.mutedText,
                ),
              ),
            ),
          ),
          bottomTitles: AxisTitles(
            sideTitles: SideTitles(
              showTitles: true,
              interval: 1,
              getTitlesWidget: (val, _) => Padding(
                padding: const EdgeInsets.only(top: 6),
                child: Text(
                  '#${val.toInt()}',
                  style: AppTheme.monoStyle(
                    fontSize: 10.5,
                    color: palette.mutedText,
                  ),
                ),
              ),
            ),
          ),
        ),
        lineTouchData: LineTouchData(
          touchTooltipData: LineTouchTooltipData(
            getTooltipColor: (_) => palette.surfaceElevated,
            getTooltipItems: (spots) => spots.map((spot) {
              final isTrad = spot.barIndex == 0;
              return LineTooltipItem(
                '${isTrad ? "PDI" : "DINOv2"} #${spot.x.toInt()}: ${spot.y.toStringAsFixed(1)}%',
                AppTheme.monoStyle(
                  fontSize: 11,
                  color: isTrad ? palette.emerald : palette.violet,
                ),
              );
            }).toList(),
          ),
        ),
        lineBarsData: [
          LineChartBarData(
            spots: tradSpots,
            isCurved: true,
            color: palette.emerald,
            barWidth: 2.8,
            dotData: const FlDotData(show: true),
            belowBarData: BarAreaData(
              show: true,
              color: palette.emerald.withValues(alpha: 0.12),
            ),
          ),
          LineChartBarData(
            spots: deepSpots,
            isCurved: true,
            color: palette.violet,
            barWidth: 2.8,
            dotData: const FlDotData(show: true),
            belowBarData: BarAreaData(
              show: true,
              color: palette.violet.withValues(alpha: 0.12),
            ),
          ),
        ],
      ),
      duration: const Duration(milliseconds: 450),
      curve: Curves.easeOutCubic,
    );
  }
}

class _LegendDot extends StatelessWidget {
  const _LegendDot({required this.color, required this.label});

  final Color color;
  final String label;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 10,
          height: 10,
          decoration: BoxDecoration(color: color, shape: BoxShape.circle),
        ),
        const SizedBox(width: 6),
        Text(
          label,
          style: Theme.of(context).textTheme.labelMedium,
        ),
      ],
    );
  }
}
