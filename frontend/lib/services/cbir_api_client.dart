import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:http/http.dart' as http;

import '../models/cbir_models.dart';

class ApiException implements Exception {
  const ApiException(this.statusCode, this.message);

  final int statusCode;
  final String message;

  @override
  String toString() => 'Erro HTTP $statusCode: $message';
}

class SelectedUploadFile {
  const SelectedUploadFile({required this.filename, required this.bytes});

  final String filename;
  final Uint8List bytes;
}

class CbirApiClient {
  CbirApiClient({String? baseUrl, http.Client? httpClient})
      : baseUrl = baseUrl ?? resolveDefaultBaseUrl(),
        _http = httpClient ?? http.Client();

  final String baseUrl;
  final http.Client _http;

  static String resolveDefaultBaseUrl() {
    const envUrl = String.fromEnvironment('API_BASE_URL');
    if (envUrl.isNotEmpty) {
      return envUrl.replaceAll(RegExp(r'/+$'), '');
    }
    if (kIsWeb && Uri.base.port == 8000) {
      return '${Uri.base.origin}/api/v1';
    }
    return 'http://127.0.0.1:8000/api/v1';
  }

  String get _serverOrigin {
    final uri = Uri.parse(baseUrl);
    return '${uri.scheme}://${uri.authority}';
  }

  String resolveImageUrl(String relativeOrAbsolutePath) {
    if (relativeOrAbsolutePath.startsWith('http://') ||
        relativeOrAbsolutePath.startsWith('https://')) {
      return relativeOrAbsolutePath;
    }
    if (relativeOrAbsolutePath.startsWith('/')) {
      return '$_serverOrigin$relativeOrAbsolutePath';
    }
    return '$_serverOrigin/$relativeOrAbsolutePath';
  }

  dynamic _decodeResponse(http.Response response) {
    final bodyText = utf8.decode(response.bodyBytes);
    if (response.statusCode >= 200 && response.statusCode < 300) {
      return jsonDecode(bodyText);
    }
    String detail = bodyText;
    try {
      final parsed = jsonDecode(bodyText);
      if (parsed is Map<String, dynamic> && parsed['detail'] != null) {
        detail = parsed['detail'].toString();
      }
    } catch (_) {}
    throw ApiException(response.statusCode, detail);
  }

  Future<HealthStatus> checkHealth() async {
    final resp = await _http.get(Uri.parse('$baseUrl/health'));
    final data = _decodeResponse(resp) as Map<String, dynamic>;
    return HealthStatus.fromJson(data);
  }

  Future<List<CollectionSummary>> listCollections() async {
    final resp = await _http.get(Uri.parse('$baseUrl/collections'));
    final data = _decodeResponse(resp) as List<dynamic>;
    return data
        .map((e) => CollectionSummary.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<List<CollectionImageItem>> listImages(String collectionId) async {
    final encoded = Uri.encodeComponent(collectionId);
    final resp = await _http.get(Uri.parse('$baseUrl/collections/$encoded/images'));
    final data = _decodeResponse(resp) as List<dynamic>;
    return data
        .map((e) => CollectionImageItem.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<int> uploadImages(
    String collectionId,
    List<SelectedUploadFile> files, {
    String label = '',
  }) async {
    final encoded = Uri.encodeComponent(collectionId);
    final req = http.MultipartRequest(
      'POST',
      Uri.parse('$baseUrl/collections/$encoded/images'),
    );
    if (label.trim().isNotEmpty) {
      req.fields['label'] = label.trim();
    }
    for (final file in files) {
      req.files.add(
        http.MultipartFile.fromBytes(
          'files',
          file.bytes,
          filename: file.filename,
        ),
      );
    }
    final streamed = await _http.send(req);
    final resp = await http.Response.fromStream(streamed);
    final data = _decodeResponse(resp) as Map<String, dynamic>;
    return (data['added_count'] as num).toInt();
  }

  Future<int> seedSmokeCollection(
    String collectionId, {
    bool reset = true,
  }) async {
    final encoded = Uri.encodeComponent(collectionId);
    final resp = await _http.post(
      Uri.parse('$baseUrl/collections/$encoded/seed-smoke?reset=$reset'),
    );
    final data = _decodeResponse(resp) as Map<String, dynamic>;
    return (data['added_count'] as num).toInt();
  }

  Future<int> reindexCollection(String collectionId) async {
    final encoded = Uri.encodeComponent(collectionId);
    final resp = await _http.post(
      Uri.parse('$baseUrl/collections/$encoded/reindex'),
    );
    final data = _decodeResponse(resp) as Map<String, dynamic>;
    return (data['indexed_count'] as num).toInt();
  }

  Future<SearchResponse> search({
    required String collectionId,
    required String approach,
    required int topK,
    required String filename,
    required Uint8List bytes,
  }) async {
    final req = http.MultipartRequest('POST', Uri.parse('$baseUrl/search'));
    req.fields['collection_id'] = collectionId;
    req.fields['approach'] = approach;
    req.fields['top_k'] = topK.toString();
    req.files.add(
      http.MultipartFile.fromBytes('file', bytes, filename: filename),
    );
    final streamed = await _http.send(req);
    final resp = await http.Response.fromStream(streamed);
    final data = _decodeResponse(resp) as Map<String, dynamic>;
    return SearchResponse.fromJson(data);
  }
}
