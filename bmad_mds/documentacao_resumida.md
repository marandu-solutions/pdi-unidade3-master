# Documentação Resumida do Sistema — OpticLab CBIR (Guia de Apresentação & Arguição)

**Disciplina:** TAD0018 — Processamento Digital de Imagens (EAJ/UFRN)  
**Projeto:** Unidade III — Sistema Cliente-Servidor de Recuperação de Informação por Imagem (CBIR)  
**Nome do Sistema:** **OpticLab CBIR**

> **Resumo em 30 segundos (o que dizer primeiro ao professor):**  
> *"Construímos um sistema cliente-servidor de recuperação de imagens por similaridade visual. O front-end é um cliente leve em Flutter (`OpticLab CBIR`), totalmente desacoplado de qualquer cálculo matemático, que se comunica via API REST (FastAPI) com o back-end em Python. No servidor, toda imagem indexada ou consultada passa exatamente pelo mesmo pipeline (`RN07`): uma abordagem tradicional explícita de PDI — segmentação em CIE Lab + Otsu + morfologia, representação por máscara e contorno completo (`CHAIN_APPROX_NONE`), e descrição numérica de **34 dimensões** alinhada às aulas (descritores de fronteira/região, assinatura radial com momentos estatísticos, 7 momentos invariantes de Hu, textura estatística e matriz de coocorrência GLCM) — e uma abordagem profunda com o modelo DINOv2 pré-treinado (`facebook/dinov2-small`, 384 dimensões). Os vetores L2-normalizados são indexados em índices FAISS separados (`IndexFlatIP`), equivalendo à similaridade de cosseno exata, enquanto os metadados ficam em SQLite."*

---

## 1. Arquitetura Completa do Sistema (Visão Macro)

```mermaid
flowchart TB
    U["Usuario / Avaliador"] -->|"Interage na UI (Web ou macOS)"| FL

    subgraph Client["Cliente (Thin Client — Flutter / Dart 3)"]
        FL["OpticLab CBIR (HomeScreen + Widgets)"]
        HTTP["CbirApiClient (HTTP / Multipart)"]
        FL --> HTTP
    end

    HTTP -->|"REST JSON + multipart/form-data (/api/v1/*)"| API
    API -->|"Serve build/web estatico em / (opcional)"| U

    subgraph Server["Servidor Python 3.12 (FastAPI + Uvicorn + uv)"]
        API["FastAPI App + CORSMiddleware + Pydantic v2"]
        SVC["CbirService (Fonte Unica da Verdade — RN07)"]
        API --> SVC

        subgraph PDI["Motor de Extracao Compartilhado (backend/app/pdi/)"]
            TRAD["TraditionalExtractor (34d): Lab/Otsu -> Contorno/ROI -> Fronteira + Assinatura + Hu + Text. Estatistica + GLCM"]
            DINO["DinoV2Extractor (384d): facebook/dinov2-small [CLS]"]
        end

        subgraph Storage["Persistencia e Recuperacao Vetorial"]
            FAISS["FaissIndexStore: IndexFlatIP (traditional.faiss & deep.faiss)"]
            SQL["Database SQLite (cbir.sqlite3): collections & images"]
            FS["Storage Local (data/storage/collections/)"]
        end

        SVC --> TRAD
        SVC --> DINO
        TRAD -->|"Vetor 34d L2-norm + Mascara/Overlay PNG"| FAISS
        DINO -->|"Vetor 384d L2-norm"| FAISS
        SVC <-->|"Metadados e IDs FAISS"| SQL
        SVC <-->|"Arquivos binarios das imagens"| FS
    end
```

### Princípios Arquiteturais Essenciais
1. **Separação Cliente-Servidor (`RN01`):** o cliente Flutter nunca lê o disco do servidor, nunca acessa SQLite/FAISS e nunca calcula descritores em Dart.
2. **Fonte Única de Extração (`RN07`):** `CbirService.add_images`, `CbirService.reindex_collection` e `CbirService.search` chamam exatamente as mesmas classes `TraditionalExtractor` e `DinoV2Extractor` (`FeatureExtractor`), garantindo que o vetor da consulta tenha exatamente o mesmo pré-processamento e escala do vetor indexado.
3. **Índices Separados por Abordagem (`RN02`, `RN06`):** cada coleção mantém dois arquivos FAISS independentes (`traditional.faiss` com 34 dimensões e `deep.faiss` com 384 dimensões) usando produto interno (`IndexFlatIP`) sobre vetores L2-normalizados (= similaridade de cosseno exata).

