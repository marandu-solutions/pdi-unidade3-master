
import cv2
import numpy as np
import csv

from pathlib import Path

# ==========================================
# 1. CONFIGURACAO
# ==========================================

BASE = Path(__file__).resolve().parent

PASTA_IMAGENS = BASE / "dataset" / "originais"

PASTA_MASCARAS = BASE / "mascaras"

PASTA_RESULTADOS = BASE / "resultados"

ARQUIVO_CSV = PASTA_RESULTADOS / "caracteristicas_tradicionais.csv"

PASTA_RESULTADOS.mkdir(parents=True, exist_ok=True)


# ==========================================
# 2. CALCULAR ENTROPIA
# ==========================================

def calcular_entropia(imagem):

    histograma = cv2.calcHist(
        [imagem],
        [0],
        None,
        [256],
        [0, 256]
    )

    probabilidades = histograma / histograma.sum()

    probabilidades = probabilidades[
        probabilidades > 0
    ]

    entropia = -np.sum(
        probabilidades * np.log2(probabilidades)
    )

    return float(entropia)


# ==========================================
# 3. EXTRAIR CARACTERISTICAS
# ==========================================

def extrair_caracteristicas(imagem, mascara):

    # Encontrar contornos
    contornos, _ = cv2.findContours(
        mascara,
        cv2.RETR_EXTERNAL,
        cv2.CHAIN_APPROX_SIMPLE
    )

    if not contornos:
        return None

    # Selecionar maior contorno
    contorno = max(
        contornos,
        key=cv2.contourArea
    )

    # Forma
    area = cv2.contourArea(contorno)

    perimetro = cv2.arcLength(
        contorno,
        True
    )

    circularidade = 0

    if perimetro > 0:
        circularidade = (
            4 * np.pi * area / (perimetro ** 2)
        )

    # Retangulo delimitador
    x, y, largura, altura = cv2.boundingRect(
        contorno
    )

    proporcao = (
        largura / altura if altura > 0 else 0
    )

    # Solidez
    casco = cv2.convexHull(contorno)

    area_casco = cv2.contourArea(casco)

    solidez = (
        area / area_casco if area_casco > 0 else 0
    )

    # Regiao segmentada
    pixels = imagem[mascara > 0]

    if len(pixels) == 0:
        return None

    # Cores: OpenCV utiliza BGR
    media_azul = float(np.mean(pixels[:, 0]))
    media_verde = float(np.mean(pixels[:, 1]))
    media_vermelho = float(np.mean(pixels[:, 2]))

    # Textura
    cinza = cv2.cvtColor(
        imagem,
        cv2.COLOR_BGR2GRAY
    )

    pixels_cinza = cinza[mascara > 0]

    media_textura = float(np.mean(pixels_cinza))

    desvio_textura = float(
        np.std(pixels_cinza)
    )

    histograma = cv2.calcHist(
        [cinza],
        [0],
        mascara,
        [256],
        [0, 256]
    )

    probabilidades = histograma / histograma.sum()
    probabilidades = probabilidades[probabilidades > 0]

    entropia = float(
        -np.sum(probabilidades * np.log2(probabilidades))
    )

    return {
        "area": float(area),
        "perimetro": float(perimetro),
        "circularidade": float(circularidade),
        "largura": int(largura),
        "altura": int(altura),
        "proporcao": float(proporcao),
        "solidez": float(solidez),
        "media_vermelho": media_vermelho,
        "media_verde": media_verde,
        "media_azul": media_azul,
        "media_textura": media_textura,
        "desvio_textura": desvio_textura,
        "entropia": entropia
    }


# ==========================================
# 4. PROCESSAR TODAS AS IMAGENS
# ==========================================

def processar():

    arquivos = sorted(
        PASTA_IMAGENS.glob("*")
    )

    dados = []

    erros = 0

    print("\n================================")
    print("EXTRACAO DE CARACTERISTICAS")
    print("================================")

    for caminho in arquivos:

        if caminho.suffix.lower() not in [
            ".png", ".jpg", ".jpeg", ".bmp", ".webp"
        ]:
            continue

        imagem = cv2.imread(str(caminho))

        caminho_mascara = (
            PASTA_MASCARAS /
            f"{caminho.stem}_mascara.png"
        )

        mascara = cv2.imread(
            str(caminho_mascara),
            cv2.IMREAD_GRAYSCALE
        )

        if imagem is None or mascara is None:
            print("[ERRO]", caminho.name)
            erros += 1
            continue

        caracteristicas = extrair_caracteristicas(
            imagem,
            mascara
        )

        if caracteristicas is None:
            print("[SEM REGIAO]", caminho.name)
            erros += 1
            continue

        registro = {
            "imagem": caminho.name,
            **caracteristicas
        }

        dados.append(registro)

        print("[OK]", caminho.name)

    # ======================================
    # 5. SALVAR RESULTADOS EM CSV
    # ======================================

    if dados:

        with open(
            ARQUIVO_CSV,
            "w",
            newline="",
            encoding="utf-8-sig"
        ) as arquivo:

            escritor = csv.DictWriter(
                arquivo,
                fieldnames=dados[0].keys()
            )

            escritor.writeheader()
            escritor.writerows(dados)

    print("\n================================")
    print("RESULTADO FINAL")
    print("================================")

    print("Imagens analisadas:", len(dados))
    print("Erros:", erros)
    print("Arquivo CSV:", ARQUIVO_CSV)


# ==========================================
# 6. EXECUCAO
# ==========================================

if __name__ == "__main__":
    processar()
