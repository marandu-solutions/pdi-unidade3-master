"""Esquemas Pydantic v2 para contratos da API REST (RN01, RF01–RF09)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class CollectionSummary(BaseModel):
    id: str
    name: str
    created_at: str
    image_count: int
    traditional_indexed: int
    deep_indexed: int


class HealthResponse(BaseModel):
    status: str
    dinov2_model: str
    traditional_dim: int
    deep_dim: int
    collections: list[CollectionSummary]


class ImageItemResponse(BaseModel):
    id: str
    collection_id: str
    filename: str
    label: str
    width: int
    height: int
    trad_faiss_id: int | None
    deep_faiss_id: int | None
    created_at: str
    image_url: str


class UploadImagesResponse(BaseModel):
    collection_id: str
    added_count: int
    total_images: int
    images: list[ImageItemResponse]


class ReindexResponse(BaseModel):
    collection_id: str
    indexed_count: int
    traditional_indexed: int
    deep_indexed: int
    latency_ms: float


class QueryMeta(BaseModel):
    filename: str
    width: int
    height: int
    vector_dim: int


class SegmentationMeta(BaseModel):
    method_used: str
    foreground_ratio: float
    bbox: list[int] = Field(min_length=4, max_length=4)


class SearchResultItem(BaseModel):
    rank: int
    image_id: str
    filename: str
    label: str
    width: int
    height: int
    score: float
    distance: float
    image_url: str


class SearchResponse(BaseModel):
    collection_id: str
    approach: Literal["traditional", "deep"]
    top_k: int
    latency_ms: float
    query_meta: QueryMeta
    segmentation_mask_b64: str | None = None
    segmentation_overlay_b64: str | None = None
    segmentation_meta: SegmentationMeta | None = None
    descriptor_blocks: dict[str, int] | None = None
    results: list[SearchResultItem]
