
import cv2
import numpy as np
import pandas as pd

from pathlib import Path
from caracteristicas import extrair_caracteristicas
from extrator_dinov2 import carregar_modelo, extrair_caracteristicas as extrair_dino

# ==========================================
# 1. CONFIGURACAO
# ==========================================

BASE = Path(__file__).resolve().parent

PASTA_IMAGENS = BASE / "dataset" / "originais"
PASTA_MASCARAS = BASE / "mascaras"
PASTA_RESULTADOS = BASE / "resultados"

PASTA_TEMP = BASE / "transformacoes" / "comparacao_metodos"

PASTA_RESULTADOS.mkdir(parents=True, exist_ok=True)
PASTA_TEMP.mkdir(parents=True, exist_ok=True)

ARQUIVO_SAIDA = PASTA_RESULTADOS / "comparacao_tradicional_dinov2.csv"

FORMATOS = [".jpg", ".jpeg", ".png", ".bmp", ".webp"]

NOMES_CARACTERISTICAS = [
    "area", "perimetro", "circularidade",
    "largura", "altura", "proporcao", "solidez",
    "media_vermelho", "media_verde", "media_azul",
    "media_textura", "desvio_textura", "entropia"
]


# ==========================================
# 2. SIMILARIDADE DE COSSENO
# ==========================================

def similaridade_cosseno(v1, v2):

    v1 = np.asarray(v1, dtype=np.float64).flatten()
    v2 = np.asarray(v2, dtype=np.float64).flatten()

    n1 = np.linalg.norm(v1)
    n2 = np.linalg.norm(v2)

    if n1 == 0 or n2 == 0:
        return 0.0

    return float(np.dot(v1, v2) / (n1 * n2))


def converter_vetor(vetor):

    if hasattr(vetor, "detach"):
        vetor = vetor.detach().cpu().numpy()

    return np.asarray(vetor, dtype=np.float32).flatten()


# ==========================================
# 3. TRANSFORMAR IMAGEM E MASCARA
# ==========================================

