"""Gerador determinístico da mini-base de fumaça para validar o pipeline PDI + DINOv2."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np


IMAGE_SIZE = 256


def _make_background(rng: np.random.Generator, base_val: int) -> np.ndarray:
    """Cria um fundo neutro levemente texturizado com gradiente suave."""
    y_grad = np.linspace(-8, 8, IMAGE_SIZE, dtype=np.float32)[:, None]
    x_grad = np.linspace(-6, 6, IMAGE_SIZE, dtype=np.float32)[None, :]
    noise = rng.normal(0.0, 2.5, size=(IMAGE_SIZE, IMAGE_SIZE, 3)).astype(np.float32)

    base = np.full((IMAGE_SIZE, IMAGE_SIZE, 3), float(base_val), dtype=np.float32)
    base[:, :, 0] += y_grad + x_grad * 0.5
    base[:, :, 1] += y_grad * 0.7 - x_grad * 0.4
    base[:, :, 2] += -y_grad * 0.5 + x_grad
    bg = np.clip(base + noise, 210, 248).astype(np.uint8)
    return bg


def _rotate_and_scale_layer(
    fg_rgb: np.ndarray,
    fg_mask: np.ndarray,
    angle_deg: float,
    scale: float,
    shift_x: int,
    shift_y: int,
) -> tuple[np.ndarray, np.ndarray]:
    center = (IMAGE_SIZE / 2.0, IMAGE_SIZE / 2.0)
    mat = cv2.getRotationMatrix2D(center, angle_deg, scale)
    mat[0, 2] += shift_x
    mat[1, 2] += shift_y

    warped_rgb = cv2.warpAffine(
        fg_rgb, mat, (IMAGE_SIZE, IMAGE_SIZE), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0)
    )
    warped_mask = cv2.warpAffine(
        fg_mask, mat, (IMAGE_SIZE, IMAGE_SIZE), flags=cv2.INTER_NEAREST, borderValue=0
    )
    return warped_rgb, warped_mask


def _composite(bg_rgb: np.ndarray, fg_rgb: np.ndarray, fg_mask: np.ndarray) -> np.ndarray:
    """Compõe objeto sobre o fundo com suavização sutil apenas nas bordas."""
    alpha = cv2.GaussianBlur(fg_mask.astype(np.float32) / 255.0, (3, 3), 0)[..., None]
    out = bg_rgb.astype(np.float32) * (1.0 - alpha) + fg_rgb.astype(np.float32) * alpha
    return np.clip(out, 0, 255).astype(np.uint8)


def _draw_leaf_green(rng: np.random.Generator, angle: float, scale: float, sx: int, sy: int) -> np.ndarray:
    bg = _make_background(rng, base_val=234)
    fg = np.zeros((IMAGE_SIZE, IMAGE_SIZE, 3), dtype=np.uint8)
    mask = np.zeros((IMAGE_SIZE, IMAGE_SIZE), dtype=np.uint8)

    # Forma foliar alongada com ponta
    pts = []
    for t in np.linspace(0, 2 * np.pi, 120, endpoint=False):
        rx = 36.0 * np.sin(t) * (1.0 - 0.25 * np.cos(t))
        ry = 76.0 * np.cos(t)
        pts.append([int(round(128 + rx)), int(round(128 + ry))])
    poly = np.array(pts, dtype=np.int32)
    cv2.fillPoly(mask, [poly], 255)

    # Preenchimento verde natural com nervuras
    fg[:, :] = (46, 138, 62)
    cv2.line(fg, (128, 60), (128, 198), (92, 182, 94), 3)
    for offset in (-34, -14, 6, 26, 44):
        cv2.line(fg, (128, 128 + offset), (104, 114 + offset), (84, 170, 88), 2)
        cv2.line(fg, (128, 128 + offset), (152, 114 + offset), (84, 170, 88), 2)

    fg_w, mask_w = _rotate_and_scale_layer(fg, mask, angle, scale, sx, sy)
    return _composite(bg, fg_w, mask_w)


def _draw_citrus_orange(rng: np.random.Generator, angle: float, scale: float, sx: int, sy: int) -> np.ndarray:
    bg = _make_background(rng, base_val=236)
    fg = np.zeros((IMAGE_SIZE, IMAGE_SIZE, 3), dtype=np.uint8)
    mask = np.zeros((IMAGE_SIZE, IMAGE_SIZE), dtype=np.uint8)

    cv2.circle(mask, (128, 128), 58, 255, -1)

    yy, xx = np.mgrid[0:IMAGE_SIZE, 0:IMAGE_SIZE]
    dist = np.sqrt((xx - 112) ** 2 + (yy - 112) ** 2)
    shade = np.clip(1.12 - dist / 140.0, 0.72, 1.15)
    fg[:, :, 0] = np.clip(236 * shade, 0, 255).astype(np.uint8)
    fg[:, :, 1] = np.clip(128 * shade, 0, 255).astype(np.uint8)
    fg[:, :, 2] = np.clip(24 * shade, 0, 255).astype(np.uint8)

    # Poros da casca para textura GLCM/LBP característica
    for _ in range(180):
        px = int(rng.integers(74, 182))
        py = int(rng.integers(74, 182))
        cv2.circle(fg, (px, py), 1, (192, 92, 14), -1)

    fg_w, mask_w = _rotate_and_scale_layer(fg, mask, angle, scale, sx, sy)
    return _composite(bg, fg_w, mask_w)


def _draw_gear_blue(rng: np.random.Generator, angle: float, scale: float, sx: int, sy: int) -> np.ndarray:
    bg = _make_background(rng, base_val=232)
    fg = np.zeros((IMAGE_SIZE, IMAGE_SIZE, 3), dtype=np.uint8)
    mask = np.zeros((IMAGE_SIZE, IMAGE_SIZE), dtype=np.uint8)

    num_teeth = 10
    pts = []
    for i in range(num_teeth * 4):
        theta = 2.0 * np.pi * i / (num_teeth * 4)
        r = 68.0 if (i % 4) in (1, 2) else 52.0
        pts.append([int(round(128 + r * np.cos(theta))), int(round(128 + r * np.sin(theta)))])
    cv2.fillPoly(mask, [np.array(pts, dtype=np.int32)], 255)
    # Furo central (testa preservação de buraco interno na segmentação)
    cv2.circle(mask, (128, 128), 20, 0, -1)

    fg[:, :] = (36, 98, 186)
    cv2.circle(fg, (128, 128), 36, (52, 126, 214), 3)
    cv2.circle(fg, (128, 128), 22, (24, 72, 148), 2)

    fg_w, mask_w = _rotate_and_scale_layer(fg, mask, angle, scale, sx, sy)
    return _composite(bg, fg_w, mask_w)


def _draw_brick_red(rng: np.random.Generator, angle: float, scale: float, sx: int, sy: int) -> np.ndarray:
    bg = _make_background(rng, base_val=235)
    fg = np.zeros((IMAGE_SIZE, IMAGE_SIZE, 3), dtype=np.uint8)
    mask = np.zeros((IMAGE_SIZE, IMAGE_SIZE), dtype=np.uint8)

    cv2.rectangle(mask, (54, 96), (202, 160), 255, -1)
    fg[:, :] = (178, 52, 46)
    # Textura listrada/tijolo
    for x in range(62, 200, 18):
        cv2.line(fg, (x, 96), (x, 160), (140, 36, 32), 2)
    for y in range(108, 158, 16):
        cv2.line(fg, (54, y), (202, y), (204, 82, 74), 2)

    fg_w, mask_w = _rotate_and_scale_layer(fg, mask, angle, scale, sx, sy)
    return _composite(bg, fg_w, mask_w)


DRAWERS = {
    "leaf_green": _draw_leaf_green,
    "citrus_orange": _draw_citrus_orange,
    "gear_blue": _draw_gear_blue,
    "brick_red": _draw_brick_red,
}


def generate_dataset(project_root: Path, seed: int = 42) -> tuple[int, int]:
    rng = np.random.default_rng(seed)
    smoke_dir = project_root / "data" / "sample_smoke"
    query_dir = project_root / "data" / "sample_smoke_queries"
    smoke_dir.mkdir(parents=True, exist_ok=True)
    query_dir.mkdir(parents=True, exist_ok=True)

    collection_count = 0
    query_count = 0

    collection_variants = [
        (-22.0, 0.90, -10, 6),
        (-8.0, 1.00, 8, -8),
        (5.0, 1.06, -6, -6),
        (16.0, 0.95, 10, 8),
        (26.0, 0.88, 0, 10),
    ]

    for label, drawer in DRAWERS.items():
        class_dir = smoke_dir / label
        class_dir.mkdir(parents=True, exist_ok=True)
        for idx, (angle, scale, sx, sy) in enumerate(collection_variants, start=1):
            img_rgb = drawer(rng, angle, scale, sx, sy)
            out_path = class_dir / f"{label}_{idx:02d}.png"
            cv2.imwrite(str(out_path), cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR))
            collection_count += 1

        # Consulta externa com pose inédita (RF08)
        q_rgb = drawer(rng, 34.0, 0.93, -12, -10)
        q_path = query_dir / f"query_{label}.png"
        cv2.imwrite(str(q_path), cv2.cvtColor(q_rgb, cv2.COLOR_RGB2BGR))
        query_count += 1

    return collection_count, query_count


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    n_col, n_q = generate_dataset(root)
    print(f"Geradas {n_col} imagens de coleção em data/sample_smoke/ e {n_q} consultas externas em data/sample_smoke_queries/.")
