# Quickstart & Decisão Tecnológica — Projeto Unidade III (TAD0018 / PDI)

**Disciplina:** TAD0018 — Processamento Digital de Imagens (Turma 01) — EAJ/UFRN  
**Tema:** Recuperação de Informação por Imagem (CBIR — *Content-Based Image Retrieval*)  
**Contexto do Ambiente Verificado:** macOS Apple Silicon (`arm64`), `uv 0.12.15`, `Flutter` já instalado localmente, `Node v26.8.2`, Python do sistema `3.9.6` (recomenda-se Python `3.11`/`3.12` gerenciado via `uv`) e sem `Docker` instalado.

---

## Resumo dos Requisitos & Restrições do Edital

- **Arquitetura obrigatória (`RN01`):** sistema **cliente-servidor** para recuperação de imagens por similaridade visual.
- **Duas abordagens de extração obrigatórias (`RF03`, `RF04`, `RF09`, `RN03–RN05`):**
  - **Abordagem Tradicional:** técnicas de PDI contendo obrigatoriamente **segmentação**, **representação** e **descrição** dos objetos de interesse, onde a saída da segmentação alimenta diretamente os algoritmos de representação/descrição.
  - **Abordagem Profunda:** modelo **DINOv2** pré-treinado (sem necessidade de treinamento ou *fine-tuning*).
- **Indexação e Recuperação (`RN02`, `RN06`, `RN07`):** utilização do **FAISS**, vetores compatíveis entre abordagens e garantia de que a extração na consulta seja exatamente consistente com a extração na indexação.
- **Requisitos Funcionais (`RF01–RF09`):** criação/armazenamento de coleção (`RF01`), consulta por imagem (`RF02`), seleção entre tradicional e profunda (`RF03`, `RF04`), ranking ordenado por similaridade visual (`RF05`), configuração de `top-k` (`RF06`), exibição de metadados identificadores (`RF07`), consulta com imagens externas à coleção (`RF08`) e geração de descritores numéricos a partir dos objetos segmentados (`RF09`).
- **Entrega, Avaliação e Prazos (`RN08` + Seções 4 e 5):**
  - **Acompanhamento intermediário:** até **01/12/2026** (arquitetura proposta + os 3 desenhos experimentais).
  - **Entrega final via SIGAA:** até **14/12/2026 às 12h**, em um único arquivo `.zip` com limite de **15 MB** (única exceção: link externo na documentação caso a base de imagens ultrapasse 15 MB).
  - **Apresentação:** **15/12/2026** (15 min de apresentação + demo ao vivo + 10 min de arguição).
  - **3 Papéis e 3 Relatórios Individuais (ABNT NBR 10719, com UML e gráficos):**
    1. **Arquiteto de Software:** cliente-servidor, UI, fluxo de dados e experimento de desempenho/escalabilidade por volume de imagens.
    2. **Engenheiro de PDI:** segmentação, representação/descrição tradicional e DINOv2, qualidade da segmentação e experimentos de robustez a transformações geométricas (escala, translação, rotação, espelhamento, cisalhamento) e alterações de brilho, contraste e textura (identificando os limites de operação).
    3. **Engenheiro de Recuperação de Informação:** indexação FAISS, métricas de similaridade, critérios de relevância, qualidade e velocidade das consultas e análise de casos de falha.

---

## 1. Mesa-Redonda (BMad Party Mode) — Debate de Tecnologias

> **Participantes:** 📊 **Mary** (Business Analyst), 🏗️ **Winston** (System Architect), 💻 **Amelia** (Builder), 📋 **John** (Product Manager), 🎨 **Sally** (UX Designer).

**📋 John:** Vamos direto ao ponto que trava o pontapé inicial: o usuário quer usar **Flutter** no front-end, mas o núcleo de PDI, DINOv2 e FAISS exige **Python**. Temos entrega intermediária até 01/12/2026 e entrega final em 14/12/2026 num `.zip` de no máximo 15 MB. A pergunta não é "qual tecnologia é mais bonita", e sim: *o que coloca um sistema cliente-servidor sólido no ar rápido sem sabotar os três experimentos que valem a nota?*

