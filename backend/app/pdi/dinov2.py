"""Extração profunda de características visuais com DINOv2 pré-treinado (RN05, RN06, RN07)."""

from __future__ import annotations

import threading
from typing import Any

import numpy as np
# torch precisa ser importado antes do faiss no macOS arm64 para evitar segfault de pthread_mutex_init com dois libomp.dylib.
import torch
from PIL import Image

from app.pdi.base import ExtractionResult, FeatureExtractor, l2_normalize


def resolve_device(requested: str = "auto") -> torch.device:
    """Seleciona o melhor acelerador disponível respeitando preferência explícita."""
    if requested != "auto":
        return torch.device(requested)
    if torch.backends.mps.is_available():
        return torch.device("mps")
    if torch.cuda.is_available():
        return torch.device("cuda")
    return torch.device("cpu")


class DinoV2Extractor(FeatureExtractor):
    """Extrator de embeddings [CLS] usando DINOv2 pré-treinado sem ajuste fino."""

    approach = "deep"

    def __init__(self, model_name: str = "facebook/dinov2-small", device: str = "auto") -> None:
        self.model_name = model_name
        self._requested_device = device
        self._device: torch.device | None = None
        self._processor: Any = None
        self._model: Any = None
        self._default_dim = 384 if "small" in model_name else 768
        self._load_lock = threading.Lock()

    @property
    def dimension(self) -> int:
        if self._model is not None and hasattr(self._model.config, "hidden_size"):
            return int(self._model.config.hidden_size)
        return self._default_dim

    def load(self) -> None:
        """Carrega o modelo e o processador DINOv2 sob demanda."""
        if self._model is not None and self._processor is not None:
            return
        with self._load_lock:
            if self._model is not None and self._processor is not None:
                return
            # Importação tardia: permite utilizar a abordagem tradicional e a API sem
            # carregar Transformers e os pesos DINOv2 até que a busca profunda seja solicitada.
            try:
                from transformers import AutoImageProcessor, AutoModel
            except ImportError as exc:
                raise RuntimeError(
                    "A abordagem profunda requer a dependência transformers. "
                    "Instale as dependências do backend (uv sync)."
                ) from exc
            self._device = resolve_device(self._requested_device)
            self._processor = AutoImageProcessor.from_pretrained(self.model_name)
            self._model = AutoModel.from_pretrained(self.model_name)
            self._model.eval()
            self._model.to(self._device)

    def _forward_cls(self, image_rgb: np.ndarray) -> np.ndarray:
        assert self._processor is not None and self._model is not None and self._device is not None
        pil_image = Image.fromarray(image_rgb)
        inputs = self._processor(images=pil_image, return_tensors="pt")
        inputs = {k: v.to(self._device) for k, v in inputs.items()}
        with torch.inference_mode():
            outputs = self._model(**inputs)
            cls_token = outputs.last_hidden_state[:, 0, :].squeeze(0)
            return cls_token.detach().cpu().numpy()

    def extract(self, image_rgb: np.ndarray, *, include_artifacts: bool = False) -> ExtractionResult:
        self.load()
        try:
            cls_vec = self._forward_cls(image_rgb)
        except RuntimeError:
            # Fallback seguro caso algum operador não rode no backend MPS
            if self._device is not None and self._device.type != "cpu":
                self._device = torch.device("cpu")
                self._model.to(self._device)
                cls_vec = self._forward_cls(image_rgb)
            else:
                raise

        normalized = l2_normalize(cls_vec)
        artifacts: dict[str, Any] = {}
        if include_artifacts:
            artifacts = {
                "model_name": self.model_name,
                "device": str(self._device),
            }

        return ExtractionResult(
            vector=normalized,
            approach="deep",
            dimension=int(normalized.shape[0]),
            artifacts=artifacts,
        )
