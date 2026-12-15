"""Testes unitários e discriminativos dos extratores PDI tradicional e DINOv2 (Fases 0 e 1)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from app.config import get_settings
from app.pdi import (
    DinoV2Extractor,
    TraditionalExtractor,
    load_image_rgb,
    render_segmentation_artifacts,
    segment_object,
)


def _smoke_images_by_class() -> dict[str, list[Path]]:
    settings = get_settings()
    grouped: dict[str, list[Path]] = {}
    for class_dir in sorted(settings.smoke_data_dir.iterdir()):
        if class_dir.is_dir():
            grouped[class_dir.name] = sorted(class_dir.glob("*.png"))
    return grouped


def _smoke_query_images() -> dict[str, Path]:
    settings = get_settings()
    query_dir = settings.data_dir / "sample_smoke_queries"
    return {
        path.stem.removeprefix("query_"): path
        for path in sorted(query_dir.glob("query_*.png"))
    }


def _mean_intra_inter_similarity(
    vectors_by_class: dict[str, list[np.ndarray]],
) -> tuple[float, float]:
    intra_scores: list[float] = []
    inter_scores: list[float] = []
    classes = list(vectors_by_class.keys())

    for i, c1 in enumerate(classes):
        vecs1 = vectors_by_class[c1]
        for a in range(len(vecs1)):
            for b in range(a + 1, len(vecs1)):
                intra_scores.append(float(np.dot(vecs1[a], vecs1[b])))
        for c2 in classes[i + 1 :]:
            for v1 in vecs1:
                for v2 in vectors_by_class[c2]:
                    inter_scores.append(float(np.dot(v1, v2)))

    return float(np.mean(intra_scores)), float(np.mean(inter_scores))


def test_load_image_rgb_valid_and_invalid() -> None:
    grouped = _smoke_images_by_class()
    assert len(grouped) == 4
    first_path = next(iter(grouped.values()))[0]

    arr_from_path = load_image_rgb(first_path)
    arr_from_bytes = load_image_rgb(first_path.read_bytes())

    assert arr_from_path.ndim == 3
    assert arr_from_path.shape[2] == 3
    assert arr_from_path.dtype == np.uint8
    assert np.array_equal(arr_from_path, arr_from_bytes)

    with pytest.raises(ValueError):
        load_image_rgb(b"not-a-valid-image")
    with pytest.raises(ValueError):
        load_image_rgb(b"")


def test_segmentation_on_smoke_dataset() -> None:
    grouped = _smoke_images_by_class()
    all_paths = [p for paths in grouped.values() for p in paths]
    assert len(all_paths) == 20

    for path in all_paths:
        rgb = load_image_rgb(path)
        seg = segment_object(rgb)
        assert seg.mask.shape == seg.resized_rgb.shape[:2]
        assert set(np.unique(seg.mask)).issubset({0, 255})
        assert 0.02 < seg.foreground_ratio < 0.90
        assert seg.contour is not None
        assert seg.method_used == "lab_border_otsu_morph"

    sample_seg = segment_object(load_image_rgb(all_paths[0]))
    mask_png, overlay_png = render_segmentation_artifacts(sample_seg)
    assert mask_png.startswith(b"\x89PNG")
    assert overlay_png.startswith(b"\x89PNG")


def test_traditional_extractor_contract_and_discrimination() -> None:
    extractor = TraditionalExtractor()
    grouped = _smoke_images_by_class()
    vectors_by_class: dict[str, list[np.ndarray]] = {}

    for label, paths in grouped.items():
        vectors_by_class[label] = []
        for path in paths:
            res = extractor.extract_from_bytes(path.read_bytes())
            assert res.approach == "traditional"
            assert res.dimension == 34
            assert res.vector.shape == (34,)
            assert res.vector.dtype == np.float32
            assert np.isfinite(res.vector).all()
            assert np.linalg.norm(res.vector) == pytest.approx(1.0, abs=1e-5)
            vectors_by_class[label].append(res.vector)

    # Consistência RN07: mesma imagem gera exatamente o mesmo vetor + artefatos opcionais
    sample_bytes = next(iter(grouped.values()))[0].read_bytes()
    res1 = extractor.extract_from_bytes(sample_bytes, include_artifacts=True)
    res2 = extractor.extract_from_bytes(sample_bytes, include_artifacts=False)
    assert np.allclose(res1.vector, res2.vector, atol=1e-6)
    assert res1.artifacts["mask_png_b64"]
    assert res1.artifacts["overlay_png_b64"]
    assert res1.artifacts["segmentation"]["method_used"] == "lab_border_otsu_morph"
    assert set(res1.artifacts["descriptor_blocks"].keys()) == {
        "boundary_region",
        "signature_moments",
        "hu_moments",
        "texture_statistical",
        "texture_cooccurrence",
    }
    assert sum(res1.artifacts["descriptor_blocks"].values()) == 34

    intra, inter = _mean_intra_inter_similarity(vectors_by_class)
    assert intra > inter + 0.15

    # Regressão: todas as 20 imagens da mini-base devem recuperar 5/5 da mesma classe no top-5
    all_indexed = [
        (vec, label)
        for label, vecs in vectors_by_class.items()
        for vec in vecs
    ]
    for label, vecs in vectors_by_class.items():
        for q_vec in vecs:
            top5 = sorted(
                ((float(np.dot(q_vec, vec)), lbl) for vec, lbl in all_indexed),
                key=lambda item: item[0],
                reverse=True,
            )[:5]
            assert sum(1 for _, lbl in top5 if lbl == label) == 5

    # Consultas externas (RF08): top-1 e top-5 devem recuperar a classe correta
    queries = _smoke_query_images()
    assert len(queries) == 4
    hits = 0
    for expected_label, q_path in queries.items():
        q_vec = extractor.extract_from_bytes(q_path.read_bytes()).vector
        ranked = sorted(
            ((float(np.dot(q_vec, vec)), label) for vec, label in all_indexed),
            key=lambda item: item[0],
            reverse=True,
        )
        if ranked[0][1] == expected_label:
            hits += 1
        assert sum(1 for _, lbl in ranked[:5] if lbl == expected_label) == 5
    assert hits == 4


def test_dinov2_extractor_contract_and_discrimination() -> None:
    extractor = DinoV2Extractor(model_name=get_settings().dinov2_model_name, device="auto")
    grouped = _smoke_images_by_class()
    vectors_by_class: dict[str, list[np.ndarray]] = {}

    # Usa 2 amostras por classe para validar discriminação rapidamente
    for label, paths in grouped.items():
        vectors_by_class[label] = []
        for path in paths[:2]:
            res = extractor.extract_from_bytes(path.read_bytes(), include_artifacts=True)
            assert res.approach == "deep"
            assert res.dimension == 384
            assert res.vector.shape == (384,)
            assert res.vector.dtype == np.float32
            assert np.isfinite(res.vector).all()
            assert np.linalg.norm(res.vector) == pytest.approx(1.0, abs=1e-5)
            assert res.artifacts["model_name"] == get_settings().dinov2_model_name
            vectors_by_class[label].append(res.vector)

    # Consistência RN07
    sample_bytes = next(iter(grouped.values()))[0].read_bytes()
    res_a = extractor.extract_from_bytes(sample_bytes)
    res_b = extractor.extract_from_bytes(sample_bytes)
    assert np.allclose(res_a.vector, res_b.vector, atol=1e-5)

    intra, inter = _mean_intra_inter_similarity(vectors_by_class)
    assert intra > inter + 0.10

    # Consultas externas (RF08)
    queries = _smoke_query_images()
    hits = 0
    for expected_label, q_path in queries.items():
        q_vec = extractor.extract_from_bytes(q_path.read_bytes()).vector
        best_label = max(
            (
                (float(np.dot(q_vec, vec)), label)
                for label, vecs in vectors_by_class.items()
                for vec in vecs
            ),
            key=lambda item: item[0],
        )[1]
        if best_label == expected_label:
            hits += 1
    assert hits == 4
