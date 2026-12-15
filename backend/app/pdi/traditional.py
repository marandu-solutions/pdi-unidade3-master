"""Extração tradicional de características baseada nos descritores das aulas (RF09, RN03, RN04, RN06, RN07)."""

from __future__ import annotations

import base64
import math

import cv2
import numpy as np

from app.pdi.base import ExtractionResult, FeatureExtractor, l2_normalize
from app.pdi.segmentation import SegmentationOutput, render_segmentation_artifacts, segment_object


class TraditionalExtractor(FeatureExtractor):
    """Extrai descritores de fronteira, assinatura, momentos de Hu e textura sobre a região segmentada."""

    approach = "traditional"
    # 4 (Fronteira/Região) + 4 (Assinatura) + 7 (Hu) + 7 (Textura Estatística) + 12 (Coocorrência GLCM)
    _DIMENSION = 34
    # Escalas calibradas pela ordem polinomial de cada momento de Hu para compressão suave sem descontinuidade em zero.
    _HU_SCALES = np.array([1.0, 1e-3, 1e-4, 1e-4, 1e-7, 1e-5, 1e-7], dtype=np.float64)

    def __init__(
        self,
        *,
        max_dim: int = 512,
        w_boundary_region: float = 0.22,
        w_signature: float = 0.18,
        w_hu: float = 0.25,
        w_stat_tex: float = 0.18,
        w_glcm: float = 0.17,
    ) -> None:
        self.max_dim = max_dim
        self.weights = {
            "boundary_region": float(w_boundary_region),
            "signature": float(w_signature),
            "hu": float(w_hu),
            "stat_tex": float(w_stat_tex),
            "glcm": float(w_glcm),
        }

    @property
    def dimension(self) -> int:
        return self._DIMENSION

    def _extract_boundary_region(self, seg: SegmentationOutput) -> np.ndarray:
        """Descritores simples de fronteira e região: compacticidade, circularidade, excentricidade e retângulo básico."""
        if seg.contour is None:
            return np.zeros(4, dtype=np.float32)

        contour = seg.contour
        area = float(cv2.contourArea(contour))
        perimeter = float(cv2.arcLength(contour, True))
        if area <= 1e-6 or perimeter <= 1e-6:
            return np.zeros(4, dtype=np.float32)

        # Slide 49: compacticidade = P^2 / (4 * pi * A), escalada para manter faixa balanceada
        compactness = (perimeter**2) / (4.0 * math.pi * area + 1e-8)
        compactness_scaled = float(np.clip(min(compactness, 5.0) / 5.0, 0.0, 1.0))

        # Slide 9 e 51: circularidade = (4 * pi * A) / P^2
        circularity = float(np.clip((4.0 * math.pi * area) / (perimeter**2 + 1e-8), 0.0, 1.0))

        # Slide 24 e 50: excentricidade elíptica via ajuste de elipse à fronteira
        if len(contour) >= 5:
            _, axes, _ = cv2.fitEllipse(contour)
            major = max(float(axes[0]), float(axes[1])) / 2.0
            minor = min(float(axes[0]), float(axes[1])) / 2.0
            if major > 1e-6:
                eccentricity = math.sqrt(max(0.0, 1.0 - (minor / major) ** 2))
            else:
                eccentricity = 0.0
        else:
            m = cv2.moments(seg.mask)
            mu20, mu02, mu11 = m["mu20"], m["mu02"], m["mu11"]
            common = math.sqrt(max(0.0, 4.0 * mu11 * mu11 + (mu20 - mu02) ** 2))
            l1 = (mu20 + mu02 + common) * 0.5
            l2 = max(0.0, (mu20 + mu02 - common) * 0.5)
            eccentricity = math.sqrt(max(0.0, 1.0 - l2 / (l1 + 1e-8))) if l1 > 1e-8 else 0.0

        # Slides 8, 10 e 23: razão entre eixos do menor retângulo envolvente (Retângulo Básico)
        _, (rw, rh), _ = cv2.minAreaRect(contour)
        rect_axis_ratio = float(min(rw, rh) / (max(rw, rh) + 1e-8)) if max(rw, rh) > 1e-6 else 0.0

        raw = np.array(
            [compactness_scaled, circularity, eccentricity, rect_axis_ratio],
            dtype=np.float32,
        )
        return l2_normalize(raw)

    def _extract_signature_moments(self, seg: SegmentationOutput) -> np.ndarray:
        """Momentos estatísticos da assinatura radial normalizada em relação ao centroide."""
        if seg.contour is None or len(seg.contour) < 3:
            return np.zeros(4, dtype=np.float32)

        contour = seg.contour
        m = cv2.moments(contour)
        if abs(m["m00"]) <= 1e-8:
            return np.zeros(4, dtype=np.float32)

        cx = m["m10"] / m["m00"]
        cy = m["m01"] / m["m00"]
        pts = contour.reshape(-1, 2).astype(np.float32)
        radii = np.linalg.norm(pts - np.array([cx, cy], dtype=np.float32), axis=1)

        max_r = float(np.max(radii))
        if max_r <= 1e-8:
            return np.zeros(4, dtype=np.float32)

        # Normalização pela distância máxima garante invariância à escala uniforme (Slide 19)
        f_norm = radii / max_r
        mean_val = float(np.mean(f_norm))
        std_val = float(np.std(f_norm))

        if std_val < 1e-6:
            skew_val = 0.0
            kurt_val = 0.0
        else:
            from scipy.stats import kurtosis, skew

            skew_val = float(skew(f_norm)) / 3.0
            kurt_val = float(kurtosis(f_norm, fisher=False)) / 6.0

        raw = np.array([mean_val, std_val, skew_val, kurt_val], dtype=np.float32)
        return l2_normalize(raw)

    def _extract_hu_moments(self, seg: SegmentationOutput) -> np.ndarray:
        """Sete momentos invariantes de Hu com compressão logarítmica suave e contínua (Slides 42–48)."""
        moments = cv2.moments(seg.mask, binaryImage=True)
        hu = cv2.HuMoments(moments).reshape(-1)
        log_hu = np.sign(hu) * np.log10(1.0 + np.abs(hu) / self._HU_SCALES)
        return l2_normalize(log_hu)

    def _extract_statistical_texture(
        self, seg: SegmentationOutput, gray_full: np.ndarray
    ) -> np.ndarray:
        """Textura estatística (Tabela 11.2 / Slides 19–21, 47, 52–53) sobre os pixels segmentados."""
        fg_mask = seg.mask > 0
        vals = gray_full[fg_mask].astype(np.float32)
        if vals.size == 0:
            return np.zeros(7, dtype=np.float32)

        mean_norm = float(np.mean(vals)) / 255.0
        std_val = float(np.std(vals))
        std_norm = std_val / 255.0
        var_norm = (std_val / 255.0) ** 2
        # Slide 19: R(z) = 1 - 1 / (1 + sigma^2_norm)
        smoothness_r = 1.0 - (1.0 / (1.0 + var_norm))

        if std_val < 1e-6:
            skew_val = 0.0
            kurt_val = 0.0
        else:
            from scipy.stats import kurtosis, skew

            skew_val = float(skew(vals)) / 3.0
            kurt_val = float(kurtosis(vals, fisher=False)) / 6.0

        # Slides 20–21 e 52–53: histograma normalizado dentro da máscara para uniformidade e entropia
        hist = cv2.calcHist([gray_full], [0], seg.mask, [256], [0, 256]).reshape(-1)
        total = float(hist.sum())
        if total <= 1e-8:
            uniformity = 0.0
            entropy_norm = 0.0
        else:
            p = hist / total
            uniformity = float(np.sum(p**2))
            p_nz = p[p > 0]
            entropy = float(-np.sum(p_nz * np.log2(p_nz)))
            entropy_norm = entropy / 8.0  # Máximo teórico para L=256 é log2(256) = 8 bits

        raw = np.array(
            [mean_norm, std_norm, smoothness_r, skew_val, kurt_val, uniformity, entropy_norm],
            dtype=np.float32,
        )
        return l2_normalize(raw)

    def _extract_cooccurrence_texture(
        self, roi_gray: np.ndarray, roi_mask: np.ndarray
    ) -> np.ndarray:
        """Descritores estruturais da Matriz de Coocorrência G (Slides 30–37, Tabela 11.4) só na ROI."""
        h, w = roi_gray.shape[:2]
        if h < 3 or w < 3 or not np.any(roi_mask > 0):
            return np.zeros(12, dtype=np.float32)

        levels = 32
        quantized = (roi_gray // (256 // levels)).astype(np.int32)
        quantized = np.clip(quantized, 0, levels - 1)
        fg = roi_mask > 0

        idx_grid = np.arange(levels, dtype=np.float64)
        ii, jj = np.meshgrid(idx_grid, idx_grid, indexing="ij")
        diff_abs = np.abs(ii - jj)
        diff_sq = (ii - jj) ** 2
        max_entropy = 2.0 * math.log2(levels)

        directions = [(0, 1), (-1, 1), (-1, 0), (-1, -1)]
        feats: list[float] = []

        for d in (1, 2):
            dir_metrics: list[list[float]] = [[] for _ in range(6)]
            for dy, dx in directions:
                dy_d = dy * d
                dx_d = dx * d

                y0_src = max(0, -dy_d)
                y1_src = min(h, h - dy_d)
                x0_src = max(0, -dx_d)
                x1_src = min(w, w - dx_d)

                if y1_src <= y0_src or x1_src <= x0_src:
                    continue

                y0_dst = y0_src + dy_d
                y1_dst = y1_src + dy_d
                x0_dst = x0_src + dx_d
                x1_dst = x1_src + dx_d

                valid = fg[y0_src:y1_src, x0_src:x1_src] & fg[y0_dst:y1_dst, x0_dst:x1_dst]
                if not np.any(valid):
                    continue

                a = quantized[y0_src:y1_src, x0_src:x1_src][valid]
                b = quantized[y0_dst:y1_dst, x0_dst:x1_dst][valid]

                # Matriz simétrica G somando (a, b) e (b, a) como no formalismo dos slides
                g_mat = np.zeros((levels, levels), dtype=np.float64)
                np.add.at(g_mat, (a, b), 1.0)
                np.add.at(g_mat, (b, a), 1.0)
                total = float(g_mat.sum())
                if total <= 0.0:
                    continue

                p = g_mat / total

                # 1. Probabilidade máxima (Slide 34)
                max_prob = float(np.max(p))

                # 2. Correlação (Slides 33–34)
                pr = p.sum(axis=1)
                pc = p.sum(axis=0)
                mr = float(np.sum(idx_grid * pr))
                mc = float(np.sum(idx_grid * pc))
                sr = math.sqrt(float(np.sum(((idx_grid - mr) ** 2) * pr)))
                sc = math.sqrt(float(np.sum(((idx_grid - mc) ** 2) * pc)))
                if sr > 1e-8 and sc > 1e-8:
                    corr = float(np.sum(((ii - mr) * (jj - mc) * p) / (sr * sc)))
                else:
                    corr = 0.0

                # 3. Contraste normalizado por (K - 1)^2 (Slide 34)
                contrast = float(np.sum(diff_sq * p)) / float((levels - 1) ** 2)

                # 4. Uniformidade / Energia (Slide 35)
                uniformity = float(np.sum(p**2))

                # 5. Homogeneidade: sum(p_ij / (1 + |i - j|)) (Slide 35)
                homogeneity = float(np.sum(p / (1.0 + diff_abs)))

                # 6. Entropia normalizada por 2*log2(K) (Slide 35)
                p_nz = p[p > 0]
                entropy = float(-np.sum(p_nz * np.log2(p_nz))) / max_entropy

                for k, val in enumerate(
                    (max_prob, corr, contrast, uniformity, homogeneity, entropy)
                ):
                    dir_metrics[k].append(val)

            for metric_vals in dir_metrics:
                feats.append(float(np.mean(metric_vals)) if metric_vals else 0.0)

        return l2_normalize(np.asarray(feats, dtype=np.float32))

    def extract(self, image_rgb: np.ndarray, *, include_artifacts: bool = False) -> ExtractionResult:
        seg = segment_object(image_rgb, max_dim=self.max_dim)
        gray_full = cv2.cvtColor(seg.resized_rgb, cv2.COLOR_RGB2GRAY)
        roi_gray = cv2.cvtColor(seg.roi_rgb, cv2.COLOR_RGB2GRAY)

        boundary_vec = self._extract_boundary_region(seg) * self.weights["boundary_region"]
        sig_vec = self._extract_signature_moments(seg) * self.weights["signature"]
        hu_vec = self._extract_hu_moments(seg) * self.weights["hu"]
        stat_vec = self._extract_statistical_texture(seg, gray_full) * self.weights["stat_tex"]
        glcm_vec = self._extract_cooccurrence_texture(roi_gray, seg.roi_mask) * self.weights["glcm"]

        combined = l2_normalize(
            np.concatenate([boundary_vec, sig_vec, hu_vec, stat_vec, glcm_vec])
        )

        artifacts: dict[str, object] = {}
        if include_artifacts:
            mask_png, overlay_png = render_segmentation_artifacts(seg)
            artifacts = {
                "mask_png_bytes": mask_png,
                "overlay_png_bytes": overlay_png,
                "mask_png_b64": base64.b64encode(mask_png).decode("ascii"),
                "overlay_png_b64": base64.b64encode(overlay_png).decode("ascii"),
                "segmentation": {
                    "method_used": seg.method_used,
                    "foreground_ratio": round(seg.foreground_ratio, 4),
                    "bbox": list(seg.bbox),
                },
                "descriptor_blocks": {
                    "boundary_region": 4,
                    "signature_moments": 4,
                    "hu_moments": 7,
                    "texture_statistical": 7,
                    "texture_cooccurrence": 12,
                },
            }

        return ExtractionResult(
            vector=combined,
            approach="traditional",
            dimension=self._DIMENSION,
            artifacts=artifacts,
        )
