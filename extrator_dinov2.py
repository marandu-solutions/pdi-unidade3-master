
import cv2
import torch
import numpy as np
import csv

from PIL import Image
from pathlib import Path

# ==========================================
# 1. CONFIGURACAO
# ==========================================

BASE = Path(__file__).resolve().parent

PASTA_IMAGENS = BASE / "dataset" / "originais"

PASTA_RESULTADOS = BASE / "resultados" / "dinov2"

PASTA_RESULTADOS.mkdir(parents=True, exist_ok=True)

ARQUIVO_CSV = PASTA_RESULTADOS / "caracteristicas_dinov2.csv"

ARQUIVO_NPY = PASTA_RESULTADOS / "embeddings.npy"

FORMATOS = [".jpg", ".jpeg", ".png", ".bmp", ".webp"]


# ==========================================
# 2. CONFIGURAR DISPOSITIVO
# ==========================================

DISPOSITIVO = (
    "cuda" if torch.cuda.is_available() else "cpu"
)

print("Dispositivo utilizado:", DISPOSITIVO)


# ==========================================
# 3. CARREGAR MODELO DINOV2
# ==========================================

def carregar_modelo():

    print("\nCarregando modelo DINOv2...")

    modelo = torch.hub.load(
        "facebookresearch/dinov2",
        "dinov2_vits14"
    )

    modelo = modelo.to(DISPOSITIVO)

    modelo.eval()

    print("Modelo carregado com sucesso!")

    return modelo


# ==========================================
# 4. PREPARAR IMAGEM
# ==========================================

def preparar_imagem(caminho):

    imagem = Image.open(caminho).convert("RGB")

    imagem = imagem.resize(
        (518, 518),
        Image.Resampling.BICUBIC
    )

    imagem = np.array(imagem).astype(np.float32) / 255.0

    # Normalizacao ImageNet
    media = np.array(
        [0.485, 0.456, 0.406],
        dtype=np.float32
    )

    desvio = np.array(
        [0.229, 0.224, 0.225],
        dtype=np.float32
    )

    imagem = (imagem - media) / desvio

    # HWC para CHW
    imagem = np.transpose(imagem, (2, 0, 1))

    tensor = torch.from_numpy(imagem).unsqueeze(0)

    return tensor.to(DISPOSITIVO)


# ==========================================
# 5. EXTRAIR CARACTERISTICAS
# ==========================================

def extrair_caracteristicas(modelo, caminho):

    tensor = preparar_imagem(caminho)

    with torch.inference_mode():

        saida = modelo.forward_features(tensor)

        vetor = saida["x_norm_clstoken"]

    vetor = vetor.squeeze(0).cpu().numpy()

    return vetor


# ==========================================
# 6. PROCESSAR TODAS AS IMAGENS
# ==========================================

def processar():

    arquivos = sorted([
        arquivo
        for arquivo in PASTA_IMAGENS.iterdir()
        if arquivo.suffix.lower() in FORMATOS
    ])

    print("\n================================")
    print("EXTRACAO DE CARACTERISTICAS")
    print("DINOV2")
    print("================================")

    print("Imagens encontradas:", len(arquivos))

    if not arquivos:
        print("Nenhuma imagem encontrada!")
        return

    modelo = carregar_modelo()

    nomes = []
    embeddings = []

    erros = 0

    for indice, caminho in enumerate(arquivos, start=1):

        try:

            vetor = extrair_caracteristicas(
                modelo,
                caminho
            )

            nomes.append(caminho.name)

            embeddings.append(vetor)

            print(
                f"[{indice}/{len(arquivos)}] "
                f"Processada: {caminho.name}"
            )

        except Exception as erro:

            print("Erro:", caminho.name, erro)

            erros += 1

    # ======================================
    # 7. SALVAR VETORES
    # ======================================

    if not embeddings:
        print("Nenhum vetor foi gerado.")
        return

    matriz = np.array(embeddings, dtype=np.float32)

    np.save(ARQUIVO_NPY, matriz)

    # ======================================
    # 8. SALVAR CSV
    # ======================================

    with open(
        ARQUIVO_CSV,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as arquivo:

        escritor = csv.writer(arquivo)

        colunas = [
            f"caracteristica_{i}"
            for i in range(matriz.shape[1])
        ]

        escritor.writerow(["imagem"] + colunas)

        for nome, vetor in zip(nomes, matriz):

            escritor.writerow(
                [nome] + vetor.tolist()
            )

    # ======================================
    # 9. RESULTADO
    # ======================================

    print("\n================================")
    print("DINOV2 FINALIZADO")
    print("================================")

    print("Imagens processadas:", len(nomes))
    print("Erros:", erros)
    print("Dimensoes por imagem:", matriz.shape[1])
    print("Formato da matriz:", matriz.shape)

    print("CSV:", ARQUIVO_CSV)
    print("NPY:", ARQUIVO_NPY)


# ==========================================
# 10. EXECUCAO
# ==========================================

if __name__ == "__main__":

    processar()
