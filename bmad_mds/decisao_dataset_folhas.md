# Decisão do Banco de Imagens Real (Folhas) & Plano de Implementação — Unidade III (TAD0018)

**Disciplina:** TAD0018 — Processamento Digital de Imagens (Turma 01) — EAJ/UFRN  
**Sistema:** **OpticLab CBIR** (FastAPI + PDI Tradicional 34d + DINOv2 384d + FAISS `IndexFlatIP` + Flutter)  
**Data da Análise:** 14/12/2026  
**Escopo:** Escolha da base real de folhas via link externo, debate técnico em *BMad Party Mode*, parecer consolidado e roteiro completo de implementação e experimentação.

---

## 1. Contexto do Edital & Diagnóstico das Bases Atuais

### O que o edital exige da base de imagens
1. **Representatividade e desafios reais (pág. 3):** a base deve apresentar condições visuais representativas do domínio escolhido, permitindo investigar desafios reais de **segmentação**, **representação** e **recuperação**.
2. **Suporte aos 3 papéis e desenhos experimentais (págs. 4–5):**
   - **Arquiteto de Software (3.1):** volume real crescente para medir desempenho e escalabilidade (ex.: 50 → 200 → 500 → 1.000 → 5.000 imagens).
   - **Engenheiro de PDI (3.2):** objetos onde a qualidade da segmentação possa ser inspecionada e medida (inclusive com máscaras *ground truth* para IoU/Dice) e testada sob 9 transformações (escala, translação, rotação, espelhamento, cisalhamento, brilho, contraste, ruído e desfoque).
   - **Engenheiro de Recuperação de Informação (3.3):** múltiplas classes bem definidas com critério objetivo de relevância (`Precision@K`, `Recall@K`, `mAP`), **imagens de consulta externas não indexadas (`RF08`)** e casos reais de falha/confusão para discussão.
3. **Regra do SIGAA (pág. 6):** o `.zip` entregue tem limite de **15 MB**, mas o edital permite expressamente disponibilizar a base de imagens por **link externo** documentado quando ultrapassar esse limite.

### Por que o que já está no repositório não basta
- `data/sample_smoke/` (**20 imagens, 4 classes**): formas sintéticas geradas por código (`generate_smoke_dataset.py`) apenas rotacionadas/escaladas. Excelente para testes automatizados (`pytest`) e checagem rápida, mas artificial demais para validação científica.
- `dataset_imagens.zip` (**160 imagens, 5 máscaras**): contém apenas **2 classes fortemente desbalanceadas** (`140` imagens de `folha` e `20` de `planta`), inviabilizando métricas multiclasse confiáveis de recuperação (`Precision@K`, matriz de confusão) e experimentos de escalabilidade real.

---

## 2. Levantamento Comparativo das Bases Públicas de Folhas (Verificado em dez/2026)

