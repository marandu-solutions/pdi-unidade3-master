"""Auditoria quantitativa da segmentação tradicional (Lab + Otsu + morfologia) com máscaras GT.

Calcula IoU, Dice, precisão, revocação e taxa de fallback sobre o conjunto real com máscaras.

Uso:
  cd backend && uv run python ../experiments/avaliar_segmentacao_real.py
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import app  # noqa: F401 - garante configuração OpenMP antes das bibliotecas nativas
import cv2
import numpy as np

from app.pdi import load_image_rgb, segment_object

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}


def _iqr(values: list[float]) -> tuple[float, float]:
    q1, q3 = np.percentile(values, [25, 75])
    return float(np.median(values)), float(q3 - q1)


def main() -> None:
    parser = argparse.ArgumentParser(description="Avalia segmentação Lab+Otsu contra máscaras GT reais.")
    parser.add_argument("--images-dir", type=Path, default=ROOT / "data" / "leaves_real" / "masks" / "images")
    parser.add_argument("--masks-dir", type=Path, default=ROOT / "data" / "leaves_real" / "masks" / "gt")
    parser.add_argument("--output", type=Path, default=ROOT / "resultados" / "segmentacao_leaves_real")
    args = parser.parse_args()

    if not args.images_dir.exists() or not args.masks_dir.exists():
        raise SystemExit(
            f"Conjunto de máscaras não encontrado em {args.images_dir} / {args.masks_dir}. "
            "Execute prepare_leaves_dataset.py primeiro."
        )

    args.output.mkdir(parents=True, exist_ok=True)
    img_paths = sorted(p for p in args.images_dir.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS)
    if not img_paths:
        raise SystemExit(f"Nenhuma imagem encontrada em {args.images_dir}.")

    rows: list[dict[str, object]] = []
    for img_path in img_paths:
        gt_path = args.masks_dir / f"{img_path.stem}.png"
        if not gt_path.exists():
            continue
        rgb = load_image_rgb(img_path)
        seg = segment_object(rgb)

        gt_raw = cv2.imread(str(gt_path), cv2.IMREAD_GRAYSCALE)
        if gt_raw is None:
            continue
        h, w = seg.mask.shape[:2]
        if gt_raw.shape[:2] != (h, w):
            gt_raw = cv2.resize(gt_raw, (w, h), interpolation=cv2.INTER_NEAREST)

        pred = seg.mask > 0
        gt = gt_raw > 127

        inter = int(np.count_nonzero(pred & gt))
        union = int(np.count_nonzero(pred | gt))
        pred_area = int(np.count_nonzero(pred))
        gt_area = int(np.count_nonzero(gt))

        iou = (inter / union) if union > 0 else 0.0
        dice = (2.0 * inter / (pred_area + gt_area)) if (pred_area + gt_area) > 0 else 0.0
        precision = (inter / pred_area) if pred_area > 0 else 0.0
        recall = (inter / gt_area) if gt_area > 0 else 0.0

        rows.append(
            {
                "imagem": img_path.name,
                "metodo": seg.method_used,
                "iou": round(iou, 6),
                "dice": round(dice, 6),
                "precisao_pixel": round(precision, 6),
                "revocacao_pixel": round(recall, 6),
                "fg_ratio_pred": round(seg.foreground_ratio, 6),
                "fg_ratio_gt": round(gt_area / float(h * w), 6),
            }
        )

    if not rows:
        raise SystemExit("Nenhum par imagem/máscara válido encontrado.")

    csv_path = args.output / "metricas_segmentacao.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    ious = [float(r["iou"]) for r in rows]
    dices = [float(r["dice"]) for r in rows]
    precs = [float(r["precisao_pixel"]) for r in rows]
    recs = [float(r["revocacao_pixel"]) for r in rows]
    fallbacks = sum(1 for r in rows if r["metodo"] == "fallback_center_roi")

    iou_med, iou_iqr = _iqr(ious)
    dice_med, dice_iqr = _iqr(dices)
    ranked_by_iou = sorted(rows, key=lambda r: float(r["iou"]))

    summary = {
        "total_imagens": len(rows),
        "fallback_count": fallbacks,
        "fallback_rate": round(fallbacks / len(rows), 4),
        "iou_media": round(float(np.mean(ious)), 4),
        "iou_mediana": round(iou_med, 4),
        "iou_iqr": round(iou_iqr, 4),
        "iou_min": round(min(ious), 4),
        "iou_max": round(max(ious), 4),
        "dice_media": round(float(np.mean(dices)), 4),
        "dice_mediana": round(dice_med, 4),
        "dice_iqr": round(dice_iqr, 4),
        "precisao_media": round(float(np.mean(precs)), 4),
        "revocacao_media": round(float(np.mean(recs)), 4),
        "piores_3": ranked_by_iou[:3],
        "melhores_3": ranked_by_iou[-3:][::-1],
    }
    summary_path = args.output / "resumo_segmentacao.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    print(
        f"Segmentação avaliada ({len(rows)} imgs): IoU médio={summary['iou_media']:.4f} "
        f"(mediana={summary['iou_mediana']:.4f}, IQR={summary['iou_iqr']:.4f}) | "
        f"Dice médio={summary['dice_media']:.4f} | fallbacks={fallbacks}/{len(rows)}"
    )
    print(f"Arquivos salvos em: {args.output}")


if __name__ == "__main__":
    main()
