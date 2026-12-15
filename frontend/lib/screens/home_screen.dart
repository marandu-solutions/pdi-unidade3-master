import 'dart:math' as math;
import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';

import '../models/cbir_models.dart';
import '../services/cbir_api_client.dart';
import '../theme/app_theme.dart';
import '../widgets/collection_panel.dart';
import '../widgets/query_scanner_card.dart';
import '../widgets/result_card.dart';
import '../widgets/segmentation_inspector.dart';
import '../widgets/similarity_chart_card.dart';
import '../widgets/studio_background.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({
    super.key,
    this.apiClient,
    this.autoLoadOnInit = true,
    this.isDarkMode = true,
    this.onToggleTheme,
  });

  final CbirApiClient? apiClient;
  final bool autoLoadOnInit;
  final bool isDarkMode;
  final VoidCallback? onToggleTheme;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  late final CbirApiClient _api;
  final TextEditingController _collectionController =
      TextEditingController(text: 'default');
  final TextEditingController _uploadLabelController = TextEditingController();

  HealthStatus? _health;
  List<CollectionImageItem> _collectionImages = const [];
  SearchResponse? _singleResponse;
  SearchResponse? _compareTraditional;
  SearchResponse? _compareDeep;

  // 'traditional' | 'deep' | 'compare'
  String _searchMode = 'traditional';
  int _topK = 5;

  String? _queryFilename;
  Uint8List? _queryBytes;

  bool _loadingHealth = false;
  bool _loadingCollectionAction = false;
  bool _searching = false;
  String? _errorMessage;
  String? _statusMessage;

  @override
  void initState() {
    super.initState();
    _api = widget.apiClient ?? CbirApiClient();
    if (widget.autoLoadOnInit) {
      _refreshServerState();
    }
  }

  @override
  void dispose() {
    _collectionController.dispose();
    _uploadLabelController.dispose();
    super.dispose();
  }

  String get _activeCollectionId {
    final trimmed = _collectionController.text.trim();
    return trimmed.isEmpty ? 'default' : trimmed;
  }

  Future<void> _refreshServerState() async {
    setState(() {
      _loadingHealth = true;
      _errorMessage = null;
    });
    try {
      final health = await _api.checkHealth();
      final images = await _api.listImages(_activeCollectionId);
      if (!mounted) return;
      setState(() {
        _health = health;
        _collectionImages = images;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _health = null;
        _errorMessage = 'Sem conexão com o servidor (${_api.baseUrl}): $e';
      });
    } finally {
      if (mounted) {
        setState(() => _loadingHealth = false);
      }
    }
  }

  Future<void> _pickQueryImage() async {
    final file = await FilePicker.pickFile(type: FileType.image);
    if (file == null) return;
    final bytes = await file.readAsBytes();
    if (!mounted) return;
    if (bytes.isEmpty) {
      setState(() {
        _errorMessage = 'Não foi possível ler os bytes da imagem selecionada.';
      });
      return;
    }
    setState(() {
      _queryFilename = file.name;
      _queryBytes = bytes;
      _errorMessage = null;
    });
  }

  Future<void> _runSearch() async {
    if (_queryBytes == null || _queryFilename == null || _searching) return;
    setState(() {
      _searching = true;
      _errorMessage = null;
      _statusMessage = null;
    });
    try {
      if (_searchMode == 'compare') {
        final responses = await Future.wait([
          _api.search(
            collectionId: _activeCollectionId,
            approach: 'traditional',
            topK: _topK,
            filename: _queryFilename!,
            bytes: _queryBytes!,
          ),
          _api.search(
            collectionId: _activeCollectionId,
            approach: 'deep',
            topK: _topK,
            filename: _queryFilename!,
            bytes: _queryBytes!,
          ),
        ]);
        if (!mounted) return;
        setState(() {
          _singleResponse = null;
          _compareTraditional = responses[0];
          _compareDeep = responses[1];
        });
      } else {
        final resp = await _api.search(
          collectionId: _activeCollectionId,
          approach: _searchMode,
          topK: _topK,
          filename: _queryFilename!,
          bytes: _queryBytes!,
        );
        if (!mounted) return;
        setState(() {
          _singleResponse = resp;
          _compareTraditional = null;
          _compareDeep = null;
        });
      }
    } catch (e) {
      if (!mounted) return;
      setState(() => _errorMessage = 'Falha na consulta: $e');
    } finally {
      if (mounted) {
        setState(() => _searching = false);
      }
    }
  }

  Future<void> _uploadImagesToCollection() async {
    if (_loadingCollectionAction) return;
    final pickedFiles = await FilePicker.pickFiles(type: FileType.image);
    if (pickedFiles.isEmpty) return;

    final selected = <SelectedUploadFile>[];
    for (final file in pickedFiles) {
      final bytes = await file.readAsBytes();
      if (bytes.isNotEmpty) {
        selected.add(SelectedUploadFile(filename: file.name, bytes: bytes));
      }
    }
    if (selected.isEmpty) return;

    setState(() {
      _loadingCollectionAction = true;
      _errorMessage = null;
      _statusMessage = null;
    });
    try {
      final added = await _api.uploadImages(
        _activeCollectionId,
        selected,
        label: _uploadLabelController.text,
      );
      await _refreshServerState();
      if (!mounted) return;
      setState(() {
        _statusMessage =
            '$added imagem(ns) adicionada(s) e indexada(s) em "$_activeCollectionId".';
      });
    } catch (e) {
      if (!mounted) return;
      setState(() => _errorMessage = 'Erro ao enviar imagens: $e');
    } finally {
      if (mounted) {
        setState(() => _loadingCollectionAction = false);
      }
    }
  }

  Future<void> _seedSmokeDataset() async {
    if (_loadingCollectionAction) return;
    setState(() {
      _loadingCollectionAction = true;
      _errorMessage = null;
      _statusMessage = null;
    });
    try {
      final added = await _api.seedSmokeCollection(_activeCollectionId);
      await _refreshServerState();
      if (!mounted) return;
      setState(() {
        _statusMessage =
            'Mini-base demo carregada ($added imagens) na coleção "$_activeCollectionId".';
      });
    } catch (e) {
      if (!mounted) return;
      setState(() => _errorMessage = 'Erro ao carregar mini-base: $e');
    } finally {
      if (mounted) {
        setState(() => _loadingCollectionAction = false);
      }
    }
  }

  Future<void> _reindexCollection() async {
    if (_loadingCollectionAction) return;
    setState(() {
      _loadingCollectionAction = true;
      _errorMessage = null;
      _statusMessage = null;
    });
    try {
      final count = await _api.reindexCollection(_activeCollectionId);
      await _refreshServerState();
      if (!mounted) return;
      setState(() {
        _statusMessage =
            'Índices FAISS reconstruídos para $count imagem(ns) em "$_activeCollectionId".';
      });
    } catch (e) {
      if (!mounted) return;
      setState(() => _errorMessage = 'Erro ao reindexar coleção: $e');
    } finally {
      if (mounted) {
        setState(() => _loadingCollectionAction = false);
      }
    }
  }

  Color _modeAccent(StudioPalette palette) {
    switch (_searchMode) {
      case 'traditional':
        return palette.emerald;
      case 'deep':
        return palette.violet;
      default:
        return palette.cyan;
    }
  }

  Widget _buildStudioTopBar(StudioPalette palette) {
    final online = _health != null;
    final statusColor = online ? palette.emerald : const Color(0xFFEF4444);

    final brand = Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 40,
          height: 40,
          decoration: BoxDecoration(
            gradient: LinearGradient(
              colors: [palette.cyan, palette.violet],
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
            ),
            borderRadius: BorderRadius.circular(11),
          ),
          child: const Icon(
            Icons.hub_outlined,
            color: Colors.white,
            size: 21,
          ),
        ),
        const SizedBox(width: 12),
        Flexible(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'OpticLab CBIR',
                style: AppTheme.displayStyle(fontSize: 19),
              ),
              Text(
                'TAD0018 • PDI Tradicional × DINOv2 • FAISS',
                overflow: TextOverflow.ellipsis,
                style: AppTheme.monoStyle(
                  fontSize: 11,
                  color: palette.mutedText,
                ),
              ),
            ],
          ),
        ),
      ],
    );

    final actions = Wrap(
      spacing: 10,
      runSpacing: 8,
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
          decoration: BoxDecoration(
            color: statusColor.withValues(alpha: 0.12),
            borderRadius: BorderRadius.circular(999),
            border: Border.all(color: statusColor.withValues(alpha: 0.45)),
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Container(
                width: 8,
                height: 8,
                decoration: BoxDecoration(
                  color: statusColor,
                  shape: BoxShape.circle,
                ),
              ),
              const SizedBox(width: 8),
              Text(
                online
                    ? 'API Online • ${_health!.traditionalDim}d / ${_health!.deepDim}d • ${_collectionImages.length} imgs'
                    : (_loadingHealth ? 'Conectando...' : 'Servidor Offline'),
                style: AppTheme.monoStyle(
                  fontSize: 11,
                  fontWeight: FontWeight.w600,
                  color: statusColor,
                ),
              ),
            ],
          ),
        ),
        if (widget.onToggleTheme != null)
          IconButton.outlined(
            tooltip: widget.isDarkMode
                ? 'Alternar para Modo Claro (Projetor)'
                : 'Alternar para Modo Escuro (Estúdio)',
            onPressed: widget.onToggleTheme,
            icon: Icon(
              widget.isDarkMode
                  ? Icons.light_mode_outlined
                  : Icons.dark_mode_outlined,
              size: 19,
            ),
          ),
        IconButton.outlined(
          tooltip: 'Atualizar conexão e coleção',
          onPressed: _refreshServerState,
          icon: const Icon(Icons.refresh, size: 19),
        ),
      ],
    );

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
      decoration: BoxDecoration(
        color: palette.surface.withValues(alpha: 0.94),
        border: Border(bottom: BorderSide(color: palette.border)),
      ),
      child: LayoutBuilder(
        builder: (context, constraints) {
          if (constraints.maxWidth >= 760) {
            return Row(
              children: [
                Flexible(child: brand),
                const Spacer(),
                actions,
              ],
            );
          }
          return Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              brand,
              const SizedBox(height: 10),
              actions,
            ],
          );
        },
      ),
    );
  }

  Widget _buildLeftStudioPanel(StudioPalette palette) {
    final accent = _modeAccent(palette);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text(
                      'Laboratório de Consulta',
                      style: Theme.of(context).textTheme.titleLarge,
                    ),
                    Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 8,
                        vertical: 3,
                      ),
                      decoration: BoxDecoration(
                        color: accent.withValues(alpha: 0.14),
                        borderRadius: BorderRadius.circular(999),
                        border: Border.all(
                          color: accent.withValues(alpha: 0.45),
                        ),
                      ),
                      child: Text(
                        'RF02–RF08',
                        style: AppTheme.monoStyle(
                          fontSize: 10,
                          fontWeight: FontWeight.w700,
                          color: accent,
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: _collectionController,
                  decoration: InputDecoration(
                    labelText: 'Coleção ativa',
                    prefixIcon: const Icon(Icons.folder_outlined, size: 19),
                    isDense: true,
                    suffixIcon: IconButton(
                      tooltip: 'Sincronizar coleção',
                      onPressed: _refreshServerState,
                      icon: const Icon(Icons.sync, size: 19),
                    ),
                  ),
                ),
                const SizedBox(height: 12),
                QueryScannerCard(
                  queryBytes: _queryBytes,
                  queryFilename: _queryFilename,
                  searchMode: _searchMode,
                  isScanning: _searching,
                  onPickImage: _pickQueryImage,
                ),
                const SizedBox(height: 14),
                Text(
                  'Abordagem de Extração (RF03 / RF04)',
                  style: Theme.of(context).textTheme.labelLarge,
                ),
                const SizedBox(height: 8),
                _ApproachSelector(
                  selected: _searchMode,
                  onSelect: (mode) => setState(() => _searchMode = mode),
                ),
                const SizedBox(height: 8),
                Text(
                  _searchMode == 'traditional'
                      ? 'CIE Lab + Otsu + Morfologia -> Fronteira/Região + Assinatura + Hu + Text. Estatística + GLCM (34d)'
                      : _searchMode == 'deep'
                          ? 'DINOv2 pré-treinado facebook/dinov2-small [CLS] (384d)'
                          : 'Executa PDI Tradicional e DINOv2 lado a lado na mesma imagem',
                  style: AppTheme.monoStyle(
                    fontSize: 10.5,
                    color: palette.mutedText,
                  ),
                ),
                const SizedBox(height: 14),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text(
                      'Resultados retornados (top-k)',
                      style: Theme.of(context).textTheme.labelLarge,
                    ),
                    Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 10,
                        vertical: 3,
                      ),
                      decoration: BoxDecoration(
                        color: palette.surfaceElevated,
                        borderRadius: BorderRadius.circular(8),
                        border: Border.all(color: palette.border),
                      ),
                      child: Text(
                        '$_topK',
                        style: AppTheme.monoStyle(
                          fontSize: 13,
                          fontWeight: FontWeight.w700,
                          color: accent,
                        ),
                      ),
                    ),
                  ],
                ),
                Slider(
                  value: _topK.toDouble(),
                  min: 1,
                  max: 20,
                  divisions: 19,
                  label: '$_topK',
                  onChanged: (v) => setState(() => _topK = v.round()),
                ),
                const SizedBox(height: 6),
                SizedBox(
                  height: 46,
                  child: FilledButton.icon(
                    style: FilledButton.styleFrom(
                      backgroundColor: accent,
                      foregroundColor: Colors.black,
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(12),
                      ),
                    ),
                    onPressed: (_queryBytes != null && !_searching)
                        ? _runSearch
                        : null,
                    icon: _searching
                        ? const SizedBox(
                            width: 18,
                            height: 18,
                            child: CircularProgressIndicator(
                              strokeWidth: 2.2,
                              color: Colors.black,
                            ),
                          )
                        : const Icon(Icons.search),
                    label: Text(
                      _searching
                          ? 'Processando Consulta...'
                          : (_searchMode == 'compare'
                              ? 'Comparar Abordagens'
                              : 'Buscar Similares'),
                      style: const TextStyle(fontWeight: FontWeight.w700),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        CollectionPanel(
          collectionId: _activeCollectionId,
          uploadLabelController: _uploadLabelController,
          images: _collectionImages,
          busy: _loadingCollectionAction,
          resolveImageUrl: _api.resolveImageUrl,
          onUploadImages: _uploadImagesToCollection,
          onSeedSmoke: _seedSmokeDataset,
          onReindex: _reindexCollection,
        ),
      ],
    );
  }

  Widget _buildEmptyStage(StudioPalette palette) {
    final uniqueClasses = _collectionImages
        .map((e) => e.label)
        .where((l) => l.isNotEmpty)
        .toSet()
        .length;

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(28),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Wrap(
              spacing: 12,
              runSpacing: 12,
              children: [
                _KpiPill(
                  icon: Icons.photo_library_outlined,
                  label: 'Imagens Indexadas',
                  value: '${_collectionImages.length}',
                  color: palette.cyan,
                ),
                _KpiPill(
                  icon: Icons.category_outlined,
                  label: 'Classes na Coleção',
                  value: '$uniqueClasses',
                  color: palette.emerald,
                ),
                _KpiPill(
                  icon: Icons.memory_outlined,
                  label: 'Índices FAISS',
                  value:
                      '${_health?.traditionalDim ?? 34}d + ${_health?.deepDim ?? 384}d',
                  color: palette.violet,
                ),
              ],
            ),
            const SizedBox(height: 36),
            Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 460),
                child: Column(
                  children: [
                    Container(
                      width: 72,
                      height: 72,
                      decoration: BoxDecoration(
                        gradient: LinearGradient(
                          colors: [
                            palette.cyan.withValues(alpha: 0.20),
                            palette.violet.withValues(alpha: 0.20),
                          ],
                        ),
                        shape: BoxShape.circle,
                        border: Border.all(
                          color: palette.cyan.withValues(alpha: 0.45),
                        ),
                      ),
                      child: Icon(
                        Icons.image_search_rounded,
                        size: 34,
                        color: palette.cyan,
                      ),
                    ),
                    const SizedBox(height: 16),
                    Text(
                      _collectionImages.isEmpty
                          ? 'Coleção "$_activeCollectionId" pronta para indexação'
                          : 'Pronto para comparar PDI Tradicional e DINOv2',
                      textAlign: TextAlign.center,
                      style: Theme.of(context).textTheme.headlineSmall,
                    ),
                    const SizedBox(height: 8),
                    Text(
                      _collectionImages.isEmpty
                          ? 'Carregue a mini-base demonstrativa com 20 objetos em 4 classes ou envie suas próprias imagens no painel ao lado.'
                          : 'Escolha uma imagem de consulta no visor à esquerda, selecione o modo (Tradicional, DINOv2 ou Comparar) e clique em Buscar.',
                      textAlign: TextAlign.center,
                      style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                            color: palette.mutedText,
                          ),
                    ),
                    const SizedBox(height: 20),
                    Wrap(
                      spacing: 12,
                      runSpacing: 12,
                      alignment: WrapAlignment.center,
                      children: [
                        if (_collectionImages.isEmpty)
                          FilledButton.icon(
                            onPressed: _loadingCollectionAction
                                ? null
                                : _seedSmokeDataset,
                            icon: const Icon(Icons.dataset),
                            label: const Text('Carregar Mini-Base Demo (20)'),
                          ),
                        OutlinedButton.icon(
                          onPressed: _pickQueryImage,
                          icon: const Icon(Icons.upload_file),
                          label: const Text('Selecionar Imagem de Consulta'),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ).animate().fadeIn(duration: 350.ms).slideY(begin: 0.04, end: 0),
            const SizedBox(height: 24),
          ],
        ),
      ),
    );
  }

  Widget _buildLoadingSkeleton(StudioPalette palette) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(18),
            child: Row(
              children: [
                SizedBox(
                  width: 22,
                  height: 22,
                  child: CircularProgressIndicator(
                    strokeWidth: 2.4,
                    color: _modeAccent(palette),
                  ),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Text(
                    'Extraindo características e consultando índices FAISS...',
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 14),
        GridView.builder(
          shrinkWrap: true,
          physics: const NeverScrollableScrollPhysics(),
          gridDelegate: const SliverGridDelegateWithMaxCrossAxisExtent(
            maxCrossAxisExtent: 215,
            mainAxisSpacing: 12,
            crossAxisSpacing: 12,
            childAspectRatio: 0.80,
          ),
          itemCount: math.min(_topK, 8),
          itemBuilder: (_, idx) {
            return Container(
              decoration: BoxDecoration(
                color: palette.surface,
                borderRadius: BorderRadius.circular(16),
                border: Border.all(color: palette.border),
              ),
            )
                .animate(onPlay: (c) => c.repeat())
                .shimmer(
                  duration: 1100.ms,
                  color: palette.cyan.withValues(alpha: 0.14),
                );
          },
        ),
      ],
    );
  }

  Widget _buildResultGrid(SearchResponse resp) {
    return GridView.builder(
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      gridDelegate: const SliverGridDelegateWithMaxCrossAxisExtent(
        maxCrossAxisExtent: 215,
        mainAxisSpacing: 12,
        crossAxisSpacing: 12,
        childAspectRatio: 0.80,
      ),
      itemCount: resp.results.length,
      itemBuilder: (_, idx) {
        final item = resp.results[idx];
        final imageUrl = _api.resolveImageUrl(item.imageUrl);
        return ResultCard(
          item: item,
          imageUrl: imageUrl,
          approach: resp.approach,
          onTap: () => showResultDetailDialog(
            context: context,
            item: item,
            imageUrl: imageUrl,
            approach: resp.approach,
          ),
        )
            .animate(delay: (40 * idx).ms)
            .fadeIn(duration: 260.ms)
            .slideY(begin: 0.07, end: 0, curve: Curves.easeOutCubic);
      },
    );
  }

  Widget _buildSectionHeader(
    StudioPalette palette, {
    required IconData icon,
    required String title,
    required String trailing,
    required Color accent,
  }) {
    return Row(
      children: [
        Icon(icon, size: 18, color: accent),
        const SizedBox(width: 8),
        Expanded(
          child: Text(
            title,
            style: Theme.of(context).textTheme.titleMedium,
          ),
        ),
        Text(
          trailing,
          style: AppTheme.monoStyle(fontSize: 11, color: palette.mutedText),
        ),
      ],
    );
  }

  Widget _buildAnalyticalBentoRow({
    required Widget left,
    required Widget right,
  }) {
    return LayoutBuilder(
      builder: (context, constraints) {
        if (constraints.maxWidth >= 820) {
          return Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(child: left),
              const SizedBox(width: 14),
              Expanded(child: right),
            ],
          );
        }
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            left,
            const SizedBox(height: 14),
            right,
          ],
        );
      },
    );
  }

  Widget _buildSingleResults(StudioPalette palette, SearchResponse resp) {
    final accent =
        resp.approach == 'traditional' ? palette.emerald : palette.violet;
    final top1 = resp.results.isNotEmpty ? resp.results.first : null;
    final hasSegmentation = resp.approach == 'traditional' &&
        (resp.segmentationMaskB64 != null ||
            resp.segmentationOverlayB64 != null);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Wrap(
          spacing: 10,
          runSpacing: 10,
          children: [
            _KpiPill(
              icon: Icons.bolt,
              label: 'Abordagem',
              value: resp.approach == 'traditional'
                  ? 'PDI Tradicional'
                  : 'DINOv2',
              color: accent,
            ),
            _KpiPill(
              icon: Icons.timer_outlined,
              label: 'Latência Total',
              value: '${resp.latencyMs.toStringAsFixed(1)} ms',
              color: palette.cyan,
            ),
            _KpiPill(
              icon: Icons.data_array,
              label: 'Vetor FAISS',
              value: '${resp.queryMeta.vectorDim}d',
              color: palette.violet,
            ),
            if (top1 != null)
              _KpiPill(
                icon: Icons.emoji_events_outlined,
                label: 'Melhor Match (#1)',
                value:
                    '${top1.label.isEmpty ? top1.filename : top1.label} (${(top1.score * 100).toStringAsFixed(1)}%)',
                color: palette.amber,
              ),
          ],
        ),
        const SizedBox(height: 16),
        _buildSectionHeader(
          palette,
          icon: Icons.grid_view_rounded,
          title:
              'Resultados Ordenados por Similaridade (${resp.results.length})',
          trailing: 'Clique no card para detalhes',
          accent: accent,
        ),
        const SizedBox(height: 10),
        if (resp.results.isEmpty)
          const Card(
            child: Padding(
              padding: EdgeInsets.all(24),
              child: Text(
                'Nenhum resultado retornado. Verifique se há imagens indexadas nesta coleção.',
              ),
            ),
          )
        else
          _buildResultGrid(resp),
        if (resp.results.isNotEmpty || hasSegmentation) ...[
          const SizedBox(height: 18),
          if (hasSegmentation && resp.results.isNotEmpty)
            _buildAnalyticalBentoRow(
              left: SegmentationInspector(response: resp),
              right: SimilarityChartCard(primaryResponse: resp),
            )
          else if (hasSegmentation)
            SegmentationInspector(response: resp)
          else
            _buildAnalyticalBentoRow(
              left: SimilarityChartCard(primaryResponse: resp),
              right: _DeepModelSummaryCard(
                modelName: _health?.dinov2Model ?? 'facebook/dinov2-small',
                response: resp,
              ),
            ),
        ],
      ],
    );
  }

  Widget _buildCompareResults(
    StudioPalette palette,
    SearchResponse trad,
    SearchResponse deep,
  ) {
    final tradTop = trad.results.isNotEmpty ? trad.results.first : null;
    final deepTop = deep.results.isNotEmpty ? deep.results.first : null;
    final hasSeg = trad.segmentationMaskB64 != null ||
        trad.segmentationOverlayB64 != null;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Wrap(
          spacing: 10,
          runSpacing: 10,
          children: [
            _KpiPill(
              icon: Icons.tune,
              label: 'PDI Tradicional (${trad.queryMeta.vectorDim}d)',
              value: tradTop != null
                  ? '${tradTop.label} • ${(tradTop.score * 100).toStringAsFixed(1)}% (${trad.latencyMs.toStringAsFixed(0)}ms)'
                  : '${trad.latencyMs.toStringAsFixed(0)}ms',
              color: palette.emerald,
            ),
            _KpiPill(
              icon: Icons.auto_awesome,
              label: 'DINOv2 (384d)',
              value: deepTop != null
                  ? '${deepTop.label} • ${(deepTop.score * 100).toStringAsFixed(1)}% (${deep.latencyMs.toStringAsFixed(0)}ms)'
                  : '${deep.latencyMs.toStringAsFixed(0)}ms',
              color: palette.violet,
            ),
          ],
        ),
        const SizedBox(height: 16),
        LayoutBuilder(
          builder: (context, constraints) {
            final twoColumns = constraints.maxWidth >= 780;
            final leftColumn = _CompareColumn(
              title: 'PDI Tradicional (${trad.queryMeta.vectorDim}d)',
              subtitle: '${trad.latencyMs.toStringAsFixed(1)} ms',
              accent: palette.emerald,
              child: _buildResultGrid(trad),
            );
            final rightColumn = _CompareColumn(
              title: 'DINOv2 (${deep.queryMeta.vectorDim}d)',
              subtitle: '${deep.latencyMs.toStringAsFixed(1)} ms',
              accent: palette.violet,
              child: _buildResultGrid(deep),
            );
            if (twoColumns) {
              return Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(child: leftColumn),
                  const SizedBox(width: 14),
                  Expanded(child: rightColumn),
                ],
              );
            }
            return Column(
              children: [
                leftColumn,
                const SizedBox(height: 14),
                rightColumn,
              ],
            );
          },
        ),
        const SizedBox(height: 18),
        if (hasSeg)
          _buildAnalyticalBentoRow(
            left: SegmentationInspector(response: trad),
            right: SimilarityChartCard(
              traditionalResponse: trad,
              deepResponse: deep,
            ),
          )
        else
          SimilarityChartCard(
            traditionalResponse: trad,
            deepResponse: deep,
          ),
      ],
    );
  }

  Widget _buildRightResultsStage(StudioPalette palette) {
    if (_searching) {
      return _buildLoadingSkeleton(palette);
    }
    if (_compareTraditional != null && _compareDeep != null) {
      return _buildCompareResults(
        palette,
        _compareTraditional!,
        _compareDeep!,
      );
    }
    if (_singleResponse != null) {
      return _buildSingleResults(palette, _singleResponse!);
    }
    return _buildEmptyStage(palette);
  }

  Widget _buildFeedbackBanners(StudioPalette palette) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (_errorMessage != null)
          Padding(
            padding: const EdgeInsets.only(bottom: 14),
            child: Card(
              color: const Color(0xFFEF4444).withValues(alpha: 0.12),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(14),
                side: const BorderSide(color: Color(0xFFEF4444)),
              ),
              child: Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: 16,
                  vertical: 12,
                ),
                child: Row(
                  children: [
                    const Icon(
                      Icons.error_outline,
                      color: Color(0xFFEF4444),
                    ),
                    const SizedBox(width: 12),
                    Expanded(child: Text(_errorMessage!)),
                    TextButton(
                      onPressed: _refreshServerState,
                      child: const Text('Tentar novamente'),
                    ),
                    IconButton(
                      onPressed: () => setState(() => _errorMessage = null),
                      icon: const Icon(Icons.close, size: 18),
                    ),
                  ],
                ),
              ),
            ),
          ),
        if (_statusMessage != null)
          Padding(
            padding: const EdgeInsets.only(bottom: 14),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
              decoration: BoxDecoration(
                color: palette.emerald.withValues(alpha: 0.12),
                borderRadius: BorderRadius.circular(12),
                border: Border.all(
                  color: palette.emerald.withValues(alpha: 0.45),
                ),
              ),
              child: Row(
                children: [
                  Icon(
                    Icons.check_circle_outline,
                    size: 18,
                    color: palette.emerald,
                  ),
                  const SizedBox(width: 10),
                  Expanded(child: Text(_statusMessage!)),
                  IconButton(
                    onPressed: () => setState(() => _statusMessage = null),
                    icon: const Icon(Icons.close, size: 16),
                  ),
                ],
              ),
            ),
          ),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    final palette = context.studio;

    return Scaffold(
      body: StudioBackground(
        child: SafeArea(
          child: Column(
            children: [
              _buildStudioTopBar(palette),
              Expanded(
                child: LayoutBuilder(
                  builder: (context, constraints) {
                    final isSplitWorkbench = constraints.maxWidth >= 1024;
                    if (isSplitWorkbench) {
                      return Row(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          Container(
                            width: 356,
                            decoration: BoxDecoration(
                              color: palette.surface.withValues(alpha: 0.65),
                              border: Border(
                                right: BorderSide(color: palette.border),
                              ),
                            ),
                            child: SingleChildScrollView(
                              padding: const EdgeInsets.all(16),
                              child: _buildLeftStudioPanel(palette),
                            ),
                          ),
                          Expanded(
                            child: SingleChildScrollView(
                              padding: const EdgeInsets.all(20),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.stretch,
                                children: [
                                  _buildFeedbackBanners(palette),
                                  _buildRightResultsStage(palette),
                                ],
                              ),
                            ),
                          ),
                        ],
                      );
                    }

                    return SingleChildScrollView(
                      padding: const EdgeInsets.all(16),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          _buildFeedbackBanners(palette),
                          _buildLeftStudioPanel(palette),
                          const SizedBox(height: 16),
                          _buildRightResultsStage(palette),
                        ],
                      ),
                    );
                  },
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _ApproachSelector extends StatelessWidget {
  const _ApproachSelector({
    required this.selected,
    required this.onSelect,
  });

  final String selected;
  final ValueChanged<String> onSelect;

  @override
  Widget build(BuildContext context) {
    final palette = context.studio;
    final options = [
      (
        id: 'traditional',
        label: 'Tradicional',
        icon: Icons.tune,
        color: palette.emerald,
      ),
      (
        id: 'deep',
        label: 'DINOv2',
        icon: Icons.auto_awesome,
        color: palette.violet,
      ),
      (
        id: 'compare',
        label: 'Comparar',
        icon: Icons.compare,
        color: palette.cyan,
      ),
    ];

    return Row(
      children: [
        for (var i = 0; i < options.length; i++) ...[
          if (i > 0) const SizedBox(width: 8),
          Expanded(
            child: _ApproachTile(
              label: options[i].label,
              icon: options[i].icon,
              accent: options[i].color,
              active: selected == options[i].id,
              onTap: () => onSelect(options[i].id),
            ),
          ),
        ],
      ],
    );
  }
}

class _ApproachTile extends StatelessWidget {
  const _ApproachTile({
    required this.label,
    required this.icon,
    required this.accent,
    required this.active,
    required this.onTap,
  });

  final String label;
  final IconData icon;
  final Color accent;
  final bool active;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final palette = context.studio;
    return Material(
      color: active
          ? accent.withValues(alpha: 0.16)
          : palette.surfaceElevated,
      borderRadius: BorderRadius.circular(12),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(12),
        child: Container(
          padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 6),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(12),
            border: Border.all(
              color: active ? accent : palette.border,
              width: active ? 1.5 : 1.0,
            ),
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(
                icon,
                size: 18,
                color: active ? accent : palette.mutedText,
              ),
              const SizedBox(height: 4),
              Text(
                label,
                maxLines: 1,
                softWrap: false,
                overflow: TextOverflow.ellipsis,
                style: Theme.of(context).textTheme.labelMedium?.copyWith(
                      fontWeight: active ? FontWeight.w700 : FontWeight.w500,
                      color: active ? accent : null,
                    ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _DeepModelSummaryCard extends StatelessWidget {
  const _DeepModelSummaryCard({
    required this.modelName,
    required this.response,
  });

  final String modelName;
  final SearchResponse response;

  @override
  Widget build(BuildContext context) {
    final palette = context.studio;
    final avgScore = response.results.isEmpty
        ? 0.0
        : response.results.map((e) => e.score).reduce((a, b) => a + b) /
            response.results.length;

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
                    color: palette.violet.withValues(alpha: 0.14),
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(
                      color: palette.violet.withValues(alpha: 0.45),
                    ),
                  ),
                  child: Icon(
                    Icons.auto_awesome,
                    size: 16,
                    color: palette.violet,
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Pipeline Profundo DINOv2 (RN05)',
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                      Text(
                        modelName,
                        style: AppTheme.monoStyle(
                          fontSize: 11,
                          color: palette.mutedText,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 16),
            Wrap(
              spacing: 10,
              runSpacing: 10,
              children: [
                _KpiPill(
                  icon: Icons.hub,
                  label: 'Representação',
                  value: 'Token [CLS] • 384d',
                  color: palette.violet,
                ),
                _KpiPill(
                  icon: Icons.straighten,
                  label: 'Métrica FAISS',
                  value: 'IndexFlatIP (Cosseno)',
                  color: palette.cyan,
                ),
                _KpiPill(
                  icon: Icons.analytics_outlined,
                  label: 'Média Top-${response.results.length}',
                  value: '${(avgScore * 100).toStringAsFixed(1)}%',
                  color: palette.amber,
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _KpiPill extends StatelessWidget {
  const _KpiPill({
    required this.icon,
    required this.label,
    required this.value,
    required this.color,
  });

  final IconData icon;
  final String label;
  final String value;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final palette = context.studio;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 9),
      decoration: BoxDecoration(
        color: palette.surface,
        borderRadius: BorderRadius.circular(13),
        border: Border.all(color: palette.border),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            padding: const EdgeInsets.all(6),
            decoration: BoxDecoration(
              color: color.withValues(alpha: 0.14),
              borderRadius: BorderRadius.circular(9),
            ),
            child: Icon(icon, size: 16, color: color),
          ),
          const SizedBox(width: 9),
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                label,
                style: Theme.of(context).textTheme.labelSmall?.copyWith(
                      color: palette.mutedText,
                    ),
              ),
              Text(
                value,
                style: AppTheme.monoStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _CompareColumn extends StatelessWidget {
  const _CompareColumn({
    required this.title,
    required this.subtitle,
    required this.accent,
    required this.child,
  });

  final String title;
  final String subtitle;
  final Color accent;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final palette = context.studio;
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: palette.surface.withValues(alpha: 0.72),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: accent.withValues(alpha: 0.45)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                title,
                style: Theme.of(context).textTheme.titleMedium?.copyWith(
                      color: accent,
                    ),
              ),
              Text(
                subtitle,
                style: AppTheme.monoStyle(
                  fontSize: 11.5,
                  color: palette.mutedText,
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          child,
        ],
      ),
    );
  }
}