**💻 Amelia:** Então eu já começo sendo a chata da sala: Flutter no front-end resolve um problema real ou só dobra o número de *toolchains* que podem quebrar na máquina dos outros dois colegas e na hora da apresentação? O edital exige **cliente-servidor (`RN01`)**, não exige aplicativo multiplataforma em Dart. Se metade do grupo nunca compilou um projeto Flutter, vocês vão gastar dias brigando com versão de SDK e CORS quando a banca quer ver segmentação, descritor, DINOv2 e FAISS funcionando com experimento reproduzível.

**🎨 Sally:** Calma, Amelia. Não é só estética — tem uma apresentação de **15 minutos com demonstração ao vivo** seguida de **10 minutos de arguição**. O usuário já tem o Flutter instalado e sabe usar. Se o front-end for uma interface feia improvisada só porque "é mais rápido", na hora de explicar **RF07** e provar que a segmentação alimentou os descritores (**RN04**), o grupo fica mostrando `print` de terminal. Com Flutter bem enxuto, você entrega uma tela limpa com *drag-and-drop* da imagem externa (**RF08**), chave **Tradicional vs. DINOv2** (**RF03**), controle de `top-k` (**RF06**), cards ordenados com score e — o ouro da demo — **visualização da máscara de segmentação** ao lado da consulta!

**📊 Mary:** Espera aí: vocês estão discutindo a vitrine antes de olhar o que realmente decide a aprovação. Olhem o edital: *"O foco da avaliação será a aplicação dos conhecimentos de PDI, a fundamentação das decisões técnicas e a capacidade de elaborar e executar experimentos válidos."* O front-end não executa as centenas de variações de escala, rotação, cisalhamento, brilho, contraste e textura! E tem um ponto que ninguém falou ainda: **qual é a base de imagens?** Se escolherem uma base errada — fundo poluído demais para segmentação clássica ou objetos sem contraste claro — nenhum front-end salva o relatório de PDI.

**🏗️ Winston:** A Mary acertou na ferida do domínio, e a Amelia acertou no risco operacional. Vamos colocar os dois na mesa do arquiteto. Primeiro: **Flutter + FastAPI** é uma arquitetura cliente-servidor exemplar para `RN01` — separação limpa de processo, protocolo HTTP/JSON + `multipart/form-data`, zero acoplamento de memória. Mas tem um custo concreto:
1. Duas stacks para instalar e documentar no **RN08** (o professor/avaliador vai querer rodar com poucos comandos).
2. Se vocês colocarem qualquer lógica de imagem no Dart, violam o **RN07** (a extração da consulta precisa ser idêntica à da indexação).
3. O `.zip` do SIGAA tem **limite de 15 MB**. Nem `node_modules`, nem `.venv`, nem `build/` de Flutter desktop, nem pesos do DINOv2 (~85 MB no `dinov2_vits14`) podem ir dentro do `.zip`.

**💻 Amelia:** Exato! E eu ainda adiciono um ponto de execução: como o professor vai testar o `.zip` se ele não tiver o SDK do Flutter instalado? Se o grupo entregar Flutter apenas como código-fonte mobile/desktop, o avaliador não roda o cliente sem instalar 2 GB de SDK!

**🏗️ Winston:** E é exatamente aí que está a saída elegante: **Flutter Web como *thin client*** durante o desenvolvimento (rodando via `flutter run -d chrome`) **com opção de exportar o `build/web` estático** (~2–4 MB compactado, sem fontes pesadas) para ser servido diretamente pelo próprio **FastAPI** (`StaticFiles`) na entrega, ou ainda gerar o app desktop macOS/Linux localmente para a demo. Assim:
- O usuário desenvolve no Flutter que já domina;
- Na apresentação, o cliente é nativo/web responsivo e impressiona;
- Na entrega do SIGAA (`RN08`), quem rodar apenas o back-end Python (`uv run uvicorn ...`) já abre a interface Flutter compilada em `http://localhost:8000` sem precisar instalar Flutter!

