import 'package:flutter/material.dart';

import '../models/cbir_models.dart';
import '../theme/app_theme.dart';

class CollectionPanel extends StatelessWidget {
  const CollectionPanel({
    super.key,
    required this.collectionId,
    required this.uploadLabelController,
    required this.images,
    required this.busy,
    required this.resolveImageUrl,
    required this.onUploadImages,
    required this.onSeedSmoke,
    required this.onReindex,
  });

  final String collectionId;
  final TextEditingController uploadLabelController;
  final List<CollectionImageItem> images;
  final bool busy;
  final String Function(String) resolveImageUrl;
  final VoidCallback onUploadImages;
  final VoidCallback onSeedSmoke;
  final VoidCallback onReindex;

  @override
  Widget build(BuildContext context) {
    final palette = context.studio;

    final classCounts = <String, int>{};
    for (final img in images) {
      final key = img.label.isEmpty ? 'sem_rotulo' : img.label;
      classCounts[key] = (classCounts[key] ?? 0) + 1;
    }

    return Card(
      child: Theme(
        data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
        child: ExpansionTile(
          leading: Icon(Icons.collections_bookmark, color: palette.cyan),
          title: Text(
            'Coleção "$collectionId" (${images.length})',
            style: Theme.of(context).textTheme.titleMedium,
          ),
          subtitle: Text(
            'Ingestão, mini-base demo e índices FAISS (RF01)',
            style: Theme.of(context).textTheme.bodySmall?.copyWith(
                  color: palette.mutedText,
                ),
          ),
          childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
          children: [
            TextField(
              controller: uploadLabelController,
              decoration: const InputDecoration(
                labelText: 'Rótulo/Classe para novos uploads (opcional)',
                isDense: true,
              ),
            ),
            const SizedBox(height: 10),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                FilledButton.tonalIcon(
                  onPressed: busy ? null : onUploadImages,
                  icon: const Icon(Icons.add_photo_alternate, size: 18),
                  label: const Text('Enviar Imagens'),
                ),
                OutlinedButton.icon(
                  onPressed: busy ? null : onSeedSmoke,
                  icon: const Icon(Icons.dataset, size: 18),
                  label: const Text('Carregar Mini-Base (20)'),
                ),
                OutlinedButton.icon(
                  onPressed: busy || images.isEmpty ? null : onReindex,
                  icon: const Icon(Icons.refresh, size: 18),
                  label: const Text('Reindexar FAISS'),
                ),
              ],
            ),
            if (classCounts.isNotEmpty) ...[
              const SizedBox(height: 12),
              Wrap(
                spacing: 6,
                runSpacing: 6,
                children: classCounts.entries.map((e) {
                  return Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 8,
                      vertical: 4,
                    ),
                    decoration: BoxDecoration(
                      color: palette.surfaceElevated,
                      borderRadius: BorderRadius.circular(999),
                      border: Border.all(color: palette.border),
                    ),
                    child: Text(
                      '${e.key}: ${e.value}',
                      style: AppTheme.monoStyle(fontSize: 10.5),
                    ),
                  );
                }).toList(),
              ),
            ],
            if (images.isNotEmpty) ...[
              const SizedBox(height: 12),
              SizedBox(
                height: 76,
                child: ListView.separated(
                  scrollDirection: Axis.horizontal,
                  itemCount: images.length,
                  separatorBuilder: (_, _) => const SizedBox(width: 8),
                  itemBuilder: (_, idx) {
                    final img = images[idx];
                    return Tooltip(
                      message: '${img.filename} (${img.label})',
                      child: Container(
                        width: 72,
                        decoration: BoxDecoration(
                          color: palette.surfaceElevated,
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(color: palette.border),
                        ),
                        clipBehavior: Clip.antiAlias,
                        child: Stack(
                          fit: StackFit.expand,
                          children: [
                            Image.network(
                              resolveImageUrl(img.imageUrl),
                              fit: BoxFit.cover,
                              errorBuilder: (_, _, _) => Icon(
                                Icons.image_not_supported_outlined,
                                size: 18,
                                color: palette.mutedText,
                              ),
                            ),
                            Positioned(
                              left: 0,
                              right: 0,
                              bottom: 0,
                              child: Container(
                                color: palette.canvas.withValues(alpha: 0.78),
                                padding: const EdgeInsets.symmetric(
                                  horizontal: 4,
                                  vertical: 2,
                                ),
                                child: Text(
                                  img.label.isEmpty ? img.filename : img.label,
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: AppTheme.monoStyle(fontSize: 9),
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    );
                  },
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
