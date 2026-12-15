"""Configurações centralizadas do back-end CBIR."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configurações carregadas via variáveis de ambiente (prefixo CBIR_)."""

    model_config = SettingsConfigDict(env_prefix="CBIR_", extra="ignore")

    project_root: Path = Path(__file__).resolve().parents[2]
    dinov2_model_name: str = "facebook/dinov2-small"
    dinov2_device: str = "auto"
    traditional_max_dim: int = 512
    cors_origins: list[str] = ["*"]

    @property
    def data_dir(self) -> Path:
        return self.project_root / "data"

    @property
    def storage_dir(self) -> Path:
        return self.data_dir / "storage"

    @property
    def smoke_data_dir(self) -> Path:
        return self.data_dir / "sample_smoke"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Retorna instância cacheada das configurações."""
    return Settings()
