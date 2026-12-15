"""Segmentação e representação de objetos de interesse para a abordagem tradicional (RN03, RN04)."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class SegmentationOutput:
    """Resultado da segmentação e representação do objeto principal."""

    resized_rgb: np.ndarray
    mask: np.ndarray
    contour: np.ndarray | None
    bbox: tuple[int, int, int, int]
    roi_rgb: np.ndarray
    roi_mask: np.ndarray
    foreground_ratio: float
    method_used: str


def _resize_if_needed(image_rgb: np.ndarray, max_dim: int) -> np.ndarray:
    h, w = image_rgb.shape[:2]
    largest = max(h, w)
    if largest <= max_dim:
        return image_rgb
    scale = max_dim / float(largest)
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    return cv2.resize(image_rgb, (new_w, new_h), interpolation=cv2.INTER_AREA)


def _compute_lab_saliency_map(image_rgb: np.ndarray) -> np.ndarray:
    """Estima saliência frente-fundo por distância Delta-E em CIE Lab à borda da imagem."""
    lab = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    h, w = lab.shape[:2]
    pad_y = max(4, int(round(h * 0.04)))
    pad_x = max(4, int(round(w * 0.04)))

    border_pixels = np.concatenate(
        [
            lab[:pad_y, :, :].reshape(-1, 3),
            lab[-pad_y:, :, :].reshape(-1, 3),
            lab[:, :pad_x, :].reshape(-1, 3),
            lab[:, -pad_x:, :].reshape(-1, 3),
        ],
        axis=0,
    )
    bg_median = np.median(border_pixels, axis=0)
    dist = np.linalg.norm(lab - bg_median[None, None, :], axis=2)
    blurred = cv2.GaussianBlur(dist, (5, 5), 0)
    norm_map = cv2.normalize(blurred, None, 0, 255, cv2.NORM_MINMAX)
    return norm_map.astype(np.uint8)


def _select_largest_component(binary_mask: np.ndarray) -> np.ndarray:
    """Seleciona o maior componente conectado do primeiro plano preservando furos internos."""
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(binary_mask, connectivity=8)
    if num_labels <= 1:
        return np.zeros_like(binary_mask, dtype=np.uint8)

    # Ignora o label 0 (fundo) e escolhe o componente de maior área.
    areas = stats[1:, cv2.CC_STAT_AREA]
    best_label = int(np.argmax(areas)) + 1
    out = np.where(labels == best_label, 255, 0).astype(np.uint8)
    return out


def segment_object(image_rgb: np.ndarray, max_dim: int = 512) -> SegmentationOutput:
    """Segmenta e representa o objeto de interesse usando Lab + Otsu + morfologia."""
    resized = _resize_if_needed(image_rgb, max_dim=max_dim)
    h, w = resized.shape[:2]

    saliency = _compute_lab_saliency_map(resized)
    _, otsu_mask = cv2.threshold(saliency, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    close_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    open_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    cleaned = cv2.morphologyEx(otsu_mask, cv2.MORPH_CLOSE, close_kernel)
    cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, open_kernel)

    mask = _select_largest_component(cleaned)
    foreground_ratio = float(np.count_nonzero(mask)) / float(h * w)

    if foreground_ratio < 0.01 or foreground_ratio > 0.98:
        # Fallback seguro para imagens degeneradas (ex.: cor sólida ou fundo indistinguível)
        mask = np.zeros((h, w), dtype=np.uint8)
        y0, y1 = int(round(h * 0.10)), int(round(h * 0.90))
        x0, x1 = int(round(w * 0.10)), int(round(w * 0.90))
        mask[y0:y1, x0:x1] = 255
        foreground_ratio = float(np.count_nonzero(mask)) / float(h * w)
        method_used = "fallback_center_roi"
    else:
        method_used = "lab_border_otsu_morph"

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if contours:
        contour = max(contours, key=cv2.contourArea)
        x, y, bw, bh = cv2.boundingRect(contour)
    else:
        contour = None
        x, y, bw, bh = 0, 0, w, h

    roi_rgb = np.ascontiguousarray(resized[y : y + bh, x : x + bw])
    roi_mask = np.ascontiguousarray(mask[y : y + bh, x : x + bw])

    return SegmentationOutput(
        resized_rgb=resized,
        mask=mask,
        contour=contour,
        bbox=(x, y, bw, bh),
        roi_rgb=roi_rgb,
        roi_mask=roi_mask,
        foreground_ratio=foreground_ratio,
        method_used=method_used,
    )


def render_segmentation_artifacts(seg: SegmentationOutput) -> tuple[bytes, bytes]:
    """Renderiza máscara binária e sobreposição visual (overlay) em bytes PNG."""
    ok_mask, mask_buf = cv2.imencode(".png", seg.mask)
    if not ok_mask:
        raise RuntimeError("Falha ao codificar máscara de segmentação em PNG.")

    # Escurece o fundo em 35% na visualização para destacar o objeto segmentado
    overlay_rgb = seg.resized_rgb.astype(np.float32)
    bg_mask = seg.mask == 0
    overlay_rgb[bg_mask] *= 0.35
    overlay_bgr = cv2.cvtColor(np.clip(overlay_rgb, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)

    if seg.contour is not None:
        cv2.drawContours(overlay_bgr, [seg.contour], -1, (90, 220, 0), 2)

    x, y, w, h = seg.bbox
    cv2.rectangle(overlay_bgr, (x, y), (x + max(0, w - 1), y + max(0, h - 1)), (220, 200, 0), 1)

    ok_overlay, overlay_buf = cv2.imencode(".png", overlay_bgr)
    if not ok_overlay:
        raise RuntimeError("Falha ao codificar overlay de segmentação em PNG.")

    return mask_buf.tobytes(), overlay_buf.tobytes()
