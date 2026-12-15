"""Avaliação quantitativa de recuperação de informação (Engenheiro de RI — Seção 3.3).

Indexa a coleção de referência (ex.: data/leaves_real/index) em índices FAISS
separados (traditional 34d e deep 384d) e avalia todas as consultas externas
disjuntas (ex.: data/leaves_real/queries, RF08) calculando Precision@K,
Recall@K, mAP, latências mediana/IQR e análise dos principais erros.

Uso:
  cd backend && uv run python ../experiments/avaliacao_recuperacao.py
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import app  # noqa: F401 - garante KMP_DUPLICATE_LIB_OK no macOS antes de torch/faiss
from app.config import get_settings
from app.pdi import DinoV2Extractor, TraditionalExtractor, load_image_rgb

import faiss
import numpy as np

faiss.omp_set_num_threads(1)

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}


def _collect_labeled(root_dir: Path) -> list[tuple[Path, str]]:
    if not root_dir.exists():
        raise FileNotFoundError(f"Diretório não encontrado: {root_dir}")
    items: list[tuple[Path, str]] = []
    for class_dir in sorted(root_dir.iterdir()):
        if not class_dir.is_dir():
            continue
        for p in sorted(class_dir.iterdir()):
            if p.is_file() and p.suffix.lower() in IMAGE_EXTS:
                items.append((p, class_dir.name))
    if not items:
        raise ValueError(f"Nenhuma imagem encontrada em {root_dir}.")
    return items


def _median_iqr(values: list[float]) -> tuple[float, float]:
    q1, q3 = np.percentile(values, [25, 75])
    return float(np.median(values)), float(q3 - q1)


def _average_precision(ranked_labels: list[str], expected: str, total_relevant: int) -> float:
    if total_relevant <= 0:
        return 0.0
    hits = 0
    precisions: list[float] = []
    for rank_idx, lbl in enumerate(ranked_labels, start=1):
        if lbl == expected:
            hits += 1
            precisions.append(hits / float(rank_idx))
    return float(sum(precisions) / total_relevant) if precisions else 0.0


def evaluate_approach(
    name: str,
    extractor: Any,
    index_items: list[tuple[Path, str]],
    query_items: list[tuple[Path, str]],
    ks: list[int],
) -> dict[str, Any]:
    class_totals: dict[str, int] = defaultdict(int)
    index_vecs: list[np.ndarray] = []
    index_labels: list[str] = []
    index_names: list[str] = []
    index_extract_ms: list[float] = []

    for path, label in index_items:
        rgb = load_image_rgb(path)
        t0 = time.perf_counter()
        res = extractor.extract(rgb, include_artifacts=False)
        index_extract_ms.append((time.perf_counter() - t0) * 1000.0)
        index_vecs.append(res.vector)
        index_labels.append(label)
        index_names.append(path.name)
        class_totals[label] += 1

    dim = int(index_vecs[0].shape[0])
    mat = np.ascontiguousarray(np.vstack(index_vecs), dtype=np.float32)
    index = faiss.IndexFlatIP(dim)
    index.add(mat)

    n_index = len(index_items)
    query_extract_ms: list[float] = []
    query_search_ms: list[float] = []
    query_rows: list[dict[str, Any]] = []
    per_class_rows: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for path, expected_label in query_items:
        rgb = load_image_rgb(path)
        t_ext0 = time.perf_counter()
        q_vec = extractor.extract(rgb, include_artifacts=False).vector
        query_extract_ms.append((time.perf_counter() - t_ext0) * 1000.0)

        q_mat = np.ascontiguousarray(q_vec.reshape(1, dim), dtype=np.float32)
        t_srch0 = time.perf_counter()
        scores, indices = index.search(q_mat, n_index)
        query_search_ms.append((time.perf_counter() - t_srch0) * 1000.0)

        ranked_indices = [int(i) for i in indices[0].tolist() if i >= 0]
        ranked_scores = [float(s) for s in scores[0].tolist()[: len(ranked_indices)]]
        ranked_labels = [index_labels[i] for i in ranked_indices]
        ranked_names = [index_names[i] for i in ranked_indices]

        total_rel = class_totals[expected_label]
        ap = _average_precision(ranked_labels, expected_label, total_rel)

        row: dict[str, Any] = {
            "abordagem": name,
            "consulta": path.name,
            "classe_esperada": expected_label,
            "top1_classe": ranked_labels[0],
            "top1_imagem": ranked_names[0],
            "top1_score": round(ranked_scores[0], 6),
            "ap": round(ap, 6),
            "latencia_extracao_ms": round(query_extract_ms[-1], 3),
            "latencia_busca_ms": round(query_search_ms[-1], 4),
        }
        for k in ks:
            k_eff = min(k, len(ranked_labels))
            hits_k = sum(1 for lbl in ranked_labels[:k_eff] if lbl == expected_label)
            row[f"p@{k}"] = round(hits_k / float(k_eff), 6) if k_eff > 0 else 0.0
            row[f"r@{k}"] = round(hits_k / float(total_rel), 6) if total_rel > 0 else 0.0

        row["top5_predicoes"] = "; ".join(
            f"{nm}({lbl}:{sc:.3f})" for nm, lbl, sc in zip(ranked_names[:5], ranked_labels[:5], ranked_scores[:5])
        )
        query_rows.append(row)
        per_class_rows[expected_label].append(row)

    ext_med, ext_iqr = _median_iqr(query_extract_ms)
    srch_med, srch_iqr = _median_iqr(query_search_ms)
    idx_ext_med, _ = _median_iqr(index_extract_ms)

    summary: dict[str, Any] = {
        "abordagem": name,
        "dimensao": dim,
        "total_indexadas": n_index,
        "total_consultas": len(query_items),
        "mAP": round(float(np.mean([r["ap"] for r in query_rows])), 4),
        "extracao_index_mediana_ms": round(idx_ext_med, 3),
        "extracao_consulta_mediana_ms": round(ext_med, 3),
        "extracao_consulta_iqr_ms": round(ext_iqr, 3),
        "busca_faiss_mediana_ms": round(srch_med, 4),
        "busca_faiss_iqr_ms": round(srch_iqr, 4),
    }
    for k in ks:
        summary[f"precision@{k}"] = round(float(np.mean([r[f"p@{k}"] for r in query_rows])), 4)
        summary[f"recall@{k}"] = round(float(np.mean([r[f"r@{k}"] for r in query_rows])), 4)

    class_summary: list[dict[str, Any]] = []
    for cls_name in sorted(per_class_rows):
        c_rows = per_class_rows[cls_name]
        c_entry: dict[str, Any] = {
            "abordagem": name,
            "classe": cls_name,
            "consultas": len(c_rows),
            "mAP": round(float(np.mean([r["ap"] for r in c_rows])), 4),
        }
        for k in ks:
            c_entry[f"precision@{k}"] = round(float(np.mean([r[f"p@{k}"] for r in c_rows])), 4)
            c_entry[f"recall@{k}"] = round(float(np.mean([r[f"r@{k}"] for r in c_rows])), 4)
        class_summary.append(c_entry)

    failures = sorted(
        [r for r in query_rows if r.get("p@5", 1.0) < 1.0 or r.get("p@1", 1.0) < 1.0],
        key=lambda r: (r.get("p@1", 1.0), r.get("p@5", 1.0), r["ap"]),
    )

    return {
        "summary": summary,
        "class_summary": class_summary,
        "query_rows": query_rows,
        "failures": failures,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Avalia recuperação CBIR com consultas externas reais.")
    parser.add_argument("--index-dir", type=Path, default=ROOT / "data" / "leaves_real" / "index")
    parser.add_argument("--queries-dir", type=Path, default=ROOT / "data" / "leaves_real" / "queries")
    parser.add_argument("--output", type=Path, default=ROOT / "resultados" / "recuperacao_leaves_real")
    parser.add_argument("--ks", nargs="+", type=int, default=[1, 3, 5, 10])
    args = parser.parse_args()

    index_items = _collect_labeled(args.index_dir)
    query_items = _collect_labeled(args.queries_dir)
    args.output.mkdir(parents=True, exist_ok=True)

    settings = get_settings()
    extractors = [
        ("traditional", TraditionalExtractor(max_dim=settings.traditional_max_dim)),
        ("deep", DinoV2Extractor(model_name=settings.dinov2_model_name, device=settings.dinov2_device)),
    ]

    all_summaries: dict[str, Any] = {}
    all_class_rows: list[dict[str, Any]] = []
    all_query_rows: list[dict[str, Any]] = []
    all_failures: list[dict[str, Any]] = []

    for name, ext in extractors:
        print(f"Avaliando abordagem '{name}' ({len(index_items)} indexadas x {len(query_items)} consultas)...")
        res = evaluate_approach(name, ext, index_items, query_items, args.ks)
        all_summaries[name] = res["summary"]
        all_class_rows.extend(res["class_summary"])
        all_query_rows.extend(res["query_rows"])
        all_failures.extend(res["failures"][:15])
        print(" ", res["summary"])

    def _write_csv(filename: str, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        with (args.output / filename).open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    _write_csv("metricas_por_classe.csv", all_class_rows)
    _write_csv("consultas_detalhadas.csv", all_query_rows)
    _write_csv("erros_principais.csv", all_failures)

    (args.output / "resumo_recuperacao.json").write_text(
        json.dumps(all_summaries, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Resultados de recuperação salvos em: {args.output}")


if __name__ == "__main__":
    main()
