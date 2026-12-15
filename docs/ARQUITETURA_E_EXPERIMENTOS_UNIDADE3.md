# Unidade III — Arquitetura de Software e Processamento Digital de Imagens

## 1. Arquitetura cliente-servidor

O sistema segue arquitetura cliente-servidor em três camadas lógicas:

1. **Apresentação (Flutter Web/Desktop):** recebe imagem/coleção, envia requisições HTTP multipart e apresenta máscara, sobreposição e ranking de similaridade.
2. **Aplicação (FastAPI):** valida requisições, coordena indexação, busca, persistência e serialização das respostas. API REST versionada em `/api/v1`.
3. **Domínio e persistência (Python):** OpenCV/NumPy implementam PDI tradicional; Transformers/PyTorch executam DINOv2; FAISS armazena e consulta vetores; SQLite armazena metadados e caminhos dos arquivos.

### Fluxo de informação

**Indexação:** Flutter → `POST /api/v1/collections/{id}/images` (multipart/form-data) → FastAPI → decodificação RGB (`uint8`, H×W×3) → extrator tradicional (vetor `float32[34]`) e extrator profundo (vetor `float32[384]`) → normalização L2 → índices FAISS separados → arquivo original no storage e metadados SQLite.

**Consulta:** Flutter → `POST /api/v1/search` (imagem + coleção + abordagem + top_k) → mesmo extrator usado na indexação → consulta FAISS por produto interno (equivalente a cosseno para vetores L2-normalizados) → SQLite resolve IDs → JSON com ranking, pontuação, latência e URLs das imagens. Na abordagem tradicional, a API também retorna máscara e overlay PNG em Base64.

### Formatos e contratos

| Elemento | Formato |
|---|---|
| Imagem de entrada/armazenada | PNG/JPEG/BMP/WebP/TIFF; bytes HTTP multipart |
| Imagem em memória | RGB `uint8`, matriz H×W×3 |
| Máscara | PNG binário (0/255) |
| Descritor tradicional | vetor `float32`, 34 dimensões, L2 |
| Descritor profundo | embedding DINOv2 `[CLS]`, `float32`, 384 dimensões, L2 |
| Índices | FAISS `IndexFlatIP`, um por coleção e abordagem |
| Metadados | SQLite |
| Comunicação | HTTP/REST, JSON + multipart/form-data; artefatos PNG em Base64 |

## 2. Representação visual tradicional

A segmentação implementada converte a imagem para o espaço CIE Lab, estima saliência pela diferença entre cores do objeto e bordas, aplica limiarização de Otsu, fechamento/abertura morfológica e seleciona o maior componente conexo. A região segmentada gera máscara, contorno, caixa delimitadora e ROI. Em casos degenerados há fallback para uma região central, identificado por `method_used=fallback_center_roi`.

O vetor de 34 dimensões combina: fronteira/região (4), assinatura radial e momentos estatísticos (4), momentos invariantes de Hu (7), textura estatística (7) e GLCM (12). Os blocos são ponderados e concatenados, com normalização L2.

## 3. Representação profunda

DINOv2 (`facebook/dinov2-small`) é usado sem fine-tuning. A imagem é pré-processada pelo processador do modelo; o token `[CLS]` da última camada forma o embedding de 384 dimensões, normalizado em L2. A abordagem profunda não usa a máscara tradicional nesta implementação: aprende uma representação global da imagem.

## 4. Desenho experimental reproduzível

Executar na raiz do repositório:

```bash
cd backend && uv sync && cd ..
python experiments/avaliacao_completa.py --dataset data/sample_smoke --output resultados/avaliacao_unidade3
```

Para uma execução rápida sem DINOv2:

```bash
python experiments/avaliacao_completa.py --dataset data/sample_smoke --approaches traditional
```

O dataset deve ter uma subpasta por classe/objeto. O script mede similaridade cosseno entre cada imagem original e suas versões transformadas, tempo de extração, taxa de imagens/s, versões das bibliotecas e memória Python via `tracemalloc`. As transformações e níveis são: escala (0,5–1,3), translação (5–30% da dimensão), rotação (15°–180°), espelhamento, cisalhamento (0,1–0,4), brilho (±30/60), contraste (0,5–1,5), ruído gaussiano (σ 5–30) e desfoque (kernel 3–9).

Saídas: `similaridade_transformacoes.csv`, `resumo_transformacoes.csv`, `diagnostico_segmentacao.csv` e `metadados_execucao.json`.

### Métricas e justificativas