**🎨 Sally:** Isso resolve o atrito da Amelia sem me forçar a aceitar uma interface de notebook genérica. E se o Flutter ficar estritamente como *thin client* burrinho — só upload, parâmetros, exibição da máscara devolvida pelo servidor e grid ranqueado — o código Dart inteiro do Quickstart cabe em poucas telas e um único serviço HTTP.

**📋 John:** Vamos travar um freio de escopo aqui para ninguém prometer demais. Os 3 papéis têm perfis de uso diferentes:
- A **interface Flutter** serve para **demo, criação/consulta interativa de coleção e inspeção visual** (`RF01–RF08`, inspeção da máscara de segmentação).
- Os **experimentos dos 3 relatórios** (volume de imagens do Arquiteto; transformações geométricas/fotométricas do Eng. de PDI; precisão/recall/latência do Eng. de RI) **não devem depender de cliques na UI** — devem rodar via **scripts Python reprodutíveis** chamando os mesmos serviços de domínio ou os endpoints da API.

**💻 Amelia:** Fechado. Se o núcleo de PDI (`segmenter`, `traditional_extractor`, `dinov2_extractor`, `faiss_index`) ficar em um pacote Python puro e testável, tanto a API FastAPI quanto os scripts de experimento usam **exatamente o mesmo código** (**RN07** garantido por construção). E usando `uv` com Python `3.12` — porque o Python `3.9.6` do macOS é antigo para versões recentes de PyTorch/FAISS/FastAPI — a equipe sobe o servidor com um único comando (`uv sync` + `uv run`).

**📊 Mary:** Só não me vendam consenso fácil antes de registrar duas ressalvas obrigatórias:
1. **DINOv2 (`dinov2_vits14` / `facebook/dinov2-small`)** precisa ser validado logo no Quickstart no Apple Silicon (CPU/MPS) e sem dependências frágeis: o carregamento automático via `torch.hub` ou `transformers` exige internet na primeira execução para baixar o cache dos pesos (e documentação clara no `README.md` sobre esse download para não reprovar em `RN08`).
2. Se os outros dois integrantes do trio **não souberem Dart/Flutter**, o papel de UI fica concentrado em uma pessoa só, enquanto o edital exige na arguição que **todos os integrantes compreendam o trabalho em sua totalidade**. Então mantenham o front-end simples, bem documentado e fácil de explicar.

---

## 2. Parecer Técnico Consolidado

### Decisão Recomendada
Adotar uma arquitetura **Cliente-Servidor Desacoplada** com:
- **Cliente (Front-end):** **Flutter** (alvo principal **Flutter Web** no desenvolvimento e **build estático `build/web` servido pelo FastAPI** no pacote de entrega; compatível também com Desktop macOS/Windows/Linux para a apresentação ao vivo).
- **Servidor (Back-end & Motor PDI/RI):** **Python 3.11/3.12** gerenciado com **`uv`**, expondo API REST via **FastAPI + Uvicorn**, usando **OpenCV + scikit-image + NumPy** para a abordagem tradicional, **PyTorch + DINOv2 (`dinov2_vits14` / `facebook/dinov2-small`)** para a abordagem profunda, **FAISS (`faiss-cpu`)** para indexação vetorial e **SQLite + Sistema de Arquivos** para coleção e metadados.

### Por que essa decisão é a melhor para este projeto?
1. **Atende integralmente `RN01` sem gambiarra:** Flutter e FastAPI formam uma arquitetura cliente-servidor real, com contrato HTTP/JSON + `multipart/form-data` explícito, fácil de diagramar em UML e medir em experimentos de latência/escalabilidade para o relatório do **Arquiteto de Software**.
2. **Isolamento total de `RN07` (Consistência Indexação × Consulta):** toda extração de características (tradicional e DINOv2) mora exclusivamente no servidor Python. O cliente Flutter envia apenas bytes da imagem e parâmetros (`approach`, `top_k`), nunca calcula descritores em Dart.
3. **Respeita o limite de 15 MB do SIGAA e facilita a avaliação (`RN08`):**
   - Pesos do DINOv2 (~85 MB) **não** entram no `.zip` — são baixados automaticamente no cache local na primeira execução e documentados no `README.md`.
   - O `build/web` do Flutter (~2–4 MB) pode ser servido em `/` pelo próprio FastAPI, permitindo que qualquer avaliador teste o sistema inteiro apenas subindo o servidor Python, **sem precisar instalar o SDK do Flutter**.
