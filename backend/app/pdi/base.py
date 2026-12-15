"""Contratos e utilitários compartilhados para extração consistente (RN07)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from typing import Any, Literal

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

ApproachName = Literal["traditional", "deep"]


def load_image_rgb(source: bytes | str | Path | Image.Image | np.ndarray) -> np.ndarray:
    """Decodifica uma imagem para array RGB uint8 contíguo, corrigindo orientação EXIF."""
    if isinstance(source, np.ndarray):
        arr = source
        if arr.ndim == 2:
            arr = np.stack([arr, arr, arr], axis=-1)
        elif arr.ndim == 3 and arr.shape[2] == 4:
            arr = arr[:, :, :3]
        elif arr.ndim != 3 or arr.shape[2] != 3:
            raise ValueError(f"Array de imagem inválido com shape {arr.shape}.")
        if arr.dtype != np.uint8:
            arr = np.clip(arr, 0, 255).astype(np.uint8)
        return np.ascontiguousarray(arr, dtype=np.uint8)

    try:
        if isinstance(source, bytes):
            if not source:
                raise ValueError("Payload de imagem vazio.")
            img = Image.open(BytesIO(source))
        elif isinstance(source, (str, Path)):
            img = Image.open(Path(source))
        elif isinstance(source, Image.Image):
            img = source
        else:
            raise ValueError(f"Tipo de entrada de imagem não suportado: {type(source)!r}")

        with img:
            oriented = ImageOps.exif_transpose(img)
            rgb = oriented.convert("RGB")
            return np.ascontiguousarray(np.asarray(rgb, dtype=np.uint8), dtype=np.uint8)
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValueError(f"Não foi possível decodificar a imagem: {exc}") from exc


def l2_normalize(vector: np.ndarray) -> np.ndarray:
    """Normaliza vetor 1D para norma euclidiana unitária em float32."""
    vec = np.asarray(vector, dtype=np.float32).reshape(-1)
    if vec.size == 0:
        return vec
    vec = np.nan_to_num(vec, nan=0.0, posinf=0.0, neginf=0.0)
    norm = float(np.linalg.norm(vec))
    if norm > 1e-12:
        return (vec / norm).astype(np.float32)
    return np.zeros_like(vec, dtype=np.float32)


@dataclass(frozen=True)
class ExtractionResult:
    """Resultado padronizado da extração de características para indexação e consulta."""

    vector: np.ndarray
    approach: ApproachName
    dimension: int
    artifacts: dict[str, Any] = field(default_factory=dict)


class FeatureExtractor(ABC):
    """Interface única usada tanto na indexação quanto na consulta para cumprir o RN07."""

    approach: ApproachName

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Dimensão fixa dos vetores produzidos pelo extrator."""

    @abstractmethod
    def extract(self, image_rgb: np.ndarray, *, include_artifacts: bool = False) -> ExtractionResult:
        """Extrai vetor de características L2-normalizado a partir de uma imagem RGB uint8."""

    def extract_from_bytes(
        self, raw_bytes: bytes, *, include_artifacts: bool = False
    ) -> ExtractionResult:
        """Carrega bytes de imagem de forma consistente e executa a extração."""
        image_rgb = load_image_rgb(raw_bytes)
        return self.extract(image_rgb, include_artifacts=include_artifacts)
