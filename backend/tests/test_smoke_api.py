"""Testes de integração da API REST FastAPI + SQLite + FAISS (Fases 2 e 3)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import create_app
from app.pdi import DinoV2Extractor
from app.services.cbir_service import CbirService


@pytest.fixture(scope="module")
def shared_dino() -> DinoV2Extractor:
    extractor = DinoV2Extractor(model_name=get_settings().dinov2_model_name, device="auto")
    extractor.load()
    return extractor


@pytest.fixture()
def api_client(tmp_path: Path, shared_dino: DinoV2Extractor) -> TestClient:
    base_settings = get_settings()
    test_settings = Settings(
        project_root=base_settings.project_root,
        dinov2_model_name=base_settings.dinov2_model_name,
        dinov2_device=base_settings.dinov2_device,
    )
    # Redireciona data_dir apenas via storage explícito usando Db/Faiss em tmp_path
    service = CbirService.__new__(CbirService)
    # Inicializa apontando storage para tmp_path para não sujar data/storage real
    isolated_settings = Settings.model_construct(
        project_root=tmp_path,
        dinov2_model_name=test_settings.dinov2_model_name,
        dinov2_device=test_settings.dinov2_device,
        traditional_max_dim=test_settings.traditional_max_dim,
        cors_origins=["*"],
    )
    # Copia/aponta smoke_data_dir real criando symlink leve ou subclasse simples
    class _IsolatedSettings(Settings):
        @property
        def smoke_data_dir(self) -> Path:
            return base_settings.smoke_data_dir

    isolated = _IsolatedSettings(
        project_root=tmp_path,
        dinov2_model_name=base_settings.dinov2_model_name,
        dinov2_device=base_settings.dinov2_device,
    )
    del service
    cbir_service = CbirService(isolated, deep_extractor=shared_dino)
    app = create_app(settings=isolated, cbir_service=cbir_service)
    return TestClient(app)


def test_health_and_upload_and_search_flow(api_client: TestClient) -> None:
    health_resp = api_client.get("/api/v1/health")
    assert health_resp.status_code == 200
    health_data = health_resp.json()
    assert health_data["status"] == "ok"
    assert health_data["traditional_dim"] == 34
    assert health_data["deep_dim"] == 384

    # Envia 8 imagens (2 de cada classe da mini-base) para testar RF01 e RF07
    smoke_dir = get_settings().smoke_data_dir
    files_payload = []
    labels_list = []
    for class_dir in sorted(smoke_dir.iterdir()):
        if not class_dir.is_dir():
            continue
        for img_path in sorted(class_dir.glob("*.png"))[:2]:
            files_payload.append(("files", (img_path.name, img_path.read_bytes(), "image/png")))
            labels_list.append(class_dir.name)

    upload_resp = api_client.post(
        "/api/v1/collections/smoke_test/images",
        files=files_payload,
        data={"labels": labels_list},
    )
    assert upload_resp.status_code == 200
    upload_data = upload_resp.json()
    assert upload_data["added_count"] == 8
    assert upload_data["total_images"] == 8

    list_resp = api_client.get("/api/v1/collections/smoke_test/images")
    assert list_resp.status_code == 200
    listed = list_resp.json()
    assert len(listed) == 8
    assert all(item["trad_faiss_id"] is not None and item["deep_faiss_id"] is not None for item in listed)

    # Consulta externa (RF08) na abordagem tradicional (RF03, RF04, RF05, RF06, RF09, RN04)
    query_path = get_settings().data_dir / "sample_smoke_queries" / "query_gear_blue.png"
    trad_resp = api_client.post(
        "/api/v1/search",
        files={"file": (query_path.name, query_path.read_bytes(), "image/png")},
        data={"collection_id": "smoke_test", "approach": "traditional", "top_k": "4"},
    )
    assert trad_resp.status_code == 200
    trad_data = trad_resp.json()
    assert trad_data["approach"] == "traditional"
    assert len(trad_data["results"]) == 4
    scores_trad = [r["score"] for r in trad_data["results"]]
    assert scores_trad == sorted(scores_trad, reverse=True)
    assert trad_data["results"][0]["label"] == "gear_blue"
    assert trad_data["segmentation_mask_b64"]
    assert trad_data["segmentation_overlay_b64"]
    assert trad_data["segmentation_meta"]["method_used"] == "lab_border_otsu_morph"

    # Consulta externa na abordagem profunda DINOv2 (RN05)
    deep_resp = api_client.post(
        "/api/v1/search",
        files={"file": (query_path.name, query_path.read_bytes(), "image/png")},
        data={"collection_id": "smoke_test", "approach": "deep", "top_k": "3"},
    )
    assert deep_resp.status_code == 200
    deep_data = deep_resp.json()
    assert deep_data["approach"] == "deep"
    assert len(deep_data["results"]) == 3
    scores_deep = [r["score"] for r in deep_data["results"]]
    assert scores_deep == sorted(scores_deep, reverse=True)
    assert deep_data["results"][0]["label"] == "gear_blue"
    assert deep_data["segmentation_mask_b64"] is None

    # Verifica download do arquivo da imagem recuperada
    first_img_url = deep_data["results"][0]["image_url"]
    img_file_resp = api_client.get(first_img_url)
    assert img_file_resp.status_code == 200
    assert img_file_resp.content.startswith(b"\x89PNG")

    # Reindexação (RN02, RN07)
    reindex_resp = api_client.post("/api/v1/collections/smoke_test/reindex")
    assert reindex_resp.status_code == 200
    reindex_data = reindex_resp.json()
    assert reindex_data["indexed_count"] == 8
    assert reindex_data["traditional_indexed"] == 8
    assert reindex_data["deep_indexed"] == 8

    # Consulta pós-reindexação mantém mesmo top-1
    trad_after = api_client.post(
        "/api/v1/search",
        files={"file": (query_path.name, query_path.read_bytes(), "image/png")},
        data={"collection_id": "smoke_test", "approach": "traditional", "top_k": "4"},
    )
    assert trad_after.status_code == 200
    assert trad_after.json()["results"][0]["label"] == "gear_blue"


def test_seed_smoke_and_error_handling(api_client: TestClient) -> None:
    seed_resp = api_client.post("/api/v1/collections/seeded/seed-smoke")
    assert seed_resp.status_code == 200
    assert seed_resp.json()["added_count"] == 20

    # Payload corrompido -> 400
    bad_search = api_client.post(
        "/api/v1/search",
        files={"file": ("broken.png", b"not-an-image", "image/png")},
        data={"collection_id": "seeded", "approach": "traditional", "top_k": "5"},
    )
    assert bad_search.status_code == 400

    # Imagem inexistente -> 404
    missing_img = api_client.get("/api/v1/images/does-not-exist/file")
    assert missing_img.status_code == 404

    # Reindex de coleção inexistente -> 404
    missing_reindex = api_client.post("/api/v1/collections/nao_existe/reindex")
    assert missing_reindex.status_code == 404

    # Parâmetros inválidos -> 422
    bad_topk = api_client.post(
        "/api/v1/search",
        files={"file": ("empty.png", b"123", "image/png")},
        data={"collection_id": "seeded", "approach": "traditional", "top_k": "0"},
    )
    assert bad_topk.status_code == 422

    bad_approach = api_client.post(
        "/api/v1/search",
        files={"file": ("empty.png", b"123", "image/png")},
        data={"collection_id": "seeded", "approach": "invalid", "top_k": "5"},
    )
    assert bad_approach.status_code == 422