4. **Experimentos 100% reprodutíveis:** os testes de volume, transformações geométricas/fotométricas e métricas de recuperação rodam em scripts Python dedicados (`experiments/`), gerando CSVs e gráficos para os 3 relatórios ABNT NBR 10719.

### Regras Inegociáveis de Arquitetura (Guardrails)
- **Regra 1 — Thin Client estrito:** Flutter nunca segmenta imagem, nunca normaliza vetor e nunca acessa SQLite/FAISS diretamente.
- **Regra 2 — Fonte única de extração:** o serviço de indexação (`RF01`) e o serviço de consulta (`RF02`/`RF08`) chamam exatamente as mesmas classes `TraditionalExtractor` e `DinoV2Extractor`.
- **Regra 3 — Índices FAISS separados e dimensões consistentes:** um índice FAISS exclusivo para vetores tradicionais (ex.: `traditional.faiss`, normalizados em L2) e outro exclusivo para vetores DINOv2 (`deep.faiss`, 384 dimensões para `dinov2_vits14`, normalizados em L2), permitindo comparar resultados com rigor (`RF03`, `RF04`, `RN06`).
- **Regra 4 — Higiene do `.zip` (≤ 15 MB):** nunca versionar ou compactar `.venv/`, caches de modelos, `frontend/build/` (exceto o artefato leve `web` se usado para distribuição) ou bases pesadas; se a base oficial ultrapassar 15 MB, hospedar em repositório externo e documentar o link + manter uma mini-base de fumaça (`< 3 MB`) no repositório.

### Plano B (Contingência de Prazo)
Como todo o motor de PDI/RI fica isolado atrás da API REST do FastAPI (`/api/v1/*`), caso surja qualquer bloqueio de tempo ou incompatibilidade com Flutter antes da entrega intermediária (`01/12/2026`), é possível acoplar uma interface web mínima (HTML/JS estático único ou Streamlit) consumindo exatamente os mesmos endpoints, sem perder uma linha do núcleo de PDI/FAISS.

---

## 3. Tabela de Tecnologias por Parte do Projeto