- **Similaridade cosseno:** mede preservação da representação após transformação; quanto mais próximo de 1, maior estabilidade. É coerente com a métrica usada pelo FAISS.
- **IoU e Dice:** devem ser calculados quando existirem máscaras de referência anotadas; quantificam sobreposição entre segmentação automática e verdade-terreno. A área frontal e caixa delimitadora do CSV são diagnósticos, não medidas de acurácia.
- **Latência (ms), throughput (imagens/s), memória e crescimento por tamanho de coleção:** caracterizam desempenho e escalabilidade. Repetir cada cenário pelo menos 5 vezes, reportando mediana e intervalo interquartil, em máquina e configuração fixas.
- **Recall@K / precisão@K:** avaliar recuperação usando rótulos de classe; considerar acerto quando uma das K imagens recuperadas pertence à classe da consulta.

### Experimento de escalabilidade recomendado

Formar coleções com 20, 100, 500, 1.000 e 5.000 imagens (ou todos os tamanhos disponíveis), repetir indexação e consulta, registrar tempo total e tempo por imagem, latência de busca, memória do processo e tamanho dos arquivos FAISS/SQLite. Separar tempo de extração do tempo de busca. Informar CPU, RAM, GPU, sistema operacional, versões Python/PyTorch/OpenCV/FAISS e dispositivo (`cpu`, `cuda` ou `mps`). O índice atual `IndexFlatIP` faz busca exata; custo de consulta e memória crescem linearmente com o número de vetores, portanto grandes bases podem exigir índice aproximado ou particionamento.

## 5. Evidências funcionais e não funcionais

A suíte em `backend/tests/` cobre decodificação, segmentação, dimensão/normalização dos descritores, discriminação entre classes, consulta top-1, upload, busca nas duas abordagens, entrega de arquivo e reindexação. Executar `cd backend && uv run pytest -v`. A verificação da abordagem profunda requer download inicial dos pesos DINOv2.

Requisitos não funcionais evidenciados pela implementação: contrato de extração comum para indexação e consulta (consistência), vetores normalizados, índices separados por abordagem, persistência de metadados e índices, validação de parâmetros da API e seleção automática de acelerador com fallback para CPU. Segurança operacional adicional recomendada: autenticação, limites de tamanho/quantidade de upload, quotas, validação de conteúdo real e CORS restrito em produção.

## 6. Limitações e melhorias

- A segmentação Lab/Otsu presume contraste entre objeto e fundo; objetos múltiplos, fundos complexos ou baixo contraste podem exigir GrabCut, watershed ou segmentador aprendido.
- O maior componente conectado pode descartar partes desconectadas do mesmo objeto.
- Descritores geométricos tradicionais não são invariantes a todas as transformações; espelhamento, rotação e cisalhamento podem alterar a ordenação.
- DINOv2 fornece embedding global; recorte/segmentação da região de interesse ou pooling de patches pode melhorar tarefas centradas em objetos pequenos.
- `IndexFlatIP` é exato e simples, mas não é a opção mais econômica para bases muito grandes.
- A avaliação de segmentação só é conclusiva com máscaras verdade-terreno; o dataset demo não substitui anotações.
- O script de avaliação mede memória Python; para PyTorch/OpenCV, complementar com RSS do processo e memória GPU.

## 7. Resultados

Não preencher resultados hipotéticos. Executar os experimentos na máquina-alvo, anexar os CSVs/JSON gerados e inserir aqui as tabelas, gráficos, condições de execução, análise dos limites de transformação, gargalos observados e comparação entre abordagem tradicional e profunda.

### Benchmark específico do índice FAISS

O benchmark abaixo isola o custo do mecanismo de busca (não inclui processamento das imagens):

```bash
python experiments/benchmark_escalabilidade.py --sizes 20 100 500 1000 5000 --repeats 7
```

Ele testa as duas dimensões reais (34 e 384), mede construção do `IndexFlatIP` e busca `top-10`, reportando mediana e IQR após repetições, além da memória ocupada pelos vetores. Para medir a aplicação completa, executar também a indexação e as consultas pela API com os mesmos tamanhos de coleção.

### Execução de referência já realizada

Foi executada a avaliação tradicional na mini-base `data/sample_smoke` (20 imagens, 4 classes), em Linux x86-64, Python 3.13.5 e OpenCV 4.13.0. O script processou as 20 imagens em 12,25 s (1,633 imagens/s), com pico de 5,90 MB reportado pelo `tracemalloc` — valor que não inclui toda a memória nativa de OpenCV. Na similaridade cosseno média da representação tradicional, os resultados foram: escala 0,9458; translação 0,9193; rotação 0,9658; espelhamento 1,0000; cisalhamento 0,8899; brilho 0,9489; contraste 0,9520; ruído gaussiano 0,8993; desfoque 0,9440. Esses valores são médias sobre os níveis e as 20 imagens da mini-base, não limites universais. O pior caso observado no conjunto foi 0,6601 (ruído gaussiano). Cisalhamento e ruído foram os grupos com menor similaridade média, sugerindo maior sensibilidade da representação tradicional nessas condições.

A execução profunda e o benchmark FAISS devem ser realizados no ambiente com `uv sync`; não se devem extrapolar esses resultados tradicionais para DINOv2 nem para coleções maiores.