---

## 2. Mapa Rápido de Requisitos do Edital (`RF01–RF09` e `RN01–RN08`)

| Código | O que o Edital Pede | Como foi Implementado no Sistema |
| :--- | :--- | :--- |
| **RF01** | Criação e armazenamento de coleção de imagens | `POST /api/v1/collections/{cid}/images` e `seed-smoke`, salvando arquivos em `data/storage/collections/<cid>/`, metadados no SQLite e vetores no FAISS. |
| **RF02** | Consulta usando uma imagem de entrada | `QueryScannerCard` envia a imagem via `POST /api/v1/search` (`multipart/form-data`). |
| **RF03** | Seleção da abordagem na consulta | `_ApproachSelector` no Flutter permite escolher **Tradicional**, **DINOv2** ou **Comparar** (dispara ambas em paralelo). |
| **RF04** | Disponibilizar duas abordagens | `TraditionalExtractor` (PDI clássico) e `DinoV2Extractor` (aprendizado profundo). |
| **RF05** | Resultados ordenados por similaridade | `FaissIndexStore.search()` retorna top-K ordenado em ordem decrescente de score cosseno. |
| **RF06** | Configurar quantidade de resultados (`top-k`) | `Slider` de `1` a `20` na UI (API valida `1 <= top_k <= 50`). |
| **RF07** | Informações que identifiquem as imagens | Cards exibem rank, miniatura, nome do arquivo, rótulo/classe, score (%) e distância; clique abre modal com ID, dimensões `W×H` e abordagem. |
| **RF08** | Consultas com imagens externas à coleção | `POST /api/v1/search` aceita qualquer imagem enviada pelo usuário sem exigir que ela esteja indexada (validado com `data/sample_smoke_queries/`). |
| **RF09** | Descritores numéricos dos objetos segmentados | `TraditionalExtractor` gera vetor de 34 floats exclusivamente a partir da máscara/contorno/ROI segmentados por `segment_object()`. |
| **RN01** | Arquitetura cliente-servidor | Front-end Flutter comunicando por HTTP REST/JSON com servidor FastAPI. |
| **RN02** | Utilizar FAISS para indexação e recuperação | `FaissIndexStore` com `faiss.IndexFlatIP` persistido via `faiss.write_index` / `read_index`. |
| **RN03** | Segmentação, representação e descrição adequadas | CIE Lab + Otsu + morfologia + maior componente conectado + contorno completo (`CHAIN_APPROX_NONE`) + Fronteira/Região, Assinatura, Hu, Textura Estatística e GLCM. |
| **RN04** | Saída da segmentação alimenta representação e descrição | `segment_object()` produz `SegmentationOutput` (`mask`, `contour`, `roi_rgb`, `roi_mask`), consumido diretamente por todos os blocos descritores. |
| **RN05** | Abordagem profunda com DINOv2 pré-treinado | `DinoV2Extractor` carrega `facebook/dinov2-small` em `eval()` sob `torch.inference_mode()`, sem treinamento. |
| **RN06** | Representações compatíveis com similaridade vetorial | Vetores `float32` L2-normalizados (`norm ≈ 1.0`) em ambas as abordagens. |
| **RN07** | Consistência entre indexação e consulta | Ambos os fluxos compartilham `load_image_rgb()` e as mesmas instâncias de `FeatureExtractor`. |
| **RN08** | Documentação suficiente de instalação e execução | [README.md](file:///Users/handersonlima/Desktop/pdi-unidade3/README.md) na raiz + Swagger automático em `/docs`. |

---

## 3. Front-end — Cliente Flutter (`OpticLab CBIR`)

### Stack & Pacotes Utilizados (`frontend/pubspec.yaml`)
- **Framework:** Flutter (`Dart ^3.12.2`, alvos habilitados: **Web** e **macOS Desktop**).
- **`http (^1.7.0)`:** comunicação REST + envio `multipart/form-data` usando bytes (`MultipartFile.fromBytes`), garantindo portabilidade idêntica entre navegador Web e app macOS.
- **`file_picker (^13.6.1)`:** seleção de imagem de consulta (`FilePicker.pickFile`) e múltiplos arquivos para coleção (`FilePicker.pickFiles`), lidos uniformemente via `await file.readAsBytes()`.
- **`google_fonts (^8.2.1)`:** `Space Grotesk` (títulos), `Inter` (interface) e `JetBrains Mono` (dimensões, scores, latência e telemetria).
- **`fl_chart (^1.3.2)`:** gráfico de barras animado no modo único e gráfico de linhas sobrepostas no modo comparação.
- **`flutter_animate (^4.5.2)`:** entradas escalonadas dos cards de resultado e efeito *shimmer* nos skeletons de carregamento.

### Organização da Tela e Componentes Visuais (`frontend/lib/`)
- **Tema Dual (`theme/app_theme.dart`):** **Optical Studio Dark** por padrão (`#0A0E17` / `#111827` com acentos ciano `#22D3EE` para FAISS, esmeralda `#10B981` para PDI Tradicional, violeta `#A855F7` para DINOv2 e âmbar `#F59E0B` para `#1`) + **Lab Light** alternável no topo para projetor de sala de aula.
- **Workbench Split-Pane (`screens/home_screen.dart`):**
  - **Top Bar full-width fixa:** marca, status em tempo real da API (`API Online • 34d / 384d • N imgs`), botão Dark/Light e refresh.
  - **Sidebar Esquerda fixa (`356px` em telas `>= 1024px`)** com scroll independente: campo da coleção ativa, `QueryScannerCard` (cantoneiras ópticas + scanner a laser colorido animado durante a busca), seletor em 3 blocos (`Tradicional` | `DINOv2` | `Comparar`), slider `top-k` (1–20), botão de busca e `CollectionPanel`.
  - **Palco Principal à Direita** com hierarquia *Results-First*:
    1. Faixa de KPIs (abordagem, latência `ms`, dimensão do vetor, match `#1`);
    2. **Grid de Resultados Ordenados (`widgets/result_card.dart`)** visível acima da dobra, com hover elevado, troféu `#1`, barra de similaridade e modal `showResultDetailDialog` com metadados completos (`RF07`);
    3. **Linha Bento Analítica 50/50:**
       - `SegmentationInspector` (`widgets/segmentation_inspector.dart`): abas `Split | Contorno | Máscara`, cortina interativa arrastável dentro da área quadrada da imagem e barra proporcional dos **34 descritores** (`Fronteira/Região`, `Assinatura`, `Hu`, `Text. Estatística`, `Coocorrência (GLCM)`);
       - `SimilarityChartCard` (`widgets/similarity_chart_card.dart`): barras animadas por rank (eixo Y arredondado em múltiplos de 10%) ou curvas duplas no modo **Comparar**;
       - No modo `DINOv2`, exibe um card de resumo do pipeline profundo (`_DeepModelSummaryCard`) ao lado do gráfico.
- **Modo Comparar (`_searchMode == 'compare'`):** dispara `Future.wait` chamando `/api/v1/search` em paralelo para `traditional` e `deep`, exibindo os dois rankings lado a lado + curvas sobrepostas + inspetor de segmentação.
- **Gerenciamento da Coleção (`widgets/collection_panel.dart`):** envio em lote com rótulo opcional, botão **Carregar Mini-Base (20)**, botão **Reindexar FAISS**, chips de contagem por classe e carrossel horizontal de miniaturas.

### Mapa de Arquivos do Front-end
| Arquivo | Responsabilidade |
| :--- | :--- |
| `frontend/lib/main.dart` | `CbirApp` gerenciando `ThemeMode` (Dark/Light) |
| `frontend/lib/theme/app_theme.dart` | `StudioPalette` (`ThemeExtension`) e tipografia `GoogleFonts` |
| `frontend/lib/models/cbir_models.dart` | Modelos imutáveis (`HealthStatus`, `SearchResponse`, `SearchResultItem`, etc.) |
| `frontend/lib/services/cbir_api_client.dart` | Cliente HTTP REST com resolução automática de `baseUrl` (`localhost:8000`) |
| `frontend/lib/screens/home_screen.dart` | Orquestração do Workbench Split-Pane, estados vazio/loading/erro e comparação |
| `frontend/lib/widgets/studio_background.dart` | Grade óptica milimetrada e brilhos radiais (`CustomPainter`) |
| `frontend/lib/widgets/query_scanner_card.dart` | Visor óptico com mira e feixe laser animado durante a consulta |
| `frontend/lib/widgets/segmentation_inspector.dart` | Split slider arrastável Contorno × Máscara + barra dos 34 descritores |
| `frontend/lib/widgets/similarity_chart_card.dart` | Gráficos de barras e linhas comparativas com `fl_chart` |
| `frontend/lib/widgets/result_card.dart` | Card interativo com hover + `ResultDetailDialog` |
| `frontend/lib/widgets/collection_panel.dart` | Painel de upload, seed da mini-base, reindexação e galeria |

---

## 4. Back-end & Arquitetura da API (`FastAPI` + Python 3.12)

### Diagrama da Arquitetura Interna da API

```mermaid
flowchart LR
    C["Cliente HTTP (Flutter Web / macOS / curl / Experimentos)"] -->|"HTTP/1.1"| CORS["CORSMiddleware (FastAPI)"]
    CORS -->|"GET / (se build/web existir)"| STATIC["StaticFiles (frontend/build/web/index.html)"]
    CORS -->|"/api/v1/*"| ROUTER["APIRouter (backend/app/api/routes.py)"]

    subgraph Validation["Contratos e Validacao"]
        ROUTER <-->|"Request / Response Models"| SCHEMAS["Pydantic v2 (schemas.py): top_k 1..50, approach literal"]
    end

    ROUTER -->|"Depends(get_cbir_service)"| SVC["CbirService (app.state.cbir_service)"]

    subgraph Core["Camada de Dominio e Infraestrutura"]
        SVC -->|"load_image_rgb + extract"| PDI_MOD["app/pdi/: TraditionalExtractor & DinoV2Extractor"]
        SVC -->|"add_vector / search / rebuild"| RET_MOD["app/retrieval/faiss_store.py (FaissIndexStore)"]
        SVC -->|"insert / query / update"| DB_MOD["app/db/database.py (SQLite Database)"]
        SVC -->|"read_bytes / write_bytes"| DISK["data/storage/collections/"]
    end

    SVC -->|"200 JSON / Base64 PNG ou FileResponse"| ROUTER
    SVC -.->|"ValueError -> 400 | KeyError/Missing -> 404"| ROUTER
```

### Fluxo de Sequência de uma Consulta (`POST /api/v1/search`)

```mermaid
sequenceDiagram
    actor User as Usuario
    participant UI as Flutter (OpticLab)
    participant API as FastAPI (/api/v1/search)
    participant Svc as CbirService
    participant Ext as FeatureExtractor (Tradicional ou DINOv2)
    participant Faiss as FaissIndexStore
    participant DB as SQLite Database

    User->>UI: Seleciona imagem externa, abordagem e top_k
    UI->>API: POST multipart (file, collection_id, approach, top_k)
    API->>Svc: search(collection_id, approach, raw_bytes, top_k)
    Svc->>Ext: load_image_rgb + extract(include_artifacts=true se tradicional)
    Ext-->>Svc: ExtractionResult(vector L2-norm, artifacts PNG Base64)
    Svc->>Faiss: search(collection_id, approach, vector, top_k)
    Faiss-->>Svc: [(faiss_id, score), ...] ordenado
    Svc->>DB: get_images_by_faiss_ids(collection_id, approach, faiss_ids)
    DB-->>Svc: Mapa {faiss_id: ImageRecord}
    Svc-->>API: SearchResponse (ranking, latency_ms, mask/overlay_b64)
    API-->>UI: HTTP 200 JSON
    UI->>API: GET /api/v1/images/{image_id}/file (miniaturas)
    API-->>UI: FileResponse (PNG/JPEG)
```

### Tabela Completa de Endpoints (`backend/app/api/routes.py`)

| Método e Rota | Parâmetros de Entrada | Resposta (`200 OK`) | Erros Tratados |
| :--- | :--- | :--- | :--- |
| `GET /api/v1/health` | — | Status (`ok`), `dinov2_model`, `traditional_dim` (`34`), `deep_dim` (`384`) e resumo das coleções/índices | — |
| `GET /api/v1/collections` | — | Lista de coleções com `image_count`, `traditional_indexed` e `deep_indexed` | — |
| `GET /api/v1/collections/{cid}/images` | `cid` (path) | Lista de `ImageItemResponse` (`id`, `filename`, `label`, `width`, `height`, IDs FAISS, `image_url`) | — |
| `POST /api/v1/collections/{cid}/images` | `files[]` (multipart), `label` ou `labels[]` | Salva imagens, extrai **34d + 384d**, indexa nos 2 FAISS e grava no SQLite | `400` se vazio ou imagem inválida |
| `POST /api/v1/collections/{cid}/seed-smoke` | `reset` (`true`/`false`) | Carrega as 20 imagens de `data/sample_smoke/` usando o nome da pasta como `label` | `404` se pasta não existir |
| `POST /api/v1/collections/{cid}/reindex` | `cid` (path) | Re-extrai vetores das imagens no disco, reconstrói os 2 índices FAISS e atualiza IDs | `404` se coleção não existir |
| `POST /api/v1/search` | `file` (multipart), `collection_id`, `approach`, `top_k` (`1..50`) | Ranking ordenado com `score`, `distance`, `latency_ms` e artefatos de segmentação (se tradicional) | `400` imagem corrompida; `422` parâmetros inválidos |
| `GET /api/v1/images/{image_id}/file` | `image_id` (path) | Binário original da imagem via `FileResponse` | `404` se ausente no DB ou disco |

### Notas Técnicas do Ambiente Back-end
- **Python 3.12 gerenciado por `uv` (`backend/pyproject.toml`):** evita incompatibilidades com o Python 3.9 do macOS e trava versões de `fastapi`, `opencv-python-headless`, `scikit-image`, `torch`, `transformers`, `faiss-cpu`, `numpy`, `scipy` e `pillow`.
- **Estabilidade `torch` + `faiss-cpu` no macOS `arm64`:** ambos empacotam cópias próprias de `libomp.dylib`. Por isso, `backend/app/__init__.py` define `KMP_DUPLICATE_LIB_OK=TRUE` no Darwin antes do carregamento dos módulos e `faiss_store.py` fixa `faiss.omp_set_num_threads(1)` para execução segura nas worker threads do FastAPI.

---

## 5. Pipeline de PDI Tradicional (`backend/app/pdi/`)

```mermaid
flowchart LR
    IN["Imagem RGB (EXIF corrigido)"] --> RES["Redimensionamento proporcional (max_dim = 512)"]
    RES --> LAB["Conversao CIE Lab + Distancia Delta-E a borda (4%) + GaussianBlur 5x5"]
    LAB --> OTSU["Limiarizacao Otsu + Morfologia (Close 7x7, Open 5x5)"]
    OTSU --> CC["Maior Componente Conectado (preserva furos) ou Fallback ROI 80%"]
    CC --> REP["Representacao: Mascara {0,255} + Contorno CHAIN_APPROX_NONE + BBox + ROI"]
    REP -->|"Mascara + Overlay PNG"| UI["Visualizacao Base64 no Cliente"]
    REP --> DESC["Descricao Numerica Exclusiva sobre a Regiao Segmentada (5 Blocos dos Slides)"]
    DESC --> VEC["Vetor Final 34d float32 L2-normalizado"]
```

### Detalhamento das 3 Etapas Obrigatórias
1. **Segmentação (`segmentation.py` — `RN03`):**
   - Converte a imagem redimensionada (`max_dim=512`) para o espaço perceptualmente uniforme **CIE Lab**.
   - Amostra uma borda de **4%** (mínimo 4 px) nos 4 lados para estimar a cor mediana de fundo e calcula a distância euclidiana $\Delta E$ de cada pixel ao fundo.
   - Suaviza com filtro Gaussiano `5×5`, normaliza `[0, 255]` e aplica **limiarização automática de Otsu**.
   - Refina com **morfologia matemática** (kernel elíptico: fechamento `7×7` para tapar pequenas falhas, seguido de abertura `5×5` para remover ruídos isolados).
   - Seleciona o maior componente conectado (`cv2.connectedComponentsWithStats`), preservando furos internos reais (ex.: o furo central da engrenagem). Se a área segmentada ficar degenerada (`< 1%` ou `> 98%` da imagem), ativa `fallback_center_roi` (80%×80% central).
2. **Representação (`segmentation.py` — `RN04`):**
   - Extrai a máscara binária `{0, 255}`, todos os pontos da fronteira externa principal (`cv2.findContours(..., cv2.CHAIN_APPROX_NONE)` — conforme os slides do professor para assinatura e perímetro), a *bounding box* (`cv2.boundingRect`) e recorta `roi_rgb` / `roi_mask`.
   - Renderiza dois PNGs para auditoria na UI: máscara binária e overlay (fundo escurecido em 35%, contorno verde e bounding box).
3. **Descrição Numérica Alinhada aos Slides de Aula (`traditional.py` — `RF09`, `RN04`):**  
   Todos os 5 blocos são calculados usando **diretamente as técnicas vistas nas aulas do Prof. Antonino Feitosa** (*Descrição de Fronteiras* e *Descritores de Região, Textura e Momentos Invariantes*), **estritamente sobre a fronteira/máscara/ROI segmentada**, normalizados individualmente em L2, ponderados e concatenados em **34 dimensões** (`float32` com normalização L2 final):

| Bloco Descritor | Dimensões | Peso | Técnicas dos Slides & Como é Calculado |
| :--- | :---: | :---: | :--- |
| **Fronteira & Região Simples** (`boundary_region`) | 4 | `0.22` | **Compacticidade** ($P^2 / 4\pi A$, escalada), **Circularidade** ($4\pi A / P^2$), **Excentricidade elíptica** ($\sqrt{1 - (b/a)^2}$ via `cv2.fitEllipse` sobre o contorno) e **razão dos eixos do Retângulo Básico** (`cv2.minAreaRect`). |
| **Assinatura Radial + Momentos** (`signature_moments`) | 4 | `0.18` | Centroide $(c_x, c_y)$ via `cv2.moments(cnt)`, distância Euclidiana de cada ponto da fronteira (`CHAIN_APPROX_NONE`) ao centroide normalizada por $\max(f)$ (invariante a translação, rotação e escala) e seus **4 momentos estatísticos**: média, desvio padrão, assimetria (`skew`) e curtose (`kurtosis`). |
| **Momentos Invariantes de Hu** (`hu_moments`) | 7 | `0.25` | `cv2.HuMoments(cv2.moments(seg.mask, binaryImage=True))` com ajuste logarítmico (`-sign(hu) * log10(|hu|)` para valores acima de `1e-10`), invariante a translação, escala, rotação e espelhamento. |
| **Textura Estatística** (`texture_statistical`) | 7 | `0.18` | Baseada na **Tabela 11.2 dos slides** sobre os pixels em tons de cinza dentro de `seg.mask > 0`: média, desvio padrão, **suavidade relativa** $R(z) = 1 - 1/(1 + \sigma^2_{\text{norm}})$, assimetria, curtose, **uniformidade** $U(z) = \sum p(z_i)^2$ e **entropia média** $-\sum p(z_i)\log_2 p(z_i)$. |
| **Matriz de Coocorrência — GLCM** (`texture_cooccurrence`) | 12 | `0.17` | Baseada na **Tabela 11.4 dos slides** ($K=32$ níveis, matriz simétrica e normalizada $p_{ij} = g_{ij}/n$ apenas entre pares de pixels dentro de `roi_mask > 0`, em distâncias `1` e `2` com média nos 4 ângulos): **Probabilidade Máxima**, **Correlação**, **Contraste**, **Uniformidade (Energia)**, **Homogeneidade** e **Entropia** ($2 \times 6 = 12$). |
| **Total** | **34** | **1.00** | Concatenação ponderada + normalização L2 final (`float32`). |

---

## 6. Pipeline Profundo — DINOv2 (`backend/app/pdi/dinov2.py` — `RN05`)

- **Modelo utilizado:** `facebook/dinov2-small` (arquitetura Vision Transformer ViT-S/14 pré-treinada via aprendizado auto-supervisionado, sem necessidade de treinamento ou *fine-tuning*).
- **Carregamento sob demanda (*lazy*):** `AutoImageProcessor.from_pretrained` e `AutoModel.from_pretrained` são carregados apenas na primeira chamada (ou no warmup), em modo `eval()` e sob `torch.inference_mode()`.
- **Aceleração e Fallback:** `resolve_device("auto")` escolhe `mps` no Apple Silicon (ou `cuda` se disponível, senão `cpu`), com fallback automático para `cpu` caso algum operador falhe no backend MPS.
- **Extração:** extrai o token global `[CLS]` da última camada oculta (`outputs.last_hidden_state[:, 0, :]`), retornando um vetor `float32` de **384 dimensões** L2-normalizado.

---

## 7. Persistência SQLite & Indexação Vetorial FAISS

### Modelo Relacional & Mapeamento de Índices

```mermaid
erDiagram
    COLLECTIONS ||--o{ IMAGES : contains
    COLLECTIONS {
        TEXT id PK
        TEXT name
        TEXT created_at
    }
    IMAGES {
        TEXT id PK
        TEXT collection_id FK
        TEXT filename
        TEXT label
        TEXT file_path
        INTEGER width
        INTEGER height
        INTEGER trad_faiss_id
        INTEGER deep_faiss_id
        TEXT created_at
    }
```

- **Banco Relacional (`backend/app/db/database.py`):** `cbir.sqlite3` com integridade referencial (`PRAGMA foreign_keys = ON`), conexão aberta por operação (thread-safe) e índices nas colunas `(collection_id, trad_faiss_id)` e `(collection_id, deep_faiss_id)` para resolver o ranking do FAISS de volta aos metadados em milissegundos.
- **Índices FAISS (`backend/app/retrieval/faiss_store.py`):**
  - Dois arquivos por coleção em `data/storage/indexes/<cid>/`: `traditional.faiss` (`IndexFlatIP(34)`) e `deep.faiss` (`IndexFlatIP(384)`).
  - **Por que `IndexFlatIP`?** Como todo vetor é normalizado para norma unitária ($\|u\|_2 = \|v\|_2 = 1$), o produto interno $\langle u, v \rangle$ é matematicamente idêntico à **similaridade de cosseno** ($\cos\theta \in [-1, 1]$), e exibimos também a distância cosseno $d = \max(0, 1 - \text{score})$.
  - Operações protegidas por `threading.Lock()` e persistidas em disco via `faiss.write_index`.

---

## 8. Mini-Base de Fumaça, Testes e Higiene do Pacote SIGAA (≤ 15 MB)

- **Mini-base determinística (`backend/scripts/generate_smoke_dataset.py`, `seed=42`):**
  - **`data/sample_smoke/` (20 imagens, `256×256` PNG):** 4 classes distintas com variações de rotação, escala, translação e iluminação — `leaf_green` (folha com nervuras), `citrus_orange` (fruta com poros texturizados), `gear_blue` (engrenagem dentada com furo central para testar preservação de buracos) e `brick_red` (tijolo alongado listrado para testar excentricidade e textura estatística/coocorrência).
  - **`data/sample_smoke_queries/` (4 imagens externas, `RF08`):** uma consulta inédita por classe com rotação/escala/deslocamento diferentes.
- **Suíte de Testes Verificada:**
  - **Back-end (`cd backend && uv run pytest -v`):** **6 testes passando** (`test_pdi_extractors.py` + `test_smoke_api.py`), validando decodificação EXIF/erros, segmentação nas 20 imagens, determinismo (`RN07`), separação intra vs. inter-classe, acerto `4/4` top-1 nas consultas externas nas duas abordagens, fluxo HTTP completo, reindexação e códigos `400`/`404`/`422`.
  - **Front-end (`cd frontend && flutter analyze && flutter test`):** **0 problemas** no analyzer e **2 testes de widget passando** (`OpticLab CBIR` + modos + tema e `SegmentationInspector` com blocos de 34d).
- **Controle do `.zip` de 15 MB (SIGAA):**
  - O código-fonte + mini-base de fumaça (`backend/app`, `backend/scripts`, `backend/tests`, `frontend/lib`, `data/sample_smoke`, `data/sample_smoke_queries`, `README.md`, `bmad_mds`) soma aproximadamente **2,7 MB** (muito abaixo dos 15 MB).
  - Permanecem fora do `.zip` (ignorados em [.gitignore](file:///Users/handersonlima/Desktop/pdi-unidade3/.gitignore)): `.venv/`, `data/storage/`, cache de pesos do `facebook/dinov2-small` (~88 MB baixados automaticamente na 1ª execução) e `frontend/build/` (o `build/web` descompactado pesa ~41 MB por causa do runtime CanvasKit/WASM).

---

## 9. Guia de Arguição Oral — Perguntas Prováveis do Professor

1. **"Por que o sistema tem uma arquitetura cliente-servidor de verdade e não tudo num script só?"**  
   Porque o cliente Flutter (`OpticLab CBIR`) roda separado do servidor Python (FastAPI), comunicando-se exclusivamente via HTTP REST + JSON/`multipart`. Além de atender `RN01`, isso garante `RN07`: toda a extração acontece no servidor por uma única interface `FeatureExtractor`, sem duplicar código no cliente.
2. **"Como vocês garantiram que a abordagem tradicional realmente usa o objeto segmentado (`RN04`, `RF09`)?"**  
   O `TraditionalExtractor` recebe a imagem, executa `segment_object()` primeiro e **todos** os 5 blocos de descritores leem `SegmentationOutput`: os descritores de fronteira e a assinatura radial usam o contorno `seg.contour` extraído com `CHAIN_APPROX_NONE`; os momentos de Hu usam a máscara binária `seg.mask`; a textura estatística usa `mask=seg.mask` e os pixels de `seg.mask > 0`; e a matriz de coocorrência conta apenas pares onde ambos os pixels pertencem a `roi_mask > 0` (ignorando o fundo). Na interface, o **Inspetor de Segmentação** prova isso ao vivo exibindo o contorno e a máscara binária.
3. **"Por que escolheram segmentar no espaço CIE Lab usando a borda da imagem?"**  
   O CIE Lab separa luminância (`L`) de crominância (`a`, `b`) de forma mais próxima à percepção humana que o RGB. Calcular a distância $\Delta E$ em relação à cor mediana da borda torna a segmentação adaptativa mesmo quando o objeto é claro ou escuro sobre o fundo, preparando um mapa de saliência limpo para o limiar automático de Otsu e morfologia.
4. **"Por que vocês combinaram descritores de fronteira, assinatura, Hu e duas famílias de textura?"**  
   Seguindo diretamente a progressão vista nas aulas: descritores simples de fronteira/região (compacticidade, circularidade, excentricidade, retângulo básico), assinatura radial normalizada e Momentos de Hu capturam geometria e furos com invariância a translação, escala e rotação; porém objetos de forma parecida precisam de textura para se separar — por isso unimos a **abordagem estatística** (Tabela 11.2: média, desvio, $R$, assimetria, curtose, uniformidade e entropia) à **abordagem estrutural/coocorrência** (Tabela 11.4: probabilidade máxima, correlação, contraste, uniformidade, homogeneidade e entropia), que captura a relação espacial entre pares de intensidades.
5. **"Vocês treinaram ou ajustaram o DINOv2?"**  
   Não (`RN05`). Usamos o modelo pré-treinado `facebook/dinov2-small` congelado em `eval()` e `torch.inference_mode()`, extraindo o embedding `[CLS]` de 384 dimensões L2-normalizado.
6. **"Por que usaram `IndexFlatIP` no FAISS se o objetivo é medir similaridade?"**  
   Porque todos os vetores (34d e 384d) passam por `l2_normalize()`. Para vetores unitários, o produto interno (*Inner Product*) do `IndexFlatIP` é matematicamente igual à **similaridade de cosseno**, com busca exata (*flat*) servindo de referência precisa antes de comparar índices aproximados nos experimentos de RI.
7. **"Onde o DINOv2 tende a ganhar do tradicional e onde o tradicional ainda brilha?"**  
   O DINOv2 captura semântica e contexto mesmo quando a segmentação falha (fundos complexos, oclusão parcial ou forte variação de iluminação). Já o pipeline tradicional tem vetor muito mais compacto (34d vs. 384d), é totalmente interpretável em termos geométricos e estatísticos clássicos e depende diretamente da qualidade da segmentação do objeto.
8. **"Como o sistema lida com imagens externas à coleção (`RF08`)?"**  
   O endpoint `POST /api/v1/search` lê os bytes enviados no upload, normaliza EXIF, extrai o vetor em tempo de consulta pelo mesmo pipeline da indexação e consulta o FAISS **sem inserir** a imagem de consulta no banco ou no índice da coleção.

---

## 10. Roteiro Rápido de Demonstração ao Vivo (5 Passos)

1. **Subir o servidor:** em `backend/`, rodar `uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload`. Mostrar brevemente o Swagger em `http://127.0.0.1:8000/docs` para comprovar o contrato REST.
2. **Abrir o OpticLab CBIR:** acessar `http://127.0.0.1:8000/` (ou rodar `flutter run -d macos`), alternar o botão Claro/Escuro se estiver em projetor e clicar em **Carregar Mini-Base Demo (20)** para indexar as 4 classes nos dois índices FAISS.
3. **Demonstrar a Abordagem Tradicional (`RF09`, `RN04`):** selecionar uma imagem externa de `data/sample_smoke_queries/` (ex.: `query_gear_blue.png`), buscar no modo **Tradicional** e arrastar o **Split Interativo** entre **Contorno** e **Máscara**, mostrando a preservação do furo central e a composição dos 34 descritores vistos em aula.
4. **Demonstrar o Modo Comparar (Tradicional × DINOv2):** trocar para **Comparar** mantendo a mesma imagem externa, clicar em **Comparar Abordagens** e mostrar os dois rankings lado a lado, a diferença de latência/dimensão (`34d` vs `384d`) e as duas curvas sobrepostas no gráfico.
5. **Inspecionar Metadados (`RF07`):** clicar em qualquer card de resultado para abrir o modal detalhado com ID, classe, dimensões da imagem, score e distância cosseno.
