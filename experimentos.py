
import cv2
import csv
import numpy as np

from pathlib import Path
from extrator_dinov2 import carregar_modelo, extrair_caracteristicas

# ==========================================
# 1. CONFIGURACAO
# ==========================================

BASE = Path(__file__).resolve().parent

PASTA_IMAGENS = BASE / "dataset" / "originais"

PASTA_TRANSFORMACOES = BASE / "transformacoes"

PASTA_RESULTADOS = BASE / "resultados"

PASTA_TRANSFORMACOES.mkdir(
    parents=True,
    exist_ok=True
)

PASTA_RESULTADOS.mkdir(
    parents=True,
    exist_ok=True
)

ARQUIVO_CSV = (
    PASTA_RESULTADOS / "resultados_experimentos.csv"
)

FORMATOS = [".jpg", ".jpeg", ".png", ".bmp", ".webp"]


# ==========================================
# 2. TRANSFORMACOES
# ==========================================

def transformar_imagem(imagem):

    altura, largura = imagem.shape[:2]

    centro = (largura // 2, altura // 2)

    transformacoes = {}

    # ESCALA
    matriz = cv2.getRotationMatrix2D(
        centro, 0, 0.70
    )

    transformacoes["escala"] = cv2.warpAffine(
        imagem, matriz, (largura, altura),
        borderValue=(255, 255, 255)
    )

    # TRANSLAÇÃO
    matriz = np.float32([
        [1, 0, 30],
        [0, 1, 30]
    ])

    transformacoes["translacao"] = cv2.warpAffine(
        imagem, matriz, (largura, altura),
        borderValue=(255, 255, 255)
    )

    # ROTAÇÃO
    matriz = cv2.getRotationMatrix2D(
        centro, 30, 1.0
    )

    transformacoes["rotacao"] = cv2.warpAffine(
        imagem, matriz, (largura, altura),
        borderValue=(255, 255, 255)
    )

    # ESPELHAMENTO
    transformacoes["espelhamento"] = cv2.flip(
        imagem, 1
    )

    # CISALHAMENTO
    matriz = np.float32([
        [1, 0.25, 0],
        [0, 1, 0]
    ])

    transformacoes["cisalhamento"] = cv2.warpAffine(
        imagem, matriz, (largura, altura),
        borderValue=(255, 255, 255)
    )

    # BRILHO
    transformacoes["brilho"] = cv2.convertScaleAbs(
        imagem, alpha=1.0, beta=40
    )

    # CONTRASTE
    transformacoes["contraste"] = cv2.convertScaleAbs(
        imagem, alpha=1.5, beta=0
    )

    # TEXTURA: suavizacao
    transformacoes["textura"] = cv2.GaussianBlur(
        imagem, (9, 9), 0
    )

    return transformacoes


# ==========================================
# 3. SIMILARIDADE DE COSSENO
# ==========================================

def similaridade_cosseno(vetor1, vetor2):

    norma1 = np.linalg.norm(vetor1)
    norma2 = np.linalg.norm(vetor2)

    if norma1 == 0 or norma2 == 0:
        return 0.0

    resultado = np.dot(vetor1, vetor2) / (
        norma1 * norma2
    )

    return float(resultado)


# ==========================================
# 4. EXECUTAR EXPERIMENTOS
# ==========================================

def executar_experimentos():

    arquivos = sorted([
        arquivo
        for arquivo in PASTA_IMAGENS.iterdir()
        if arquivo.suffix.lower() in FORMATOS
    ])

    print("\n================================")
    print("EXPERIMENTOS COM DINOV2")
    print("================================")

    print("Imagens encontradas:", len(arquivos))

    if not arquivos:
        print("Nenhuma imagem encontrada!")
        return

    # Carregar modelo
    modelo = carregar_modelo()

    resultados = []

    erros = 0

    for indice, caminho in enumerate(arquivos, start=1):

        print(f"\n[{indice}/{len(arquivos)}] {caminho.name}")

        imagem = cv2.imread(str(caminho))

        if imagem is None:
            print("Erro ao carregar imagem.")
            erros += 1
            continue

        try:

            # Vetor da imagem original
            vetor_original = extrair_caracteristicas(
                modelo,
                caminho
            )

            # Gerar transformacoes
            transformacoes = transformar_imagem(imagem)

            for nome, imagem_transformada in transformacoes.items():

                pasta_destino = (
                    PASTA_TRANSFORMACOES / nome
                )

                pasta_destino.mkdir(
                    parents=True,
                    exist_ok=True
                )

                caminho_transformado = (
                    pasta_destino /
                    f"{caminho.stem}_{nome}.png"
                )

                cv2.imwrite(
                    str(caminho_transformado),
                    imagem_transformada
                )

                # Extrair vetor da transformacao
                vetor_transformado = extrair_caracteristicas(
                    modelo,
                    caminho_transformado
                )

                # Comparar com original
                similaridade = similaridade_cosseno(
                    vetor_original,
                    vetor_transformado
                )

                resultados.append({
                    "imagem": caminho.name,
                    "transformacao": nome,
                    "similaridade": similaridade
                })

                print(
                    f"  {nome}: "
                    f"{similaridade:.4f}"
                )

        except Exception as erro:

            print("Erro no experimento:", erro)
            erros += 1

    # ======================================
    # 5. SALVAR CSV
    # ======================================

    if resultados:

        with open(
            ARQUIVO_CSV,
            "w",
            newline="",
            encoding="utf-8-sig"
        ) as arquivo:

            escritor = csv.DictWriter(
                arquivo,
                fieldnames=[
                    "imagem",
                    "transformacao",
                    "similaridade"
                ]
            )

            escritor.writeheader()
            escritor.writerows(resultados)

    # ======================================
    # 6. RESUMO
    # ======================================

    print("\n================================")
    print("EXPERIMENTOS FINALIZADOS")
    print("================================")

    print("Imagens originais:", len(arquivos))
    print("Comparacoes realizadas:", len(resultados))
    print("Erros:", erros)

    print("Resultados salvos em:")
    print(ARQUIVO_CSV)


# ==========================================
# 7. EXECUCAO
# ==========================================

if __name__ == "__main__":
    executar_experimentos()