| Parte do Projeto | Tecnologia Escolhida | Papel no Sistema & Justificativa Técnica | Requisitos Atendidos | Papel Responsável (Edital) |
| :--- | :--- | :--- | :--- | :--- |
| **Front-end (Cliente)** | **Flutter** (Dart 3, Flutter Web / Desktop macOS, `http` ou `dio`, `file_picker`) | Interface cliente desacoplada: upload de imagem externa, seleção da abordagem, slider de `top-k`, exibição do ranking com scores/metadados e visualização da máscara de segmentação retornada pelo servidor. | `RF01–RF08`, `RN01` | Arquiteto de Software |
| **API & Contrato Cliente-Servidor** | **FastAPI + Pydantic v2 + Uvicorn** | Expõe endpoints REST + `multipart/form-data`, valida entradas/saídas, gera schema OpenAPI (`/docs`) automático e opcionalmente serve o `build/web` do Flutter para avaliação simplificada. | `RF01–RF08`, `RN01`, `RN08` | Arquiteto de Software |
| **Ambiente & Gerenciamento Python** | **Python 3.11/3.12 + `uv`** | Isola dependências científicas com `pyproject.toml` e `uv.lock`, evitando conflito com o Python `3.9.6` nativo do macOS e garantindo execução reprodutível em qualquer máquina. | `RN08` | Arquiteto de Software |
| **Armazenamento de Coleção & Metadados** | **Sistema de Arquivos + SQLite (`sqlite3` / SQLModel)** | Armazena imagens originais, máscaras de segmentação em cache e metadados (`id`, nome do arquivo, classe/rótulo, dimensões, timestamp, `faiss_id`) sem exigir servidor de banco externo. | `RF01`, `RF07` | Arquiteto de Software / Eng. de RI |
| **PDI Tradicional (Segmentação, Representação e Descrição)** | **OpenCV (`opencv-python-headless`), `scikit-image`, NumPy, SciPy** | Pipeline explícito em 3 etapas: (1) Segmentação do objeto (ex.: Otsu/adaptativo/GrabCut + morfologia); (2) Representação da região/contorno (máscara binária + contorno principal); (3) Descrição numérica concatenada e normalizada L2 (ex.: Momentos de Hu + descritores geométricos + textura GLCM/LBP + histograma de cor HSV dentro da máscara). | `RF09`, `RN03`, `RN04`, `RN06`, `RN07` | Engenheiro de PDI |
| **Extração Profunda (Deep Learning)** | **PyTorch (CPU/MPS) + DINOv2 pré-treinado (`facebook/dinov2-small` / `dinov2_vits14`, 384-d) + Pillow** | Extrai *embeddings* semânticos globais (token `[CLS]` com normalização L2) a partir de modelo pré-treinado, sem *fine-tuning*. O `small` (384-d) é leve, rápido em CPU/Apple Silicon e evita gargalos de memória. | `RF03`, `RF04`, `RN05`, `RN06`, `RN07` | Engenheiro de PDI |
| **Indexação & Recuperação Vetorial** | **FAISS (`faiss-cpu`)** | Indexação e busca por similaridade com `IndexFlatIP` sobre vetores L2-normalizados (= similaridade de cosseno exata) como baseline, permitindo comparar com `IndexFlatL2` e `IndexIVFFlat` nos experimentos de RI. | `RF05`, `RF06`, `RN02`, `RN06` | Engenheiro de RI |
| **Suíte de Experimentos & Gráficos** | **Scripts Python (`httpx`, `pandas`, `matplotlib`, `seaborn`)** | Executa de forma reprodutível os 3 desenhos experimentais: (1) latência/memória/escalabilidade por volume; (2) degradação por escala, translação, rotação, espelhamento, cisalhamento, brilho, contraste e textura; (3) Precision@K, Recall@K, mAP e tempo de consulta. | Seções 3.1, 3.2, 3.3 e 5 | Todos os 3 papéis |
| **Testes Automatizados** | **`pytest` + `FastAPI TestClient` + `flutter analyze`** | Verifica consistência de dimensões entre indexação e consulta (`RN07`), contrato dos endpoints, comportamento com imagem externa (`RF08`) e integridade estática do cliente. | `RN06`, `RN07` | Arquiteto / Builder |
| **Documentação & Relatórios** | **Markdown + Diagramas Mermaid/UML + LaTeX/Word (ABNT NBR 10719)** | Documentação mínima de instalação/uso (`RN08`), diagramas de componentes/sequência em UML e os 3 relatórios individuais conforme NBR 10719. | `RN08` + Seções 4 e 5 | Todos os 3 papéis |

---

## 4. Arquitetura de Alto Nível, Estrutura de Pastas e Contrato da API

### Fluxo Cliente-Servidor

```mermaid
flowchart LR
    U["Usuario (Demo / Consulta)"] --> FL["Cliente Flutter (Thin Client)"]
    FL -->|"HTTP REST / multipart (imagem, approach, top_k)"| API["Servidor FastAPI (Python 3.12)"]

    subgraph Server["Back-end Python (Fonte Unica da Verdade)"]
        API -->|"Tradicional"| PDI["TraditionalExtractor: Segmentacao -> Representacao -> Descricao"]
        API -->|"Profunda"| DINO["DinoV2Extractor: dinov2-small (384-d)"]
        PDI -->|"Vetor L2-norm + Mascara PNG"| FAISS["FAISS IndexStore (traditional.faiss / deep.faiss)"]
        DINO -->|"Vetor L2-norm"| FAISS
        API <-->|"Metadados e caminhos"| DB[("SQLite + Storage Local")]
    end

    EXP["Scripts de Experimentos (3 Papeis)"] -->|"Chamam os mesmos servicos / API"| Server
```

