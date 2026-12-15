"""Ponto de entrada FastAPI do servidor CBIR (TAD0018 / PDI)."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import router as api_router
from app.config import Settings, get_settings
from app.services.cbir_service import CbirService


def create_app(
    settings: Settings | None = None,
    cbir_service: CbirService | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    service = cbir_service or CbirService(cfg)

    app = FastAPI(
        title="CBIR PDI API — Unidade III (TAD0018)",
        version="0.1.0",
        description="API cliente-servidor para recuperação de imagens por similaridade visual (PDI Tradicional + DINOv2 + FAISS).",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.settings = cfg
    app.state.cbir_service = service
    app.include_router(api_router)

    web_build_dir = cfg.project_root / "frontend" / "build" / "web"
    if (web_build_dir / "index.html").exists():
        app.mount("/", StaticFiles(directory=str(web_build_dir), html=True), name="flutter-web")
    else:

        @app.get("/", include_in_schema=False)
        def root_info() -> dict[str, str]:
            return {
                "status": "ok",
                "service": "CBIR PDI API — Unidade III (TAD0018)",
                "docs": "/docs",
                "health": "/api/v1/health",
            }

    return app


app = create_app()
