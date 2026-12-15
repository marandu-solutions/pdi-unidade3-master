import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';

import 'package:cbir_frontend/main.dart';
import 'package:cbir_frontend/models/cbir_models.dart';
import 'package:cbir_frontend/theme/app_theme.dart';
import 'package:cbir_frontend/widgets/segmentation_inspector.dart';

// PNG 1x1 transparente válido para testar decodificação base64 sem I/O
const _tinyPngBase64 =
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==';

void main() {
  setUpAll(() {
    GoogleFonts.config.allowRuntimeFetching = false;
  });

  testWidgets('Renderiza OpticLab CBIR, modos de extração e alternância de tema', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(const CbirApp(autoLoadOnInit: false));
    await tester.pump(const Duration(milliseconds: 500));

    expect(find.text('OpticLab CBIR'), findsOneWidget);
    expect(find.text('Tradicional'), findsOneWidget);
    expect(find.text('DINOv2'), findsOneWidget);
    expect(find.text('Comparar'), findsOneWidget);
    expect(find.text('Buscar Similares'), findsOneWidget);

    // Alterna para o modo Comparar
    await tester.tap(find.text('Comparar'));
    await tester.pump(const Duration(milliseconds: 200));
    expect(find.text('Comparar Abordagens'), findsOneWidget);

    // Alterna tema escuro -> claro
    await tester.tap(find.byIcon(Icons.light_mode_outlined));
    await tester.pump(const Duration(milliseconds: 200));
    expect(find.byIcon(Icons.dark_mode_outlined), findsOneWidget);
  });

  testWidgets('SegmentationInspector alterna abas e exibe blocos descritores', (
    WidgetTester tester,
  ) async {
    const fakeResponse = SearchResponse(
      collectionId: 'default',
      approach: 'traditional',
      topK: 5,
      latencyMs: 12.4,
      queryMeta: QueryMeta(
        filename: 'query.png',
        width: 256,
        height: 256,
        vectorDim: 34,
      ),
      segmentationMaskB64: _tinyPngBase64,
      segmentationOverlayB64: _tinyPngBase64,
      segmentationMeta: SegmentationMeta(
        methodUsed: 'lab_border_otsu_morph',
        foregroundRatio: 0.28,
        bbox: [10, 20, 120, 140],
      ),
      descriptorBlocks: {
        'boundary_region': 4,
        'signature_moments': 4,
        'hu_moments': 7,
        'texture_statistical': 7,
        'texture_cooccurrence': 12,
      },
      results: [],
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: const Scaffold(
          body: SingleChildScrollView(
            child: SegmentationInspector(response: fakeResponse),
          ),
        ),
      ),
    );
    await tester.pump();

    expect(find.text('Split'), findsOneWidget);
    expect(find.text('Contorno'), findsOneWidget);
    expect(find.text('Máscara'), findsOneWidget);
    expect(find.text('34d L2-normalizado'), findsOneWidget);

    await tester.tap(find.text('Máscara'));
    await tester.pump();
    expect(find.text('MÁSCARA BINÁRIA'), findsOneWidget);

    expect(base64Decode(_tinyPngBase64).isNotEmpty, isTrue);
  });
}