### Estrutura de Pastas Sugerida

```text
pdi-unidade3/
├── bmad_mds/
│   └── quickstart.md              # Este documento de decisão e plano
├── backend/
│   ├── pyproject.toml             # Dependências gerenciadas com uv (Python >=3.11,<3.13)
│   ├── app/
│   │   ├── main.py                # Instância FastAPI, CORS, rotas e static opcional
│   │   ├── config.py              # Caminhos, parâmetros padrão, nome do modelo DINOv2
│   │   ├── api/routes.py          # Endpoints v1 (/health, /collections, /search, /images)
│   │   ├── db/database.py         # Schema SQLite e repositório de imagens/coleções
│   │   ├── pdi/
│   │   │   ├── base.py            # Interface comum FeatureExtractor (garante RN07)
│   │   │   ├── segmentation.py    # Segmentação clássica + geração de máscara visual
│   │   │   ├── traditional.py     # Representação + descrição numérica sobre a máscara
│   │   │   └── dinov2.py          # Wrapper DINOv2 pré-treinado + normalização L2
│   │   └── retrieval/
│   │       └── faiss_store.py     # Gerenciamento de índices FAISS (tradicional e deep)
│   └── tests/
│       └── test_smoke_api.py      # Testes de consistência e fluxo E2E
├── frontend/                      # Projeto Flutter (thin client)
│   ├── pubspec.yaml
│   └── lib/
│       ├── main.dart
│       ├── models/search_result.dart
│       ├── services/cbir_api_client.dart
│       └── screens/home_screen.dart
├── experiments/                   # Scripts reprodutíveis para os 3 relatórios
│   ├── arch_scalability.py        # Arquiteto: latência, throughput e memória vs. volume
│   ├── pdi_robustness.py          # PDI: escala, translação, rotação, espelho, cisalhamento, brilho/contraste/textura
│   └── ir_evaluation.py           # RI: Precision@K, Recall@K, mAP, falhas e parâmetros FAISS
├── data/
│   ├── sample_smoke/              # Mini-base (< 3 MB) para testes rápidos e entrega no SIGAA
│   └── storage/                   # Coleções, máscaras e índices FAISS gerados (gitignored)
└── docs/
    ├── architecture.md            # Diagramas UML e decisões para o relatório
    └── reports/                   # Relatórios individuais (ABNT NBR 10719) e slides
```

### Contrato Mínimo de API (v1 — Quickstart)

| Método & Rota | Entrada | Saída Esperada | Requisito |
| :--- | :--- | :--- | :--- |
| `GET /api/v1/health` | — | Status do servidor, versão do modelo DINOv2 e quantidade de itens nos 2 índices FAISS | `RN01`, `RN08` |
| `GET /api/v1/collections/{cid}/images` | — | Lista de imagens indexadas com `id`, `filename`, `label`, `width`, `height`, `created_at` | `RF01`, `RF07` |
| `POST /api/v1/collections/{cid}/images` | `multipart/form-data` (`files[]`, `labels[]` opcional) | Salva arquivos, registra no SQLite e indexa nos dois índices FAISS | `RF01`, `RN07` |
| `POST /api/v1/collections/{cid}/reindex` | Query/Body opcional | Reconstrói índices `traditional.faiss` e `deep.faiss` a partir da coleção armazenada | `RF01`, `RN02` |
| `POST /api/v1/search` | `multipart/form-data`: `file`, `collection_id`, `approach` (`traditional` \| `deep`), `top_k` (`1..50`) | `{ query_meta, approach, latency_ms, segmentation_mask_b64? (se tradicional), results: [{ rank, image_id, filename, label, score, image_url }] }` | `RF02–RF08`, `RN04` |
| `GET /api/v1/images/{image_id}/file` | — | Arquivo binário da imagem para renderização direta no Flutter | `RF05`, `RF07` |

---

## 5. Plano de Implementação do Quickstart (Vertical Slice Ponta a Ponta)

