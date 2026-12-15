"""Preparação reprodutível do banco real de folhas (PlantVillage + LeafNet75 GT masks).

Baixa apenas os Parquets necessários do Hugging Face, seleciona 10 classes
balanceadas de folhas (8 espécies saudáveis + 2 com textura/lesões), separa
rigorosamente o conjunto de indexação do conjunto de consultas externas (RF08),
redimensiona preservando proporção e grava manifest.json com hashes SHA-256.

Uso (a partir da raiz ou de backend/):
  cd backend && uv run python scripts/prepare_leaves_dataset.py
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import random
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq
from huggingface_hub import hf_hub_download
from PIL import Image, ImageOps

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data" / "leaves_real"

PLANTVILLAGE_REPO = "BrandonFors/Plant-Diseases-PlantVillage-Dataset"
PLANTVILLAGE_PARQUET = "data/test-00000-of-00001.parquet"
PLANTVILLAGE_LICENSE = "CC0-1.0"

LEAFNET_REPO = "LeafNet75/Leaf-Segmentation-Dataset"
LEAFNET_PARQUET = "data/train-00000-of-00001.parquet"

CURATED_CLASSES: dict[str, str] = {
    "Apple___healthy": "apple_healthy",
    "Cherry_(including_sour)___healthy": "cherry_healthy",
    "Corn_(maize)___healthy": "corn_healthy",
    "Grape___healthy": "grape_healthy",
    "Peach___healthy": "peach_healthy",
    "Pepper,_bell___healthy": "pepper_healthy",
    "Strawberry___healthy": "strawberry_healthy",
    "Tomato___healthy": "tomato_healthy",
    "Grape___Black_rot": "grape_black_rot",
    "Tomato___Early_blight": "tomato_early_blight",
}


def _extract_bytes(cell: Any) -> bytes:
    """Extrai bytes crus de uma célula de imagem Parquet do Hugging Face."""
    if isinstance(cell, dict):
        raw = cell.get("bytes")
        if raw is not None:
            return bytes(raw)
        path = cell.get("path")
        if path and Path(path).exists():
            return Path(path).read_bytes()
    if isinstance(cell, (bytes, bytearray, memoryview)):
        return bytes(cell)
    raise ValueError(f"Formato inesperado de imagem no Parquet: {type(cell)}")


def _load_label_names(table: Any) -> list[str]:
    """Lê os nomes das classes a partir dos metadados Hugging Face do Parquet."""
    meta = table.schema.metadata or {}
    hf_raw = meta.get(b"huggingface")
    if hf_raw is None:
        raise RuntimeError("Metadados 'huggingface' não encontrados no schema do Parquet.")
    hf_info = json.loads(hf_raw.decode("utf-8"))
    names = hf_info.get("info", {}).get("features", {}).get("label", {}).get("names")
    if not names:
        raise RuntimeError("Lista de classes não encontrada nos metadados do Parquet.")
    return list(names)


def _resize_and_save_jpeg(raw_bytes: bytes, dest: Path, max_dim: int) -> tuple[int, int]:
    """Converte para RGB, redimensiona preservando proporção e salva JPEG."""
    with Image.open(io.BytesIO(raw_bytes)) as img:
        img = ImageOps.exif_transpose(img).convert("RGB")
        w, h = img.size
        largest = max(w, h)
        if max_dim > 0 and largest > max_dim:
            scale = max_dim / float(largest)
            new_w = max(1, int(round(w * scale)))
            new_h = max(1, int(round(h * scale)))
            img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        dest.parent.mkdir(parents=True, exist_ok=True)
        img.save(dest, format="JPEG", quality=92, optimize=True)
        return img.size


def _save_mask_pair(
    raw_image: bytes,
    raw_mask: bytes,
    img_dest: Path,
    mask_dest: Path,
    max_dim: int,
) -> tuple[int, int]:
    """Salva par imagem RGB + máscara binária (0/255) alinhada com mesmo redimensionamento."""
    with Image.open(io.BytesIO(raw_image)) as img, Image.open(io.BytesIO(raw_mask)) as msk:
        img = ImageOps.exif_transpose(img).convert("RGB")
        msk = ImageOps.exif_transpose(msk).convert("L")
        if msk.size != img.size:
            msk = msk.resize(img.size, Image.Resampling.NEAREST)

        w, h = img.size
        largest = max(w, h)
        if max_dim > 0 and largest > max_dim:
            scale = max_dim / float(largest)
            new_w = max(1, int(round(w * scale)))
            new_h = max(1, int(round(h * scale)))
            img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
            msk = msk.resize((new_w, new_h), Image.Resampling.NEAREST)

        arr_mask = np.asarray(msk, dtype=np.uint8)
        bin_mask = np.where(arr_mask > 127, 255, 0).astype(np.uint8)

        img_dest.parent.mkdir(parents=True, exist_ok=True)
        mask_dest.parent.mkdir(parents=True, exist_ok=True)
        img.save(img_dest, format="JPEG", quality=92, optimize=True)
        Image.fromarray(bin_mask, mode="L").save(mask_dest, format="PNG")
        return img.size


def prepare_plantvillage(
    output_dir: Path,
    *,
    per_class_index: int,
    per_class_query: int,
    max_dim: int,
    seed: int,
) -> dict[str, Any]:
    """Baixa PlantVillage test Parquet, deduplica, embaralha e separa index vs queries."""
    print(f"Baixando {PLANTVILLAGE_REPO}/{PLANTVILLAGE_PARQUET}...")
    parquet_path = hf_hub_download(
        repo_id=PLANTVILLAGE_REPO,
        filename=PLANTVILLAGE_PARQUET,
        repo_type="dataset",
    )
    table = pq.read_table(parquet_path)
    label_names = _load_label_names(table)

    id_to_slug: dict[int, tuple[str, str]] = {}
    for orig_name, slug in CURATED_CLASSES.items():
        if orig_name not in label_names:
            raise RuntimeError(f"Classe '{orig_name}' não encontrada no dataset.")
        id_to_slug[label_names.index(orig_name)] = (orig_name, slug)

    buckets: dict[str, list[tuple[str, bytes]]] = {slug: [] for slug in CURATED_CLASSES.values()}
    seen_hashes_per_class: dict[str, set[str]] = {slug: set() for slug in CURATED_CLASSES.values()}

    images_col = table["image"].to_pylist()
    labels_col = table["label"].to_pylist()
    for cell, label_idx in zip(images_col, labels_col):
        if label_idx not in id_to_slug:
            continue
        _, slug = id_to_slug[label_idx]
        raw_bytes = _extract_bytes(cell)
        digest = hashlib.sha256(raw_bytes).hexdigest()
        if digest in seen_hashes_per_class[slug]:
            continue
        seen_hashes_per_class[slug].add(digest)
        buckets[slug].append((digest, raw_bytes))

    rng = random.Random(seed)
    index_dir = output_dir / "index"
    queries_dir = output_dir / "queries"
    for d in (index_dir, queries_dir):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)

    index_hashes: set[str] = set()
    query_hashes: set[str] = set()
    class_summary: dict[str, dict[str, Any]] = {}

    needed = per_class_index + per_class_query
    for orig_name, slug in CURATED_CLASSES.items():
        items = buckets[slug]
        if len(items) < needed:
            raise RuntimeError(
                f"Classe '{slug}' ({orig_name}) tem apenas {len(items)} imagens únicas, "
                f"necessário {needed}."
            )
        rng.shuffle(items)
        idx_items = items[:per_class_index]
        qry_items = items[per_class_index:needed]

        for i, (digest, raw_bytes) in enumerate(idx_items, start=1):
            dest = index_dir / slug / f"{slug}_{i:03d}.jpg"
            _resize_and_save_jpeg(raw_bytes, dest, max_dim=max_dim)
            index_hashes.add(digest)

        for i, (digest, raw_bytes) in enumerate(qry_items, start=1):
            dest = queries_dir / slug / f"{slug}_q{i:02d}.jpg"
            _resize_and_save_jpeg(raw_bytes, dest, max_dim=max_dim)
            query_hashes.add(digest)

        class_summary[slug] = {
            "source_label": orig_name,
            "available_unique": len(items),
            "index_count": len(idx_items),
            "query_count": len(qry_items),
        }

    overlap = index_hashes & query_hashes
    if overlap:
        raise AssertionError(f"Vazamento detectado entre index e queries: {len(overlap)} hashes.")

    return {
        "repo": PLANTVILLAGE_REPO,
        "url": f"https://huggingface.co/datasets/{PLANTVILLAGE_REPO}",
        "parquet": PLANTVILLAGE_PARQUET,
        "license": PLANTVILLAGE_LICENSE,
        "total_index": sum(v["index_count"] for v in class_summary.values()),
        "total_queries": sum(v["query_count"] for v in class_summary.values()),
        "disjoint_verified": True,
        "classes": class_summary,
    }


def prepare_leafnet_masks(output_dir: Path, *, max_dim: int) -> dict[str, Any]:
    """Baixa pares imagem + máscara binária real do LeafNet75 para cálculo de IoU/Dice."""
    print(f"Baixando {LEAFNET_REPO}/{LEAFNET_PARQUET}...")
    parquet_path = hf_hub_download(
        repo_id=LEAFNET_REPO,
        filename=LEAFNET_PARQUET,
        repo_type="dataset",
    )
    table = pq.read_table(parquet_path)

    masks_root = output_dir / "masks"
    if masks_root.exists():
        shutil.rmtree(masks_root)
    img_dir = masks_root / "images"
    gt_dir = masks_root / "gt"

    images_col = table["image"].to_pylist()
    masks_col = table["mask"].to_pylist()
    ids_col = table["image_id"].to_pylist()

    saved = 0
    for idx, (img_cell, mask_cell, img_id) in enumerate(zip(images_col, masks_col, ids_col), start=1):
        safe_id = Path(str(img_id or f"leaf_{idx:03d}")).stem
        _save_mask_pair(
            _extract_bytes(img_cell),
            _extract_bytes(mask_cell),
            img_dir / f"{safe_id}.jpg",
            gt_dir / f"{safe_id}.png",
            max_dim=max_dim,
        )
        saved += 1

    return {
        "repo": LEAFNET_REPO,
        "url": f"https://huggingface.co/datasets/{LEAFNET_REPO}",
        "parquet": LEAFNET_PARQUET,
        "count": saved,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepara o banco real de folhas (PlantVillage + LeafNet75).")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--per-class-index", type=int, default=50)
    parser.add_argument("--per-class-query", type=int, default=10)
    parser.add_argument("--max-dim", type=int, default=512)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--skip-masks", action="store_true")
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    pv_meta = prepare_plantvillage(
        args.output_dir,
        per_class_index=args.per_class_index,
        per_class_query=args.per_class_query,
        max_dim=args.max_dim,
        seed=args.seed,
    )

    masks_meta: dict[str, Any] | None = None
    if not args.skip_masks:
        masks_meta = prepare_leafnet_masks(args.output_dir, max_dim=args.max_dim)

    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "seed": args.seed,
        "max_dim": args.max_dim,
        "plantvillage": pv_meta,
        "masks": masks_meta,
    }
    manifest_path = args.output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    print(
        f"Concluído! index={pv_meta['total_index']} imgs, "
        f"queries={pv_meta['total_queries']} imgs, "
        f"masks={masks_meta['count'] if masks_meta else 0} pares."
    )
    print(f"Manifesto salvo em: {manifest_path}")


if __name__ == "__main__":
    main()
