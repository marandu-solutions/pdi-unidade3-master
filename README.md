# Sistema Cliente-Servidor de Recuperação de Imagens (CBIR) — TAD0018 / PDI

Projeto da Unidade III da disciplina **TAD0018 — Processamento Digital de Imagens (EAJ/UFRN)**.  
Implementa recuperação de imagens por similaridade visual (**RF01–RF09**, **RN01–RN08**) com duas abordagens de extração de características e indexação vetorial com **FAISS**:

1. **Abordagem Tradicional (PDI):** segmentação em CIE Lab + Otsu + morfologia matemática (`backend/app/pdi/segmentation.py`), extração de contorno completo (`CHAIN_APPROX_NONE`) / ROI e descrição numérica baseada nos descritores das aulas (Fronteira/Região, Assinatura Radial com Momentos Estatísticos, 7 Momentos Invariantes de Hu, Textura Estatística e Matriz de Coocorrência GLCM — **34 dimensões** L2-normalizadas em `backend/app/pdi/traditional.py`).
2. **Abordagem Profunda (DINOv2):** modelo pré-treinado `facebook/dinov2-small` sem *fine-tuning*, extraindo o embedding `[CLS]` L2-normalizado de 384 dimensões (`backend/app/pdi/dinov2.py`).
3. **Indexação & Busca Vetorial:** índices FAISS separados (`IndexFlatIP` sobre vetores normalizados) com persistência em disco + metadados em SQLite (`backend/app/retrieval/faiss_store.py`, `backend/app/db/database.py`).

---

## Pré-requisitos

- **Python 3.11 ou 3.12** gerenciado por [`uv`](https://docs.astral.sh/uv/)
- **Flutter SDK** (opcional para rodar/desenvolver o cliente em modo nativo ou recompilar o bundle web; **não é necessário** se o servidor servir `frontend/build/web` já compilado)

> **Nota sobre os pesos do DINOv2 e o limite de 15 MB do SIGAA:**  
> Os pesos do modelo `facebook/dinov2-small` (~88 MB) **não** acompanham o pacote do projeto. Na primeira execução de indexação ou consulta com DINOv2, o `transformers` baixa e armazena o modelo automaticamente no cache local do Hugging Face (requer conexão com a internet nessa primeira vez).

---

## Como Executar

### 1. Instalar dependências e subir o servidor (FastAPI + Motor PDI/FAISS)

```bash
cd backend
uv sync
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --reload-dir app
```

- Documentação interativa da API (Swagger): `http://127.0.0.1:8000/docs`
- Se `frontend/build/web/index.html` estiver gerado, a interface Flutter Web também é servida automaticamente pelo próprio FastAPI em `http://127.0.0.1:8000/`.

### 2. Executar ou compilar o cliente Flutter (opcional durante o desenvolvimento)

Em modo desenvolvimento (com hot reload):

```bash
cd frontend
flutter pub get
flutter run -d chrome
# ou no macOS Desktop:
flutter run -d macos
```

Para gerar o pacote estático servido diretamente pelo FastAPI:

```bash
cd frontend
flutter build web
```

### 3. Gerar/recriar a mini-base de fumaça (20 imagens + 4 consultas externas)

```bash
cd backend
uv run python scripts/generate_smoke_dataset.py
```

Pela interface Flutter, clique em **"Carregar Mini-Base Demo (20 imagens)"** (ou chame `POST /api/v1/collections/default/seed-smoke`) e faça buscas com as imagens de `data/sample_smoke_queries/`.

### 4. Baixar e indexar o Banco Real de Folhas (PlantVillage + LeafNet75)

A base real de folhas (fora do pacote de 15 MB do SIGAA) é obtida de forma determinística (`seed=42`) a partir do Hugging Face:
- **Base multiclasse (CC0-1.0):** `https://huggingface.co/datasets/BrandonFors/Plant-Diseases-PlantVillage-Dataset` (10 classes curadas: 500 imagens em `data/leaves_real/index/` + 100 consultas externas `RF08` em `data/leaves_real/queries/`)
- **Máscaras *ground truth* (segmentação IoU/Dice):** `https://huggingface.co/datasets/LeafNet75/Leaf-Segmentation-Dataset` (44 pares em `data/leaves_real/masks/`)

```bash
cd backend
# 1) Baixar e organizar data/leaves_real/ (requer internet na primeira execução)
uv run python scripts/prepare_leaves_dataset.py

# 2) Com o servidor FastAPI ativo em 127.0.0.1:8000, indexar as 500 imagens em 'leaves_core'
uv run python scripts/ingest_collection.py --collection leaves_core
```

No cliente Flutter (**OpticLab CBIR**), altere **Coleção ativa** para `leaves_core` e realize buscas com imagens inéditas de `data/leaves_real/queries/`.

Para executar os experimentos dos 3 papéis sobre a base real:

```bash
cd backend
uv run python ../experiments/avaliar_segmentacao_real.py
uv run python ../experiments/benchmark_escalabilidade.py --sizes 50 200 500 1000 5000 --repeats 7 --output ../resultados/escalabilidade_leaves_real/benchmark_faiss.csv
uv run python ../experiments/avaliacao_completa.py --dataset ../data/leaves_real/index --max-images 30 --output ../resultados/avaliacao_leaves_real
uv run python ../experiments/avaliacao_recuperacao.py
```

---

## Testes Automatizados

### Back-end (`pytest`)

```bash
cd backend
uv run pytest -v
```

### Front-end (`flutter analyze` + `flutter test`)

```bash
cd frontend
flutter analyze
flutter test
```

---

## Implementação dos papéis da Unidade III

A arquitetura, os formatos de comunicação, o desenho experimental, as métricas, as limitações e os resultados de referência estão documentados em [`docs/ARQUITETURA_E_EXPERIMENTOS_UNIDADE3.md`](docs/ARQUITETURA_E_EXPERIMENTOS_UNIDADE3.md). Para reproduzir os experimentos de robustez execute `python experiments/avaliacao_completa.py`; para avaliar o crescimento do índice FAISS execute `python experiments/benchmark_escalabilidade.py`. Os comandos e parâmetros estão detalhados no documento.

## Estrutura do Projeto

- `backend/app/pdi/` — Núcleo compartilhado de extração (`TraditionalExtractor`, `DinoV2Extractor`, `segment_object`) garantindo consistência entre indexação e consulta (`RN07`).
- `backend/app/db/` — Persistência SQLite de coleções e metadados.
- `backend/app/retrieval/` — Armazenamento e busca de índices FAISS (`traditional.faiss` e `deep.faiss`).
- `backend/app/api/` — Endpoints REST `/api/v1/*`.
- `frontend/` — Cliente Flutter *thin-client* (Web e macOS).
- `experiments/` — Scripts reproduzíveis de robustez das representações e escalabilidade FAISS.
- `data/sample_smoke/` e `data/sample_smoke_queries/` — Mini-base para testes rápidos.
- `docs/reports/` — Relatórios técnicos (ABNT NBR 10719) e apresentações.
