class CollectionSummary {
  const CollectionSummary({
    required this.id,
    required this.name,
    required this.createdAt,
    required this.imageCount,
    required this.traditionalIndexed,
    required this.deepIndexed,
  });

  final String id;
  final String name;
  final String createdAt;
  final int imageCount;
  final int traditionalIndexed;
  final int deepIndexed;

  factory CollectionSummary.fromJson(Map<String, dynamic> json) {
    return CollectionSummary(
      id: json['id'] as String,
      name: json['name'] as String,
      createdAt: json['created_at'] as String,
      imageCount: (json['image_count'] as num).toInt(),
      traditionalIndexed: (json['traditional_indexed'] as num).toInt(),
      deepIndexed: (json['deep_indexed'] as num).toInt(),
    );
  }
}

class HealthStatus {
  const HealthStatus({
    required this.status,
    required this.dinov2Model,
    required this.traditionalDim,
    required this.deepDim,
    required this.collections,
  });

  final String status;
  final String dinov2Model;
  final int traditionalDim;
  final int deepDim;
  final List<CollectionSummary> collections;

  factory HealthStatus.fromJson(Map<String, dynamic> json) {
    final rawCols = (json['collections'] as List<dynamic>? ?? const []);
    return HealthStatus(
      status: json['status'] as String,
      dinov2Model: json['dinov2_model'] as String,
      traditionalDim: (json['traditional_dim'] as num).toInt(),
      deepDim: (json['deep_dim'] as num).toInt(),
      collections: rawCols
          .map((e) => CollectionSummary.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }
}

class CollectionImageItem {
  const CollectionImageItem({
    required this.id,
    required this.collectionId,
    required this.filename,
    required this.label,
    required this.width,
    required this.height,
    required this.createdAt,
    required this.imageUrl,
  });

  final String id;
  final String collectionId;
  final String filename;
  final String label;
  final int width;
  final int height;
  final String createdAt;
  final String imageUrl;

  factory CollectionImageItem.fromJson(Map<String, dynamic> json) {
    return CollectionImageItem(
      id: json['id'] as String,
      collectionId: json['collection_id'] as String,
      filename: json['filename'] as String,
      label: (json['label'] as String?) ?? '',
      width: (json['width'] as num).toInt(),
      height: (json['height'] as num).toInt(),
      createdAt: json['created_at'] as String,
      imageUrl: json['image_url'] as String,
    );
  }
}

class SegmentationMeta {
  const SegmentationMeta({
    required this.methodUsed,
    required this.foregroundRatio,
    required this.bbox,
  });

  final String methodUsed;
  final double foregroundRatio;
  final List<int> bbox;

  factory SegmentationMeta.fromJson(Map<String, dynamic> json) {
    final rawBbox = (json['bbox'] as List<dynamic>? ?? const []);
    return SegmentationMeta(
      methodUsed: json['method_used'] as String,
      foregroundRatio: (json['foreground_ratio'] as num).toDouble(),
      bbox: rawBbox.map((e) => (e as num).toInt()).toList(),
    );
  }
}

class SearchResultItem {
  const SearchResultItem({
    required this.rank,
    required this.imageId,
    required this.filename,
    required this.label,
    required this.width,
    required this.height,
    required this.score,
    required this.distance,
    required this.imageUrl,
  });

  final int rank;
  final String imageId;
  final String filename;
  final String label;
  final int width;
  final int height;
  final double score;
  final double distance;
  final String imageUrl;

  factory SearchResultItem.fromJson(Map<String, dynamic> json) {
    return SearchResultItem(
      rank: (json['rank'] as num).toInt(),
      imageId: json['image_id'] as String,
      filename: json['filename'] as String,
      label: (json['label'] as String?) ?? '',
      width: (json['width'] as num).toInt(),
      height: (json['height'] as num).toInt(),
      score: (json['score'] as num).toDouble(),
      distance: (json['distance'] as num).toDouble(),
      imageUrl: json['image_url'] as String,
    );
  }
}

class QueryMeta {
  const QueryMeta({
    required this.filename,
    required this.width,
    required this.height,
    required this.vectorDim,
  });

  final String filename;
  final int width;
  final int height;
  final int vectorDim;

  factory QueryMeta.fromJson(Map<String, dynamic> json) {
    return QueryMeta(
      filename: json['filename'] as String,
      width: (json['width'] as num).toInt(),
      height: (json['height'] as num).toInt(),
      vectorDim: (json['vector_dim'] as num).toInt(),
    );
  }
}

class SearchResponse {
  const SearchResponse({
    required this.collectionId,
    required this.approach,
    required this.topK,
    required this.latencyMs,
    required this.queryMeta,
    required this.results,
    this.segmentationMaskB64,
    this.segmentationOverlayB64,
    this.segmentationMeta,
    this.descriptorBlocks,
  });

  final String collectionId;
  final String approach;
  final int topK;
  final double latencyMs;
  final QueryMeta queryMeta;
  final List<SearchResultItem> results;
  final String? segmentationMaskB64;
  final String? segmentationOverlayB64;
  final SegmentationMeta? segmentationMeta;
  final Map<String, int>? descriptorBlocks;

  factory SearchResponse.fromJson(Map<String, dynamic> json) {
    final rawResults = (json['results'] as List<dynamic>? ?? const []);
    final rawBlocks = json['descriptor_blocks'] as Map<String, dynamic>?;
    return SearchResponse(
      collectionId: json['collection_id'] as String,
      approach: json['approach'] as String,
      topK: (json['top_k'] as num).toInt(),
      latencyMs: (json['latency_ms'] as num).toDouble(),
      queryMeta: QueryMeta.fromJson(json['query_meta'] as Map<String, dynamic>),
      results: rawResults
          .map((e) => SearchResultItem.fromJson(e as Map<String, dynamic>))
          .toList(),
      segmentationMaskB64: json['segmentation_mask_b64'] as String?,
      segmentationOverlayB64: json['segmentation_overlay_b64'] as String?,
      segmentationMeta: json['segmentation_meta'] != null
          ? SegmentationMeta.fromJson(
              json['segmentation_meta'] as Map<String, dynamic>,
            )
          : null,
      descriptorBlocks: rawBlocks?.map(
        (key, value) => MapEntry(key, (value as num).toInt()),
      ),
    );
  }
}
