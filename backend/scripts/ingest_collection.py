"""Ingestão em lote de uma pasta de classes no servidor CBIR (API HTTP ou direta).

Uso (a partir da raiz ou de backend/):
  cd backend && uv run python scripts/ingest_collection.py --collection leaves_core
"""

from __future__ import annotations

import argparse
import shutil
import sys
import time
from pathlib import Path

import httpx

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
DEFAULT_DATASET_DIR = PROJECT_ROOT / "data" / "leaves_real" / "index"
ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}


def _collect_items(dataset_dir: Path) -> list[tuple[Path, str]]:
    if not dataset_dir.exists():
        raise FileNotFoundError(f"Diretório de imagens não encontrado: {dataset_dir}")

    items: list[tuple[Path, str]] = []
    for class_dir in sorted(dataset_dir.iterdir()):
        if not class_dir.is_dir():
            continue
        label = class_dir.name
        for img_path in sorted(class_dir.iterdir()):
            if img_path.is_file() and img_path.suffix.lower() in ALLOWED_EXTENSIONS:
                items.append((img_path, label))

    if not items:
        raise ValueError(f"Nenhuma imagem encontrada em subpastas de {dataset_dir}.")
    return items


def _ingest_via_http(
    items: list[tuple[Path, str]],
    *,
    collection: str,
    api_url: str,
    batch_size: int,
    append: bool,
) -> dict[str, int | float]:
    base = api_url.rstrip("/")
    with httpx.Client(timeout=180.0) as client:
        cols_resp = client.get(f"{base}/api/v1/collections")
        cols_resp.raise_for_status()
        for col in cols_resp.json():
            if col["id"] == collection and col.get("image_count", 0) > 0 and not append:
                raise RuntimeError(
                    f"Coleção '{collection}' já possui {col['image_count']} imagens. "
                    "Use --append para adicionar ou --direct --reset para recriar."
                )

        t0 = time.perf_counter()
        total_added = 0
        for start in range(0, len(items), batch_size):
            chunk = items[start : start + batch_size]
            files_payload = [
                ("files", (path.name, path.read_bytes(), "image/jpeg"))
                for path, _ in chunk
            ]
            data_payload = {"labels": [label for _, label in chunk]}
            resp = client.post(
                f"{base}/api/v1/collections/{collection}/images",
                files=files_payload,
                data=data_payload,
            )
            resp.raise_for_status()
            body = resp.json()
            total_added += int(body["added_count"])
            print(f"  [HTTP] {total_added}/{len(items)} indexadas...")

        elapsed = time.perf_counter() - t0
    return {
        "added": total_added,
        "elapsed_s": elapsed,
        "throughput": total_added / elapsed if elapsed > 0 else 0.0,
    }


def _ingest_direct(
    items: list[tuple[Path, str]],
    *,
    collection: str,
    batch_size: int,
    reset: bool,
    append: bool,
) -> dict[str, int | float]:
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    import app  # noqa: F401 - garante KMP_DUPLICATE_LIB_OK no macOS
    from app.config import get_settings
    from app.services.cbir_service import CbirService

    settings = get_settings()
    service = CbirService(settings)

    existing = len(service.list_images(collection))
    if existing > 0 and not reset and not append:
        raise RuntimeError(
            f"Coleção '{collection}' já possui {existing} imagens. "
            "Use --reset para recriar ou --append para adicionar."
        )

    if reset:
        service.db.delete_collection(collection)
        col_dir = service.collections_dir / collection
        if col_dir.exists():
            shutil.rmtree(col_dir)
        service.faiss_store.reset_collection(collection)

    t0 = time.perf_counter()
    total_added = 0
    for start in range(0, len(items), batch_size):
        chunk = items[start : start + batch_size]
        payload = [(path.name, path.read_bytes(), label) for path, label in chunk]
        res = service.add_images(collection, payload)
        total_added += int(res["added_count"])
        print(f"  [Direct] {total_added}/{len(items)} indexadas...")

    elapsed = time.perf_counter() - t0
    return {
        "added": total_added,
        "elapsed_s": elapsed,
        "throughput": total_added / elapsed if elapsed > 0 else 0.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingere imagens organizadas por classe no CBIR.")
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET_DIR)
    parser.add_argument("--collection", type=str, default="leaves_core")
    parser.add_argument("--api-url", type=str, default="http://127.0.0.1:8000")
    parser.add_argument("--batch-size", type=int, default=25)
    parser.add_argument("--direct", action="store_true", help="Chama CbirService diretamente sem HTTP.")
    parser.add_argument("--reset", action="store_true", help="Recria a coleção (apenas com --direct).")
    parser.add_argument("--append", action="store_true", help="Adiciona mesmo se a coleção já existir.")
    args = parser.parse_args()

    items = _collect_items(args.dataset_dir)
    print(f"Encontradas {len(items)} imagens em {args.dataset_dir}. Coleção alvo: '{args.collection}'.")

    if args.direct:
        stats = _ingest_direct(
            items,
            collection=args.collection,
            batch_size=args.batch_size,
            reset=args.reset,
            append=args.append,
        )
    else:
        stats = _ingest_via_http(
            items,
            collection=args.collection,
            api_url=args.api_url,
            batch_size=args.batch_size,
            append=args.append,
        )

    idx_dir = PROJECT_ROOT / "data" / "storage" / "indexes" / args.collection
    trad_kb = round((idx_dir / "traditional.faiss").stat().st_size / 1024, 2) if (idx_dir / "traditional.faiss").exists() else 0.0
    deep_kb = round((idx_dir / "deep.faiss").stat().st_size / 1024, 2) if (idx_dir / "deep.faiss").exists() else 0.0

    print(
        f"Ingestão concluída: {stats['added']} imagens em {stats['elapsed_s']:.2f}s "
        f"({stats['throughput']:.2f} img/s) | traditional.faiss={trad_kb} KB | deep.faiss={deep_kb} KB"
    )


if __name__ == "__main__":
    main()