O objetivo deste Quickstart **não** é otimizar os algoritmos finais de pesquisa, e sim colocar **todo o fluxo cliente-servidor funcionando de ponta a ponta** no menor tempo possível para destravar tanto o acompanhamento intermediário (`01/12/2026`) quanto os experimentos dos 3 papéis.

### Fase 0 — Bootstrap do Repositório e Ambiente (Dia 1)
1. Criar a estrutura de diretórios (`backend/`, `frontend/`, `experiments/`, `data/sample_smoke/`, `docs/`).
2. Criar `.gitignore` raiz ignorando `.venv/`, `__pycache__/`, `data/storage/`, caches do PyTorch/HuggingFace e artefatos pesados de build Flutter (`frontend/build/` e `.dart_tool/`) para proteger o limite de **15 MB** do SIGAA.
3. Inicializar o projeto Python em `backend/` com `uv init --python 3.12` e adicionar as dependências iniciais:
   - `fastapi`, `uvicorn[standard]`, `python-multipart`, `pydantic-settings`
   - `numpy`, `opencv-python-headless`, `scikit-image`, `pillow`
   - `torch`, `torchvision`, `transformers` (ou carregamento fixado de `dinov2_vits14`), `faiss-cpu`
   - `pytest`, `httpx` (em dev)
4. Criar o projeto Flutter em `frontend/` (`flutter create --platforms=web,macos .`) e adicionar `http` + `file_picker`.
5. Separar uma **mini-base de fumaça** em `data/sample_smoke/` (ex.: 15 a 20 imagens de 3–4 categorias bem distintas) para testar o pipeline sem depender ainda do dataset completo.

### Fase 1 — Motor de Extração Compartilhado (`backend/app/pdi/`)
1. Definir o contrato `FeatureExtractor` (`extract(image_rgb) -> ExtractionResult(vector, debug_artifacts)`), garantindo **RN07** (mesmo pré-processamento e mesma função na indexação e na consulta).
2. **Implementar `TraditionalExtractor` (v1 funcional):**
   - **Segmentação (`RN03`):** conversão para escala de cinza/HSV + suavização Gaussiana + limiarização automática (Otsu) + operações morfológicas (abertura/fechamento) para isolar o maior componente conectado / objeto de interesse.
   - **Representação (`RN04`):** extração da máscara binária final e contorno principal (`cv2.findContours`), além da geração de uma prévia PNG (máscara ou overlay do contorno) para exibição na UI.
   - **Descrição (`RF09`, `RN04`):** calcular descritores numéricos exclusivamente sobre a região segmentada (ex.: 7 Momentos de Hu com transformação logarítmica, propriedades geométricas de forma como circularidade/excentricidade/solidez, histograma de cor HSV mascarado e estatísticas de textura GLCM/LBP), concatenar em um vetor de dimensão fixa e aplicar **normalização L2**.
3. **Implementar `DinoV2Extractor` (v1 funcional):**
   - Carregar `facebook/dinov2-small` (384-d) ou `dinov2_vits14` pré-treinado em modo `eval()` com `torch.no_grad()`.
   - Aplicar o transform oficial (redimensionamento + *center crop* `224x224` + normalização ImageNet), extrair o embedding `[CLS]` e aplicar **normalização L2**.

### Fase 2 — Persistência SQLite + Índices FAISS (`backend/app/db/` e `retrieval/`)
1. Criar o schema SQLite com tabelas `collections` e `images` (`id`, `collection_id`, `filename`, `label`, `file_path`, `width`, `height`, `trad_faiss_id`, `deep_faiss_id`, `created_at`).
2. Implementar `FaissIndexStore`:
   - Manter dois índices em `faiss.IndexFlatIP(dim)` — um para `traditional` e outro para `deep` — persistidos em disco via `faiss.write_index` / `faiss.read_index`.
   - Validar que todo vetor inserido ou consultado tem tipo `float32`, shape `(1, dim)` e norma unitária (`RN06`).