| Base de Imagens | Classes & Volume | Condições Visuais & Desafios | Máscaras *Ground Truth* | Acesso / Link Verificado & Tamanho | Adequação ao Edital |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **PlantVillage** | **38 classes** (14 espécies + saudável/doenças), **54.305 imagens** (`train`: 43.456; `test`: 10.849) | Fotos reais de folhas individuais sobre fundos variados (papel, mesa, sombra, variação de iluminação e textura de lesões) | Disponíveis na variante `segmented` de `mohanty/PlantVillage` (complementável com `LeafNet75`) | **Hugging Face (CC0-1.0):** [`BrandonFors/Plant-Diseases-PlantVillage-Dataset`](https://huggingface.co/datasets/BrandonFors/Plant-Diseases-PlantVillage-Dataset) (`test` Parquet = **169,8 MB**; `train` = 682,2 MB) e [`mohanty/PlantVillage`](https://huggingface.co/datasets/mohanty/PlantVillage) | **Excelente** — cobre escalabilidade até 5.000+ fotos reais, `RF08` sem vazamento, textura GLCM + forma e desafios reais de sombra para Otsu |
| **Flavia** | **32 espécies**, **~1.907 imagens** (50–77 por espécie) | Folhas escaneadas/fotografadas sem pecíolo em fundo branco uniforme | Não nativas (fundo branco permite contorno limpo, sem *ground truth* externo) | **SourceForge oficial (HTTP 200):** [`flavia.sourceforge.net`](https://flavia.sourceforge.net/) (`Leaves.tar.bz2`, **~965 MB**) • **Espelho HF (`openrail`):** [`perigo/flavia`](https://huggingface.co/datasets/perigo/flavia) (`flavia.zip`, **10,57 MB**) | **Boa como controle / Plano B** — ótima para morfologia pura, mas volume total (< 2.000) não atinge 5.000 imagens reais e não desafia segmentação |
| **Swedish Leaf** | **15 espécies**, **1.125 imagens** (75 por espécie, formato `.tif`) | Folhas escaneadas em fundo branco plano e homogêneo | Não nativas | **Linköping Univ. CVL (HTTP 200):** [`cvl.isy.liu.se/.../swedish-leaf`](https://www.cvl.isy.liu.se/en/research/datasets/swedish-leaf/) (15 arquivos `leaf1.zip`..`leaf15.zip`, ~250 MB cada = **~3,7 GB**) | **Limitada** — download pesado em `.tif`, apenas 1.125 fotos no total e cenário artificialmente fácil para segmentação |
| **Leafsnap** | **185 espécies**, **>30.000 imagens** (*Lab* + *Field*) | Mistura folhas prensadas (*Lab*) e fotos em campo com ramos/fundo natural (*Field*) | Parciais | **Alerta de disponibilidade:** o arquivo oficial `leafsnap-dataset.tar` retorna **HTTP 404** após redirecionamento HTTPS; registro Zenodo #5081734 não contém a base; depende de espelhos no Kaggle (exigem autenticação) | **Risco alto** — link oficial quebrado dificulta reprodutibilidade para o avaliador (`RN08`) |
| **LeafNet75 / Leaf-Segmentation** *(Auxiliar)* | Imagens de folhas *in-the-wild* pareadas com máscaras | Folhas em ambientes naturais complexos (solo, outras folhas, oclusão parcial) | **Sim** (máscaras binárias anotadas) | **Hugging Face:** [`LeafNet75/Leaf-Segmentation-Dataset`](https://huggingface.co/datasets/LeafNet75/Leaf-Segmentation-Dataset) (Parquet = **159,2 MB**) | **Complementar** — ideal como conjunto de estresse para auditar IoU/Dice da segmentação `Lab + Otsu` |

---

## 3. Mesa-Redonda (*BMad Party Mode*) — Debate das Opções

> **Participantes:** 📊 **Mary** (Business Analyst), 🏗️ **Winston** (System Architect), 💻 **Amelia** (Developer), 📋 **John** (Product Manager), 🎨 **Sally** (UX Designer).  
> **Cenário:** A mesma mesa de trabalho onde o time fechou a arquitetura Flutter + FastAPI semanas atrás, agora coberta de rascunhos da matriz de confusão do tijolo vermelho e prints do edital marcados a caneta.

**📋 John:** Gente, ponto importante de partida: o usuário liberou usar link externo para a base de imagens — não precisamos mais estrangular o dataset dentro dos 15 MB do SIGAA — e já escolheu o domínio: **folhas**. Agora não tem desculpa. A pergunta na mesa é: qual base real de folhas sustenta os três relatórios sem quebrar a demo ao vivo?

**🎨 Sally:** Eu voto direto em **Flavia** ou **Swedish Leaf**, e não é só por capricho visual. Vocês viram o que acabou de acontecer na demonstração com aquele tijolo vermelho quando a geometria falhou? No dia 15 a gente tem quinze minutos para mostrar o **OpticLab CBIR** funcionando ao vivo. Folha real sobre fundo claro e limpo deixa o contorno verde e a máscara de segmentação impecáveis na tela, mostra nervura e serrilhado de verdade e valoriza o trabalho de PDI que a banca quer ver.

**🏗️ Winston:** Sally, com todo respeito à estética da sua tela de split, se a gente escolher Swedish Leaf ou Flavia você acaba de quebrar o meu experimento de escalabilidade antes mesmo de rodar o primeiro script. Swedish Leaf tem pouco mais de mil imagens divididas em quinze arquivos gigantes em TIFF que somam quase quatro gigabytes! Flavia não chega a duas mil imagens. Como é que eu provo comportamento em cinco mil imagens reais sem duplicar foto e fazer maquiagem estatística? Com **PlantVillage** eu tenho mais de cinquenta e quatro mil fotos reais, licença totalmente aberta e download direto em Parquet.

**💻 Amelia:** Espera aí, Winston — antes de sair baixando cinquenta mil folhas, olha o que você vai jogar dentro do meu extrator tradicional de 34 dimensões. No PlantVillage bruto tem umas dez doenças diferentes *só de tomate*, tudo com a mesma silhueta de folha de tomate! O nosso extrator atual converte a ROI para tons de cinza e dá peso pesado para forma, assinatura radial e Hu. Se você despejar trinta e oito classes sem critério, o PDI tradicional vai confundir metade das classes porque a geometria é quase idêntica, a média de precisão vai despencar e na hora da arguição o professor vai perguntar por que o sistema erra tanto. Sem contar que tem sombra de folha, mão segurando talo e fundo cinza irregular — o Otsu vai sofrer!

**📊 Mary:** Vocês dois acabaram de provar exatamente por que o **PlantVillage** é a escolha certa — só que não do jeito bruto que o Winston ia puxar, nem fugindo do problema como a Sally quer! Leiam a página três do edital de novo: *"permitindo investigar desafios reais de segmentação, representação e recuperação"*. Se você escolhe uma base de fundo branco estéril igual à Flavia, onde o Otsu acerta 99% sem esforço e o cosseno dá 99% para todo mundo, o relatório de PDI vira água com açúcar. Agora, se a gente fizer uma **curadoria inteligente** dentro do PlantVillage — dez classes bem escolhidas: oito espécies com formatos de folha bem distintos para dar sinal claro de geometria, mais duas classes com lesões e manchas fortes para testar se a textura GLCM e o DINOv2 conseguem separar o que tem contorno parecido — aí você tem ciência de verdade!

**💻 Amelia:** Ok... nessa modelagem eu até entro. Oito espécies distintas na silhueta mais duas classes ricas em textura dão exatamente o contraste que falta na mini-base sintética. E tem mais uma vantagem técnica: o split de teste já tem quase onze mil imagens em cento e setenta megabytes. A gente separa um bloco exclusivo de consultas externas que nunca encostam no índice FAISS, garantindo o requisito `RF08` sem vazamento de dados, e ainda sobra volume de sobra para o Winston medir mil e cinco mil imagens reais.

**🏗️ Winston:** E resolve o outro risco que quase derrubou a gente na pesquisa: o link oficial do Leafsnap está dando 404, e Kaggle exige login na mão — péssimo para reprodutibilidade. No Hugging Face com licença CC0-1.0, um script Python baixa tudo de forma determinística com uma semente fixa, grava um manifesto com hashes e qualquer avaliador consegue reproduzir exatamente a mesma coleção.

**🎨 Sally:** Ainda não estou 100% convencida de abandonar o fundo limpo sem testar antes. Tudo bem adotar o **PlantVillage curado** como coleção oficial na demo, mas eu faço questão de duas coisas: primeiro, que a gente meça o IoU e o Dice de verdade em vez de chutar que o Otsu aguentou as sombras do PlantVillage — e para isso dá para usar a própria versão já segmentada ou uma amostra de segmentação em campo como referência; segundo, quero manter o **Flavia compacto** na manga como conjunto de controle se descobrirmos que alguma espécie específica do PlantVillage virou ruído puro na máscara da interface.

**📋 John:** Isso aí já é argumento sólido para a arguição oral, inclusive — contrastar fundo controlado versus fundo fotográfico real. Decisão tomada, sem atalho fácil: vamos de **PlantVillage com curadoria em 10 classes** como base oficial (`leaves_core` + recorte de escalabilidade `leaves_scale`), auditoria real de segmentação com máscaras de referência e Flavia apenas como controle opcional. Agora vamos botar esse plano em pé antes de mexer em código.

---

## 4. Parecer Técnico Consolidado

### Decisão Oficial
Adotar o **PlantVillage** ([`BrandonFors/Plant-Diseases-PlantVillage-Dataset`](https://huggingface.co/datasets/BrandonFors/Plant-Diseases-PlantVillage-Dataset), licença `CC0-1.0`) como **banco de imagens oficial** do projeto, por meio de download programático via link externo e **curadoria determinística** em dois recortes complementares, apoiados por auditoria real de segmentação:

1. **Coleção Principal (`leaves_core`) — Demo, Relatório PDI (3.2) e Relatório RI (3.3):**
   - **10 classes balanceadas** extraídas do dataset:
     - **8 classes de espécies saudáveis com morfologias foliares distintas** (testam contorno, excentricidade, assinatura radial e Hu): *Apple healthy, Cherry healthy, Corn (maize) healthy, Grape healthy, Peach healthy, Pepper bell healthy, Potato healthy, Strawberry healthy* (sujeito a confirmação exata dos nomes de rótulo presentes no Parquet na Fase 1).
     - **2 classes com padrões visuais/texturais marcantes** (testam textura estatística + GLCM vs. embeddings profundos do DINOv2): ex. *Apple Cedar apple rust* e *Grape Black rot* (ou *Tomato Early blight*).
   - **Partição indexada (`data/leaves_real/index/`):** **50 imagens/classe = 500 imagens reais** indexadas no SQLite + FAISS.
   - **Partição de consultas externas (`data/leaves_real/queries/`, `RF08`):** **10 imagens/classe = 100 imagens reais** rigorosamente **disjuntas** do índice (nunca inseridas no FAISS), garantindo avaliação honesta de generalização.
2. **Recorte de Escalabilidade (`leaves_scale`) — Relatório do Arquiteto (3.1):**
   - Subconjuntos progressivos reais de **50, 200, 500, 1.000 e 5.000 imagens** amostrados do mesmo repositório PlantVillage (sem duplicação sintética de amostras).
3. **Conjunto de Auditoria de Segmentação (`data/leaves_real/masks/`) — Relatório PDI (3.2):**
   - Amostra de **50 a 100 imagens** com máscaras binárias de referência obtidas da configuração `segmented` de [`mohanty/PlantVillage`](https://huggingface.co/datasets/mohanty/PlantVillage) (derivação binária `pixel > 0` sobre a folha segmentada) e/ou amostra de [`LeafNet75/Leaf-Segmentation-Dataset`](https://huggingface.co/datasets/LeafNet75/Leaf-Segmentation-Dataset) para cálculo objetivo de **IoU** e **Dice** da segmentação `Lab + Otsu`.
4. **Plano B / Controle de Fundo Ideal (Opcional):**
   - **Flavia** via [`perigo/flavia`](https://huggingface.co/datasets/perigo/flavia) (`10,57 MB`, fundo branco uniforme) como experimento comparativo caso se deseje isolar o efeito do fundo no desempenho da segmentação tradicional.

### Rastreabilidade aos Requisitos do Edital

| Requisito / Seção do Edital | Como a Decisão Atende |
| :--- | :--- |
| **`RF01`–`RF08` (Coleção, consulta, seleção de abordagem, ranking, `top-k`, metadados, consulta externa)** | `leaves_core` oferece 500 imagens indexadas com rótulo botânico claro + 100 consultas externas inéditas (`RF08`) em `queries/`. |
| **`RF09`, `RN03`, `RN04` (Segmentação → representação → descrição)** | Folhas reais com contraste moderado, sombras e pecíolos testam `Lab + Otsu + morfologia` em condições autênticas, permitindo medir IoU/Dice reais. |
| **`RN05`, `RN06`, `RN07` (DINOv2, FAISS, consistência)** | Todas as imagens indexadas e consultadas passam pelo mesmo `CbirService` / `TraditionalExtractor` (34d) e `DinoV2Extractor` (384d). |
| **`RN08` & Limite de 15 MB do SIGAA (Seção 4)** | `data/leaves_real/` permanece fora do `.zip` (listado no `.gitignore`) e é reproduzido por script único apontando para o link oficial do Hugging Face no `README.md`. |
| **3.1 Arquiteto de Software** | Benchmark real com 50 → 5.000 fotos mede extração, inserção FAISS, busca `IndexFlatIP`, memória e tamanho em disco sem imagens repetidas. |
| **3.2 Engenheiro de PDI** | Avalia IoU/Dice em folhas reais e aplica as 9 transformações (`avaliacao_completa.py`) sobre amostra real estratificada de `leaves_core`. |
| **3.3 Engenheiro de RI** | Avalia 100 consultas externas (`RF08`) sobre 500 indexadas com `Precision@1/5/10`, `Recall@K`, `mAP`, matriz de confusão e análise dos casos de falha (sombras, folhas alongadas similares, lesões). |

### Riscos Identificados e Mitigações
- **Desbalanceamento ou nomes de rótulos no Parquet:** na Fase 1, inspecionar os rótulos exatos e garantir exatamente `50 + 10` imagens por classe (o split `test` de `BrandonFors/Plant-Diseases-PlantVillage-Dataset` tem 10.849 exemplos, mas caso alguma das 10 classes escolhidas tenha `< 60` amostras no `test`, complementar deterministicamente a partir do split `train` ou ajustar a seleção para 10 classes com `≥ 60` amostras).
- **Queda da segmentação `Lab + Otsu` em fundos acinzentados com sombra:** registrar explicitamente os casos de `fallback_center_roi` e baixo IoU no relatório 3.2 como limitação documentada da limiarização global (evidência experimental de alto valor acadêmico).
- **Tempo de ingestão DINOv2 para 5.000 imagens na escalabilidade:** no experimento 3.1, separar claramente o tempo de extração de embeddings (que cresce linearmente com GPU/MPS vs. CPU) do tempo de construção e busca do índice FAISS.

---

## 5. Plano de Implementação Passo a Passo

```mermaid
flowchart LR
    HF["Hugging Face Parquet<br/>(PlantVillage CC0-1.0)"] -->|"Fase 1: prepare_leaves_dataset.py (seed=42)"| DIR["data/leaves_real/<br/>index (500) | queries (100) | scale (50..5000) | masks"]
    DIR -->|"Fase 2: ingest_collection.py (HTTP / CbirService)"| API["FastAPI + SQLite + FAISS<br/>(coleção: leaves_core)"]
    API -->|"Fase 5: Demo ao vivo"| UI["OpticLab CBIR (Flutter)<br/>Consultas externas (queries/)"]
    DIR -->|"Fase 3: avaliar_segmentacao_real.py"| R2["CSV/Gráficos PDI (IoU, Dice, Transformações)"]
    DIR -->|"Fase 4: avaliacao_completa.py + avaliacao_recuperacao.py + benchmark"| R13["CSVs dos 3 Relatórios<br/>(Arquiteto 3.1, PDI 3.2, RI 3.3)"]
```

### Fase 1 — Aquisição e Curadoria Reprodutível (`backend/scripts/prepare_leaves_dataset.py`)
- **Objetivo:** baixar o PlantVillage do Hugging Face de forma automática, determinística (`seed=42`) e idempotente, gerando o diretório estruturado em `data/leaves_real/`.
- **Estrutura alvo:**
  ```text
  data/leaves_real/
    index/<classe>/<classe>_001.jpg ... _050.jpg    # 500 imagens para indexação
    queries/<classe>/<classe>_q01.jpg ... _q10.jpg  # 100 consultas externas (RF08)
    scale/                                          # Lista/subconjunto até 5.000 imagens reais
    masks/                                          # Amostra 50–100 máscaras GT para IoU/Dice
    manifest.json                                   # Origem, licença, seed, contagens e SHA-256
  ```
- **Especificação técnica:**
  - Usar `huggingface_hub` / `pyarrow` (ou `datasets`) para ler diretamente os arquivos Parquet de `BrandonFors/Plant-Diseases-PlantVillage-Dataset` sem precisar clonar o repositório inteiro quando `--skip-scale` estiver ativo (apenas `test-00000-of-00001.parquet` de `169,8 MB` já supre `leaves_core`, e `train` é baixado apenas se o usuário solicitar `--with-scale-5000`).
  - Redimensionar imagens preservando proporção para no máximo `512 px` no maior lado (JPEG qualidade `92`), padronizando entrada e economizando disco (~25 KB/imagem → ~15 MB para 600 imagens).
  - Garantir **interseção zero** entre `index/` e `queries/` via hash de conteúdo e separação por índice embaralhado com `seed=42`.
  - Garantir que `data/leaves_real/` e caches pesados estejam no `.gitignore` para não contaminar o `.zip` do SIGAA.

### Fase 2 — Ingestão em Lote na API e FAISS (`backend/scripts/ingest_collection.py`)
- **Objetivo:** permitir popular a coleção `leaves_core` (ou qualquer coleção alvo) com as 500 imagens de `data/leaves_real/index/` em lote, sem upload manual na UI.
- **Especificação técnica:**
  - Modo padrão via HTTP (`POST /api/v1/collections/{collection_id}/images` em lotes de 20–25 imagens usando `httpx`) contra o servidor FastAPI ativo — validando de ponta a ponta o contrato cliente-servidor (`RN01`, `RN07`).
  - Modo opcional `--direct` chamando `CbirService` diretamente para cargas grandes de benchmark (`1.000`–`5.000` imagens).
  - Registrar ao final: tempo total de ingestão, throughput (`imagens/s`), contagem no SQLite e tamanho em disco dos índices `traditional.faiss` e `deep.faiss`.

### Fase 3 — Auditoria Real de Segmentação (`experiments/avaliar_segmentacao_real.py`)
- **Objetivo:** atender o relatório do **Engenheiro de PDI (3.2)** com avaliação quantitativa real da segmentação `Lab + Otsu + morfologia`.
- **Métricas calculadas por imagem e agregadas por classe:**
  - `IoU` (*Intersection over Union*), `Dice` (*F1 de máscara*), `foreground_ratio`, `method_used` (`lab_border_otsu_morph` vs. `fallback_center_roi`).
- **Saídas:** `resultados/segmentacao_leaves_real/metricas_segmentacao.csv`, resumo estatístico (mediana, IQR, pior/melhor caso) e montagem visual de exemplos de sucesso e falha para os slides/relatório.

### Fase 4 — Execução dos 3 Desenhos Experimentais
1. **Experimento 3.1 — Arquiteto de Software (Desempenho e Escalabilidade):**
   - Medir ingestão e busca nas coleções de **50, 200, 500, 1.000 e 5.000 imagens reais** (5 repetições de busca `top-10` por tamanho, reportando mediana e IQR).
   - Separar explicitamente: (a) latência de extração Tradicional vs. DINOv2; (b) latência de busca FAISS (`IndexFlatIP`); (c) uso de RAM e tamanho dos arquivos `.faiss` e `.sqlite3`.
2. **Experimento 3.2 — Engenheiro de PDI (Robustez a Transformações):**
   - Executar o script existente sobre amostra estratificada real (ex.: 5 imagens por classe = 50 imagens base × 35 variações = 1.750 comparações por abordagem):
     ```bash
     python experiments/avaliacao_completa.py \
       --dataset data/leaves_real/index \
       --max-images 50 \
       --output resultados/avaliacao_leaves_real
     ```
   - Identificar os **limites operacionais** de cada transformação (escala, translação, rotação, espelhamento, cisalhamento, brilho, contraste, ruído gaussiano, desfoque) em que a similaridade cosseno cai abaixo do limiar de recuperação confiável.
3. **Experimento 3.3 — Engenheiro de RI (`experiments/avaliacao_recuperacao.py`):**
   - Criar script dedicado para rodar as **100 consultas externas (`data/leaves_real/queries/`)** contra as **500 indexadas (`leaves_core`)** nas duas abordagens (`traditional` e `deep`), para `K ∈ {1, 3, 5, 10}`.
   - Calcular `Precision@K`, `Recall@K`, `mAP`, latência mediana de consulta e matriz de confusão por classe, exportando os **top-5 erros mais instrutivos** (ex.: sombra induzindo máscara errada no PDI tradicional ou lesões parecidas entre espécies).

### Fase 5 — Integração na Demo (`OpticLab CBIR`) e Documentação de Entrega
- Manter `default` (mini-base de 20 imagens) para testes rápidos e criar `leaves_core` (500 imagens reais) pronta para a apresentação.
- Na interface Flutter (**OpticLab CBIR**), trocar o campo **Coleção ativa** para `leaves_core`, atualizar e demonstrar ao vivo com imagens inéditas de `data/leaves_real/queries/` no modo **Comparar** (PDI Tradicional 34d × DINOv2 384d).
- Atualizar o [README.md](file:///Users/handersonlima/Desktop/pdi-unidade3-master/README.md) com:
  - Link oficial do dataset no Hugging Face (`BrandonFors/Plant-Diseases-PlantVillage-Dataset`, `CC0-1.0`);
  - Comandos exatos de `prepare_leaves_dataset.py` e `ingest_collection.py`;
  - Confirmação de que o `.zip` final (código + docs + relatórios + `sample_smoke` + `build/web` opcional) fica abaixo de **15 MB**.

---

## 6. Checklist de Definição de Pronto (DoD) & Resultados Obtidos

- [x] **Passo 1:** Implementado `backend/scripts/prepare_leaves_dataset.py` e gerado `data/leaves_real/` (`500` index + `100` queries disjuntas + `44` pares imagem/máscara + `manifest.json`).
- [x] **Passo 2:** Implementado `backend/scripts/ingest_collection.py` e populada a coleção `leaves_core` via API HTTP (`500` imagens em `16,92 s`, `29,56 img/s`; `traditional.faiss = 66,45 KB`, `deep.faiss = 750,04 KB`).
- [x] **Passo 3:** Implementado e executado `experiments/avaliar_segmentacao_real.py` sobre 44 folhas *in-the-wild* (LeafNet75): `IoU médio = 0,2213` (mediana `0,2056`, IQR `0,1827`, máx. `0,6702`), `Dice médio = 0,3375`, `0` fallbacks.
- [x] **Passo 4:** Implementado `experiments/avaliacao_recuperacao.py`, estratificado `experiments/avaliacao_completa.py` e executados os 3 papéis:
  - **3.1 Arquiteto (`resultados/escalabilidade_leaves_real/benchmark_faiss.csv`):** busca `top-10` FAISS para `5.000` vetores levou `0,0201 ms` (34d, `0,6485 MB`) e `0,1709 ms` (384d, `7,3242 MB`).
  - **3.2 PDI (`resultados/avaliacao_leaves_real/resumo_transformacoes.csv`, 30 imagens estratificadas):** menor média no Tradicional foi `translação = 0,7440` e `escala = 0,8160` (vs. `0,9193` e `0,9379` no DINOv2); DINOv2 teve pior mínimo em `ruído gaussiano = 0,4947` (média `0,9341` vs. `0,9844` no Tradicional).
  - **3.3 RI (`resultados/recuperacao_leaves_real/resumo_recuperacao.json`, 500 indexadas × 100 consultas externas):** **PDI Tradicional** `P@1 = 0,520`, `P@5 = 0,418`, `mAP = 0,2564` (extração `8,48 ms`, busca `0,0405 ms`) vs. **DINOv2** `P@1 = 0,970`, `P@5 = 0,948`, `mAP = 0,8580` (extração `22,81 ms`, busca `0,0675 ms`).
- [x] **Passo 5:** Validada busca ao vivo na API para `leaves_core` (`corn_healthy_q01.jpg`: `4/5` no Tradicional em `22,66 ms` e `5/5` no DINOv2 em `70,17 ms`), atualizado `.gitignore` (`data/leaves_real/`) e `README.md`.
