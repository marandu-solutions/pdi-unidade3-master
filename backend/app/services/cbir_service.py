"""Serviço de aplicação CBIR unificando extração consistente (RN07), SQLite e FAISS."""

from __future__ import annotations

import shutil
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import Settings
from app.db.database import Database, ImageRecord
from app.pdi import DinoV2Extractor, TraditionalExtractor, load_image_rgb
from app.pdi.base import ApproachName, FeatureExtractor
from app.retrieval.faiss_store import FaissIndexStore

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}


def _safe_extension(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    return ext if ext in ALLOWED_EXTENSIONS else ".png"


class CbirService:
    """Coordena armazenamento, indexação dupla e busca por similaridade visual."""

    def __init__(
        self,
        settings: Settings,
        *,
        traditional_extractor: TraditionalExtractor | None = None,
        deep_extractor: DinoV2Extractor | None = None,
        db: Database | None = None,
        faiss_store: FaissIndexStore | None = None,
    ) -> None:
        self.settings = settings
        self.settings.storage_dir.mkdir(parents=True, exist_ok=True)
        self.collections_dir = self.settings.storage_dir / "collections"
        self.collections_dir.mkdir(parents=True, exist_ok=True)

        self.traditional_extractor = traditional_extractor or TraditionalExtractor(
            max_dim=self.settings.traditional_max_dim
        )
        self.deep_extractor = deep_extractor or DinoV2Extractor(
            model_name=self.settings.dinov2_model_name,
            device=self.settings.dinov2_device,
        )
        self.extractors: dict[ApproachName, FeatureExtractor] = {
            "traditional": self.traditional_extractor,
            "deep": self.deep_extractor,
        }

        self.db = db or Database(self.settings.storage_dir / "cbir.sqlite3")
        self.faiss_store = faiss_store or FaissIndexStore(
            self.settings.storage_dir,
            traditional_dim=self.traditional_extractor.dimension,
            deep_dim=self.deep_extractor.dimension,
        )

    def health(self) -> dict[str, Any]:
        collections = self.list_collections()
        return {
            "status": "ok",
            "dinov2_model": self.deep_extractor.model_name,
            "traditional_dim": self.traditional_extractor.dimension,
            "deep_dim": self.deep_extractor.dimension,
            "collections": collections,
        }

    def list_collections(self) -> list[dict[str, Any]]:
        rows = self.db.list_collections()
        for item in rows:
            cid = item["id"]
            item["traditional_indexed"] = self.faiss_store.get_count(cid, "traditional")
            item["deep_indexed"] = self.faiss_store.get_count(cid, "deep")
        return rows

    def list_images(self, collection_id: str) -> list[ImageRecord]:
        return self.db.list_images(collection_id)

    def get_image(self, image_id: str) -> ImageRecord | None:
        return self.db.get_image(image_id)

    def add_images(
        self,
        collection_id: str,
        items: list[tuple[str, bytes, str]],
    ) -> dict[str, Any]:
        """Salva arquivos no storage, extrai ambos os descritores e indexa no FAISS."""
        if not items:
            raise ValueError("Nenhuma imagem informada para indexação.")

        self.db.ensure_collection(collection_id)
        col_dir = self.collections_dir / collection_id
        col_dir.mkdir(parents=True, exist_ok=True)

        added_records: list[ImageRecord] = []
        # Decodifica todas as imagens antes de persistir para evitar estado parcial em lote inválido.
        decoded_items: list[tuple[str, bytes, str, int, int, Any]] = []
        for filename, raw_bytes, label in items:
            rgb = load_image_rgb(raw_bytes)
            h, w = rgb.shape[:2]
            decoded_items.append((filename or "image.png", raw_bytes, label or "", w, h, rgb))

        for filename, raw_bytes, label, width, height, rgb in decoded_items:
            image_id = uuid.uuid4().hex
            ext = _safe_extension(filename)
            dest_path = col_dir / f"{image_id}{ext}"
            dest_path.write_bytes(raw_bytes)

            trad_res = self.traditional_extractor.extract(rgb, include_artifacts=False)
            deep_res = self.deep_extractor.extract(rgb, include_artifacts=False)

            trad_id = self.faiss_store.add_vector(
                collection_id, "traditional", trad_res.vector, persist=False
            )
            deep_id = self.faiss_store.add_vector(
                collection_id, "deep", deep_res.vector, persist=False
            )

            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            record = ImageRecord(
                id=image_id,
                collection_id=collection_id,
                filename=Path(filename).name,
                label=label.strip(),
                file_path=str(dest_path),
                width=width,
                height=height,
                trad_faiss_id=trad_id,
                deep_faiss_id=deep_id,
                created_at=now,
            )
            self.db.insert_image(record)
            added_records.append(record)

        self.faiss_store.save(collection_id, "traditional")
        self.faiss_store.save(collection_id, "deep")

        return {
            "collection_id": collection_id,
            "added_count": len(added_records),
            "total_images": len(self.db.list_images(collection_id)),
            "images": added_records,
        }

    def seed_smoke_collection(self, collection_id: str = "default", *, reset: bool = True) -> dict[str, Any]:
        """Carrega e indexa a mini-base de fumaça em uma coleção."""
        smoke_dir = self.settings.smoke_data_dir
        if not smoke_dir.exists():
            raise FileNotFoundError(f"Mini-base de fumaça não encontrada em {smoke_dir}.")

        if reset:
            self.db.delete_collection(collection_id)
            col_dir = self.collections_dir / collection_id
            if col_dir.exists():
                shutil.rmtree(col_dir)
            self.faiss_store.reset_collection(collection_id)

        batch: list[tuple[str, bytes, str]] = []
        for class_dir in sorted(smoke_dir.iterdir()):
            if not class_dir.is_dir():
                continue
            label = class_dir.name
            for img_path in sorted(class_dir.glob("*")):
                if img_path.suffix.lower() in ALLOWED_EXTENSIONS:
                    batch.append((img_path.name, img_path.read_bytes(), label))

        if not batch:
            raise ValueError(f"Nenhuma imagem encontrada em {smoke_dir}.")
        return self.add_images(collection_id, batch)

    def reindex_collection(self, collection_id: str) -> dict[str, Any]:
        """Reconstrói os dois índices FAISS a partir das imagens persistidas."""
        if not self.db.collection_exists(collection_id):
            raise KeyError(f"Coleção '{collection_id}' não encontrada.")

        t0 = time.perf_counter()
        records = self.db.list_images(collection_id)
        trad_vectors = []
        deep_vectors = []

        for rec in records:
            rgb = load_image_rgb(Path(rec.file_path))
            trad_vectors.append(self.traditional_extractor.extract(rgb, include_artifacts=False).vector)
            deep_vectors.append(self.deep_extractor.extract(rgb, include_artifacts=False).vector)

        trad_ids = self.faiss_store.rebuild_index(collection_id, "traditional", trad_vectors)
        deep_ids = self.faiss_store.rebuild_index(collection_id, "deep", deep_vectors)

        for rec, tid, did in zip(records, trad_ids, deep_ids):
            self.db.update_faiss_ids(rec.id, tid, did)

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "collection_id": collection_id,
            "indexed_count": len(records),
            "traditional_indexed": self.faiss_store.get_count(collection_id, "traditional"),
            "deep_indexed": self.faiss_store.get_count(collection_id, "deep"),
            "latency_ms": round(elapsed_ms, 2),
        }

    def search(
        self,
        collection_id: str,
        approach: ApproachName,
        raw_bytes: bytes,
        *,
        filename: str = "query.png",
        top_k: int = 5,
        include_artifacts: bool = True,
    ) -> dict[str, Any]:
        """Executa consulta por similaridade visual usando exatamente o mesmo extrator (RN07)."""
        t0 = time.perf_counter()
        rgb = load_image_rgb(raw_bytes)
        q_h, q_w = rgb.shape[:2]

        extractor = self.extractors[approach]
        extraction = extractor.extract(
            rgb, include_artifacts=(include_artifacts and approach == "traditional")
        )

        hits = self.faiss_store.search(collection_id, approach, extraction.vector, top_k=top_k)
        faiss_ids = [fid for fid, _ in hits]
        records_by_fid = self.db.get_images_by_faiss_ids(collection_id, approach, faiss_ids)

        results: list[dict[str, Any]] = []
        for rank, (fid, score) in enumerate(hits, start=1):
            rec = records_by_fid.get(fid)
            if rec is None:
                continue
            clamped_score = float(max(-1.0, min(1.0, score)))
            results.append(
                {
                    "rank": rank,
                    "image_id": rec.id,
                    "filename": rec.filename,
                    "label": rec.label,
                    "width": rec.width,
                    "height": rec.height,
                    "score": round(clamped_score, 6),
                    "distance": round(max(0.0, 1.0 - clamped_score), 6),
                    "image_url": f"/api/v1/images/{rec.id}/file",
                }
            )

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "collection_id": collection_id,
            "approach": approach,
            "top_k": top_k,
            "latency_ms": round(elapsed_ms, 2),
            "query_meta": {
                "filename": Path(filename).name,
                "width": q_w,
                "height": q_h,
                "vector_dim": extraction.dimension,
            },
            "segmentation_mask_b64": extraction.artifacts.get("mask_png_b64"),
            "segmentation_overlay_b64": extraction.artifacts.get("overlay_png_b64"),
            "segmentation_meta": extraction.artifacts.get("segmentation"),
            "descriptor_blocks": extraction.artifacts.get("descriptor_blocks"),
            "results": results,
        }