### Fase 3 — API REST FastAPI (`backend/app/api/`)
1. Implementar os 6 endpoints da tabela da Seção 4 com tratamento claro de erros HTTP (`400` para imagem inválida/corrompida, `404` para coleção/imagem inexistente, `422` para parâmetros fora do intervalo).
2. Habilitar `CORSMiddleware` para aceitar o `flutter run -d chrome` durante o desenvolvimento local.
3. Escrever `backend/tests/test_smoke_api.py` usando `TestClient` para validar:
   - Upload de lote na coleção (`RF01`);
   - Busca com imagem externa (`RF08`) nas duas abordagens (`RF03`, `RF04`);
   - Ordem decrescente de similaridade (`RF05`) e respeito a `top_k` (`RF06`);
   - Presença da máscara de segmentação e dimensão válida na abordagem tradicional (`RF09`, `RN04`).
4. Conferir tudo no Swagger UI em `http://localhost:8000/docs`.

### Fase 4 — Cliente Flutter Thin-Client (`frontend/`)
1. Criar `CbirApiClient` consumindo `/api/v1/health`, `/collections/{cid}/images`, `/search` e exibindo imagens via `/images/{id}/file`.
2. Construir uma **tela principal dividida em duas áreas claras** (sem telas desnecessárias no Quickstart):
   - **Painel de Consulta & Controles:** upload/seleção de imagem externa (`file_picker`), preview da imagem de consulta, seletor segmentado **Tradicional vs. Profunda (DINOv2)**, controle deslizante de **`top_k`** (ex.: 1 a 20), botão de busca e painel expansível para **gerenciar/enviar imagens para a coleção**.
   - **Painel de Resultados & Evidência PDI:** card da **máscara de segmentação / contorno** retornado quando a abordagem for Tradicional (prova visual de `RN04`/`RF09`), tempo de resposta (`latency_ms`) e grid ordenado de resultados com `rank`, `score`, `filename` e `label` (`RF05`, `RF07`).
3. Tratar explicitamente os **4 estados de interface** desde o Quickstart: vazio (sem coleção ou sem consulta), carregando (indicador de progresso com bloqueio de duplo envio), erro de conexão/servidor (mensagem acionável) e sucesso.

### Fase 5 — Validação E2E do Quickstart & Ponte para os Experimentos
Checklist para declarar o Quickstart concluído:
- [ ] Servidor sobe com `uv run uvicorn app.main:app --reload` sem erros de import/versão.
- [ ] Upload das 15–20 imagens de `data/sample_smoke/` indexa nos dois índices FAISS sem erro.
- [ ] Consulta com imagem externa funciona tanto em `traditional` quanto em `deep` pelo cliente Flutter.
- [ ] Abordagem tradicional exibe a máscara segmentada e retorna resultados ordenados por score.
- [ ] `pytest` passa 100% e `flutter analyze` não aponta erros.
- [ ] Pacote de código-fonte (sem `.venv` e sem pesos baixados) permanece bem abaixo de 15 MB.

**Próximo passo imediato após o Quickstart:** congelar a base de imagens definitiva do grupo e implementar os scripts em `experiments/` (`arch_scalability.py`, `pdi_robustness.py`, `ir_evaluation.py`) antes do acompanhamento intermediário de **01/12/2026**.

---

## 6. Decisões em Aberto para o Grupo Confirmar Agora

1. **Qual será o domínio/base de imagens oficial do projeto?**
   - *Critério importante (`RN03`):* evite bases com fundo caótico se quiser avaliar segmentação tradicional de forma justa; prefira bases com objetos de interesse bem definidos e variações controladas de pose, iluminação e escala (ex.: folhas/doenças vegetais como *PlantVillage*, peças/ferramentas/objetos como *COIL-100* ou *ETH-80*, logotipos/símbolos ou moedas/produtos sobre superfície).
2. **Alvo principal do cliente Flutter na apresentação:** rodar como **Flutter Web (Chrome)**, **Flutter Desktop (macOS)**, ou **ambos** (com `build/web` embutido no FastAPI para a entrega no SIGAA)?
3. **Divisão dos 3 papéis no trio e nível de familiaridade:** quem assume *Arquiteto de Software*, *Engenheiro de PDI* e *Engenheiro de RI*, e os outros dois colegas têm familiaridade básica com Dart/Flutter para a arguição oral?
