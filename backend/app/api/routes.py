"""Rotas da API v1 para gerenciamento de coleções, busca e entrega de imagens."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from app.api.schemas import (
    CollectionSummary,
    HealthResponse,
    ImageItemResponse,
    ReindexResponse,
    SearchResponse,
    UploadImagesResponse,
)
from app.db.database import ImageRecord
from app.pdi.base import ApproachName
from app.services.cbir_service import CbirService

router = APIRouter(prefix="/api/v1", tags=["cbir"])


def get_cbir_service(request: Request) -> CbirService:
    return request.app.state.cbir_service


def _to_image_response(rec: ImageRecord) -> ImageItemResponse:
    return ImageItemResponse(
        id=rec.id,
        collection_id=rec.collection_id,
        filename=rec.filename,
        label=rec.label,
        width=rec.width,
        height=rec.height,
        trad_faiss_id=rec.trad_faiss_id,
        deep_faiss_id=rec.deep_faiss_id,
        created_at=rec.created_at,
        image_url=f"/api/v1/images/{rec.id}/file",
    )


@router.get("/health", response_model=HealthResponse)
def health_check(service: CbirService = Depends(get_cbir_service)) -> HealthResponse:
    return HealthResponse(**service.health())


@router.get("/collections", response_model=list[CollectionSummary])
def list_collections(service: CbirService = Depends(get_cbir_service)) -> list[CollectionSummary]:
    return [CollectionSummary(**item) for item in service.list_collections()]


@router.get("/collections/{collection_id}/images", response_model=list[ImageItemResponse])
def list_collection_images(
    collection_id: str,
    service: CbirService = Depends(get_cbir_service),
) -> list[ImageItemResponse]:
    return [_to_image_response(rec) for rec in service.list_images(collection_id)]


@router.post("/collections/{collection_id}/images", response_model=UploadImagesResponse)
async def upload_collection_images(
    collection_id: str,
    files: list[UploadFile] = File(...),
    label: str | None = Form(default=None),
    labels: list[str] | None = Form(default=None),
    service: CbirService = Depends(get_cbir_service),
) -> UploadImagesResponse:
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Envie ao menos uma imagem para indexação.",
        )

    batch: list[tuple[str, bytes, str]] = []
    for idx, upload in enumerate(files):
        raw_bytes = await upload.read()
        item_label = ""
        if labels and idx < len(labels):
            item_label = labels[idx]
        elif label:
            item_label = label
        batch.append((upload.filename or f"image_{idx}.png", raw_bytes, item_label))

    try:
        result = await run_in_threadpool(service.add_images, collection_id, batch)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return UploadImagesResponse(
        collection_id=result["collection_id"],
        added_count=result["added_count"],
        total_images=result["total_images"],
        images=[_to_image_response(rec) for rec in result["images"]],
    )


@router.post("/collections/{collection_id}/seed-smoke", response_model=UploadImagesResponse)
def seed_smoke_collection(
    collection_id: str,
    reset: bool = Query(default=True),
    service: CbirService = Depends(get_cbir_service),
) -> UploadImagesResponse:
    try:
        result = service.seed_smoke_collection(collection_id, reset=reset)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return UploadImagesResponse(
        collection_id=result["collection_id"],
        added_count=result["added_count"],
        total_images=result["total_images"],
        images=[_to_image_response(rec) for rec in result["images"]],
    )


@router.post("/collections/{collection_id}/reindex", response_model=ReindexResponse)
def reindex_collection(
    collection_id: str,
    service: CbirService = Depends(get_cbir_service),
) -> ReindexResponse:
    try:
        result = service.reindex_collection(collection_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return ReindexResponse(**result)


@router.post("/search", response_model=SearchResponse)
async def search_similar_images(
    file: UploadFile = File(...),
    collection_id: str = Form(default="default"),
    approach: ApproachName = Form(default="traditional"),
    top_k: int = Form(default=5, ge=1, le=50),
    service: CbirService = Depends(get_cbir_service),
) -> SearchResponse:
    raw_bytes = await file.read()
    try:
        result = await run_in_threadpool(
            service.search,
            collection_id=collection_id,
            approach=approach,
            raw_bytes=raw_bytes,
            filename=file.filename or "query.png",
            top_k=top_k,
            include_artifacts=True,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return SearchResponse(**result)


@router.get("/images/{image_id}/file")
def get_image_file(
    image_id: str,
    service: CbirService = Depends(get_cbir_service),
) -> FileResponse:
    record = service.get_image(image_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Imagem não encontrada.")
    file_path = Path(record.file_path)
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Arquivo físico da imagem não encontrado no storage.",
        )
    return FileResponse(path=file_path, filename=record.filename)
