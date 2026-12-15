
import cv2
import numpy as np
from pathlib import Path

# ==========================================
# 1. CONFIGURACAO
# ==========================================

BASE = Path(__file__).resolve().parent

PASTA_IMAGENS = BASE / "dataset" / "originais"
PASTA_MASCARAS = BASE / "mascaras"
PASTA_RESULTADOS = BASE / "resultados" / "segmentadas"

PASTA_MASCARAS.mkdir(parents=True, exist_ok=True)
PASTA_RESULTADOS.mkdir(parents=True, exist_ok=True)

FORMATOS = [".png", ".jpg", ".jpeg", ".bmp", ".webp"]


# ==========================================
# 2. CARREGAR IMAGEM
# ==========================================

def carregar_imagem(caminho):

    dados = np.fromfile(str(caminho), dtype=np.uint8)

    return cv2.imdecode(dados, cv2.IMREAD_COLOR)


# ==========================================
# 3. SEGMENTACAO POR COR
# ==========================================

def segmentar(imagem):

    hsv = cv2.cvtColor(imagem, cv2.COLOR_BGR2HSV)

    # Identificar tons verdes
    inferior = np.array([20, 25, 20])
    superior = np.array([100, 255, 255])

    mascara = cv2.inRange(
        hsv,
        inferior,
        superior
    )

    # Remover pequenos ruidos
    kernel = np.ones((5, 5), np.uint8)

    mascara = cv2.morphologyEx(
        mascara,
        cv2.MORPH_OPEN,
        kernel
    )

    # Fechar pequenos buracos
    mascara = cv2.morphologyEx(
        mascara,
        cv2.MORPH_CLOSE,
        kernel
    )

    return mascara


# ==========================================
# 4. EXTRAIR REGIAO SEGMENTADA
# ==========================================

def extrair_folha(imagem, mascara):

    fundo = np.full_like(imagem, 255)

    resultado = np.where(
        mascara[:, :, None] > 0,
        imagem,
        fundo
    )

    return resultado


# ==========================================
# 5. PROCESSAR IMAGENS
# ==========================================

def processar():

    arquivos = sorted([
        arquivo for arquivo in PASTA_IMAGENS.iterdir()
        if arquivo.suffix.lower() in FORMATOS
    ])

    print("\n================================")
    print("SEGMENTACAO DE FOLHAS E PLANTAS")
    print("================================")

    print("Imagens encontradas:", len(arquivos))

    sucessos = 0
    erros = 0

    for caminho in arquivos:

        imagem = carregar_imagem(caminho)

        if imagem is None:
            print("Erro ao carregar:", caminho.name)
            erros += 1
            continue

        mascara = segmentar(imagem)

        resultado = extrair_folha(
            imagem,
            mascara
        )

        nome = caminho.stem

        cv2.imwrite(
            str(PASTA_MASCARAS / f"{nome}_mascara.png"),
            mascara
        )

        cv2.imwrite(
            str(PASTA_RESULTADOS / f"{nome}_segmentada.png"),
            resultado
        )

        sucessos += 1

        print(f"[OK] {caminho.name}")

    print("\n================================")
    print("RESULTADO FINAL")
    print("================================")

    print("Processadas:", sucessos)
    print("Erros:", erros)
    print("Total:", len(arquivos))

    print("\nMascaras salvas em:", PASTA_MASCARAS)
    print("Imagens salvas em:", PASTA_RESULTADOS)


# ==========================================
# 6. EXECUCAO
# ==========================================

if __name__ == "__main__":
    processar()
