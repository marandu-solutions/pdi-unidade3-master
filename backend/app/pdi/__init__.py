"""Exports públicos do módulo de Processamento Digital de Imagens."""

from app.pdi.base import ExtractionResult, FeatureExtractor, l2_normalize, load_image_rgb
from app.pdi.dinov2 import DinoV2Extractor
from app.pdi.segmentation import SegmentationOutput, render_segmentation_artifacts, segment_object
from app.pdi.traditional import TraditionalExtractor

__all__ = [
    "DinoV2Extractor",
    "ExtractionResult",
    "FeatureExtractor",
    "SegmentationOutput",
    "TraditionalExtractor",
    "l2_normalize",
    "load_image_rgb",
    "render_segmentation_artifacts",
    "segment_object",
]