def transformar_par(imagem, mascara):

    altura, largura = imagem.shape[:2]
    centro = (largura // 2, altura // 2)

    resultados = {}

    # ESCALA
    matriz = cv2.getRotationMatrix2D(centro, 0, 0.70)

    resultados["escala"] = (
        cv2.warpAffine(
            imagem, matriz, (largura, altura),
            borderValue=(255, 255, 255)
        ),
        cv2.warpAffine(
            mascara, matriz, (largura, altura),
            flags=cv2.INTER_NEAREST,
            borderValue=0
        )
    )

    # TRANSLAÇÃO
    matriz = np.float32([
        [1, 0, 30],
        [0, 1, 30]
    ])

    resultados["translacao"] = (
        cv2.warpAffine(
            imagem, matriz, (largura, altura),
            borderValue=(255, 255, 255)
        ),
        cv2.warpAffine(
            mascara, matriz, (largura, altura),
            flags=cv2.INTER_NEAREST,
            borderValue=0
        )
    )

    # ROTAÇÃO
    matriz = cv2.getRotationMatrix2D(centro, 30, 1.0)

    resultados["rotacao"] = (
        cv2.warpAffine(
            imagem, matriz, (largura, altura),
            borderValue=(255, 255, 255)
        ),
        cv2.warpAffine(
            mascara, matriz, (largura, altura),
            flags=cv2.INTER_NEAREST,
            borderValue=0
        )
    )

    # ESPELHAMENTO
    resultados["espelhamento"] = (
        cv2.flip(imagem, 1),
        cv2.flip(mascara, 1)
    )

    # CISALHAMENTO
    matriz = np.float32([
        [1, 0.25, 0],
        [0, 1, 0]
    ])

    resultados["cisalhamento"] = (
        cv2.warpAffine(
            imagem, matriz, (largura, altura),
            borderValue=(255, 255, 255)
        ),
        cv2.warpAffine(
            mascara, matriz, (largura, altura),
            flags=cv2.INTER_NEAREST,
            borderValue=0
        )
    )

    # BRILHO
    resultados["brilho"] = (
        cv2.convertScaleAbs(imagem, alpha=1.0, beta=40),
        mascara.copy()
    )

    # CONTRASTE
    resultados["contraste"] = (
        cv2.convertScaleAbs(imagem, alpha=1.5, beta=0),
        mascara.copy()
    )

    # TEXTURA
    resultados["textura"] = (
        cv2.GaussianBlur(imagem, (9, 9), 0),
        mascara.copy()
    )

    return resultados


# ==========================================
# 4. EXECUTAR COMPARACAO
# ==========================================

def executar():

    arquivos = sorted([
        p for p in PASTA_IMAGENS.iterdir()
        if p.suffix.lower() in FORMATOS
    ])

    print("\n===================================")
    print("COMPARACAO TRADICIONAL X DINOV2")
    print("===================================")
    print("Imagens encontradas:", len(arquivos))

    if not arquivos:
        print("Nenhuma imagem encontrada.")
        return

    # Primeiro, extrair as caracteristicas originais.
    dados_originais = []
    imagens_validas = []

    for caminho in arquivos:

        imagem = cv2.imread(str(caminho))
        caminho_mascara = PASTA_MASCARAS / f"{caminho.stem}_mascara.png"

        mascara = cv2.imread(
            str(caminho_mascara),
            cv2.IMREAD_GRAYSCALE
        )

        if imagem is None or mascara is None:
            print("[IGNORADA]", caminho.name, "- imagem ou mascara ausente")
            continue

        if mascara.shape != imagem.shape[:2]:
            mascara = cv2.resize(
                mascara,
                (imagem.shape[1], imagem.shape[0]),
                interpolation=cv2.INTER_NEAREST
            )

        mascara = np.where(mascara > 127, 255, 0).astype(np.uint8)

        caracteristicas = extrair_caracteristicas(imagem, mascara)

        if caracteristicas is None:
            print("[IGNORADA]", caminho.name, "- mascara sem regiao")
            continue

        vetor = np.array(
            [caracteristicas[n] for n in NOMES_CARACTERISTICAS],
            dtype=np.float64
        )

        dados_originais.append(vetor)
        imagens_validas.append((caminho, imagem, mascara, vetor))

    if not imagens_validas:
        print("Nenhuma imagem valida para comparar.")
        return

    # Normalizacao baseada somente nas imagens originais.
    matriz_originais = np.vstack(dados_originais)
    medias = matriz_originais.mean(axis=0)
    desvios = matriz_originais.std(axis=0)
    desvios[desvios == 0] = 1

    # Carregar DINOv2 uma unica vez.
    print("\nCarregando DINOv2...")
    modelo = carregar_modelo()

    resultados = []
    erros = 0

    for indice, (caminho, imagem, mascara, vetor_original) in enumerate(
        imagens_validas, start=1
    ):

        print(f"\n[{indice}/{len(imagens_validas)}] {caminho.name}")

        try:
            dino_original = converter_vetor(
                extrair_dino(modelo, caminho)
            )

            transformacoes = transformar_par(imagem, mascara)

            for nome, (imagem_t, mascara_t) in transformacoes.items():

                caracteristicas_t = extrair_caracteristicas(
                    imagem_t, mascara_t
                )

                if caracteristicas_t is None:
                    print("  [SEM REGIAO]", nome)
                    continue

                vetor_t = np.array(
                    [caracteristicas_t[n] for n in NOMES_CARACTERISTICAS],
                    dtype=np.float64
                )

                # Comparacao tradicional com padronizacao.
                original_padronizado = (vetor_original - medias) / desvios
                transformado_padronizado = (vetor_t - medias) / desvios

                sim_tradicional = similaridade_cosseno(
                    original_padronizado,
                    transformado_padronizado
                )

                # Salvar imagem transformada para extrair DINOv2.
                pasta = PASTA_TEMP / nome
                pasta.mkdir(parents=True, exist_ok=True)

                caminho_temp = pasta / f"{caminho.stem}_{nome}.png"
                cv2.imwrite(str(caminho_temp), imagem_t)

                dino_transformado = converter_vetor(
                    extrair_dino(modelo, caminho_temp)
                )

                sim_dino = similaridade_cosseno(
                    dino_original,
                    dino_transformado
                )

                resultados.append({
                    "imagem": caminho.name,
                    "transformacao": nome,
                    "similaridade_tradicional": sim_tradicional,
                    "similaridade_dinov2": sim_dino
                })

                print(
                    f"  {nome}: "
                    f"Tradicional={sim_tradicional:.4f} | "
                    f"DINOv2={sim_dino:.4f}"
                )

        except Exception as erro:
            print("[ERRO]", caminho.name, erro)
            erros += 1

    # ======================================
    # 5. SALVAR RESULTADOS
    # ======================================

    if not resultados:
        print("\nNenhuma comparacao foi concluida.")
        return

    df = pd.DataFrame(resultados)
    df.to_csv(ARQUIVO_SAIDA, index=False, encoding="utf-8-sig")

    resumo = (
        df.groupby("transformacao")[
            ["similaridade_tradicional", "similaridade_dinov2"]
        ]
        .mean()
        .reset_index()
    )

    resumo.to_csv(
        PASTA_RESULTADOS / "resumo_comparacao_metodos.csv",
        index=False,
        encoding="utf-8-sig"
    )

    print("\n===================================")
    print("RESUMO DA COMPARACAO")
    print("===================================")
    print(resumo.to_string(index=False))

    print("\nComparacoes realizadas:", len(df))
    print("Erros:", erros)
    print("Arquivo detalhado:", ARQUIVO_SAIDA)
    print("Resumo salvo em: resultados/resumo_comparacao_metodos.csv")


if __name__ == "__main__":
    executar()
