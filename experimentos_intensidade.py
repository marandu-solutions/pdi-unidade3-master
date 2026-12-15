
import cv2
import numpy as np
import pandas as pd

from pathlib import Path
from caracteristicas import extrair_caracteristicas
from extrator_dinov2 import (
    carregar_modelo,
    extrair_caracteristicas as extrair_dino
)

# ==========================================
# 1. CONFIGURACAO
# ==========================================

BASE = Path(__file__).resolve().parent

PASTA_IMAGENS = BASE / "dataset" / "originais"
PASTA_MASCARAS = BASE / "mascaras"
PASTA_RESULTADOS = BASE / "resultados"
PASTA_TEMP = BASE / "transformacoes" / "intensidades"

PASTA_RESULTADOS.mkdir(parents=True, exist_ok=True)
PASTA_TEMP.mkdir(parents=True, exist_ok=True)

ARQUIVO_SAIDA = PASTA_RESULTADOS / "experimentos_intensidade.csv"

# Primeiro teste com 20 imagens.
# Depois podemos alterar para 160.
MAX_IMAGENS = 40

FORMATOS = [".jpg", ".jpeg", ".png", ".bmp", ".webp"]

NOMES_CARACTERISTICAS = [
    "area", "perimetro", "circularidade",
    "largura", "altura", "proporcao", "solidez",
    "media_vermelho", "media_verde", "media_azul",
    "media_textura", "desvio_textura", "entropia"
]


# ==========================================
# 2. FUNCOES AUXILIARES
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


def transformar(imagem, mascara, tipo, intensidade):

    altura, largura = imagem.shape[:2]
    centro = (largura // 2, altura // 2)

    # Transformacoes geometricas
    if tipo == "escala":

        matriz = cv2.getRotationMatrix2D(
            centro, 0, intensidade
        )

        imagem_t = cv2.warpAffine(
            imagem, matriz, (largura, altura),
            borderValue=(255, 255, 255)
        )

        mascara_t = cv2.warpAffine(
            mascara, matriz, (largura, altura),
            flags=cv2.INTER_NEAREST,
            borderValue=0
        )

    elif tipo == "translacao":

        matriz = np.float32([
            [1, 0, intensidade],
            [0, 1, intensidade]
        ])

        imagem_t = cv2.warpAffine(
            imagem, matriz, (largura, altura),
            borderValue=(255, 255, 255)
        )

        mascara_t = cv2.warpAffine(
            mascara, matriz, (largura, altura),
            flags=cv2.INTER_NEAREST,
            borderValue=0
        )

    elif tipo == "rotacao":

        matriz = cv2.getRotationMatrix2D(
            centro, intensidade, 1.0
        )

        imagem_t = cv2.warpAffine(
            imagem, matriz, (largura, altura),
            borderValue=(255, 255, 255)
        )

        mascara_t = cv2.warpAffine(
            mascara, matriz, (largura, altura),
            flags=cv2.INTER_NEAREST,
            borderValue=0
        )

    elif tipo == "cisalhamento":

        matriz = np.float32([
            [1, intensidade, 0],
            [0, 1, 0]
        ])

        imagem_t = cv2.warpAffine(
            imagem, matriz, (largura, altura),
            borderValue=(255, 255, 255)
        )

        mascara_t = cv2.warpAffine(
            mascara, matriz, (largura, altura),
            flags=cv2.INTER_NEAREST,
            borderValue=0
        )

    # Transformacoes fotometricas
    elif tipo == "brilho":

        imagem_t = cv2.convertScaleAbs(
            imagem, alpha=1.0, beta=intensidade
        )
        mascara_t = mascara.copy()

    elif tipo == "contraste":

        imagem_t = cv2.convertScaleAbs(
            imagem, alpha=intensidade, beta=0
        )
        mascara_t = mascara.copy()

    elif tipo == "textura":

        imagem_t = cv2.GaussianBlur(
            imagem, (intensidade, intensidade), 0
        )
        mascara_t = mascara.copy()

    else:
        raise ValueError(f"Transformacao desconhecida: {tipo}")

    mascara_t = np.where(
        mascara_t > 127, 255, 0
    ).astype(np.uint8)

    return imagem_t, mascara_t


# ==========================================
# 3. INTENSIDADES DOS EXPERIMENTOS
# ==========================================

EXPERIMENTOS = {
    "rotacao": [5, 10, 15, 30, 45, 60],
    "escala": [0.9, 0.8, 0.7, 0.5],
    "translacao": [10, 20, 30, 50, 70],
    "brilho": [10, 20, 40, 60, 80],
    "contraste": [1.1, 1.2, 1.5, 1.8, 2.0],
    "cisalhamento": [0.1, 0.2, 0.3, 0.4, 0.5],
    "textura": [3, 5, 7, 9, 11]
}


# ==========================================
# 4. EXECUTAR EXPERIMENTOS
# ==========================================

def executar():

    arquivos = sorted([
        p for p in PASTA_IMAGENS.iterdir()
        if p.suffix.lower() in FORMATOS
    ])

    arquivos = arquivos[:MAX_IMAGENS]

    print("\n===================================")
    print("EXPERIMENTOS COM DIFERENTES INTENSIDADES")
    print("===================================")
    print("Imagens selecionadas:", len(arquivos))

    if not arquivos:
        print("Nenhuma imagem encontrada.")
        return

    # Carregar imagens, mascaras e descritores originais
    imagens_validas = []
    vetores_originais = []

    for caminho in arquivos:

        imagem = cv2.imread(str(caminho))

        caminho_mascara = (
            PASTA_MASCARAS / f"{caminho.stem}_mascara.png"
        )

        mascara = cv2.imread(
            str(caminho_mascara),
            cv2.IMREAD_GRAYSCALE
        )

        if imagem is None or mascara is None:
            print("[IGNORADA]", caminho.name)
            continue

        if mascara.shape != imagem.shape[:2]:
            mascara = cv2.resize(
                mascara,
                (imagem.shape[1], imagem.shape[0]),
                interpolation=cv2.INTER_NEAREST
            )

        mascara = np.where(
            mascara > 127, 255, 0
        ).astype(np.uint8)

        caracteristicas = extrair_caracteristicas(
            imagem, mascara
        )

        if caracteristicas is None:
            print("[MASCARA VAZIA]", caminho.name)
            continue

        vetor = np.array(
            [caracteristicas[n] for n in NOMES_CARACTERISTICAS],
            dtype=np.float64
        )

        imagens_validas.append(
            (caminho, imagem, mascara, vetor)
        )

        vetores_originais.append(vetor)

    if not imagens_validas:
        print("Nenhuma imagem valida.")
        return

    # Padronizar caracteristicas tradicionais
    matriz = np.vstack(vetores_originais)

    medias = matriz.mean(axis=0)
    desvios = matriz.std(axis=0)
    desvios[desvios == 0] = 1

    # Carregar DINOv2
    print("\nCarregando DINOv2...")
    modelo = carregar_modelo()

    resultados = []
    erros = 0
    total = len(imagens_validas)

    # Processar imagens
    for indice, (caminho, imagem, mascara, vetor_original) in enumerate(
        imagens_validas, start=1
    ):

        print(f"\nImagem {indice}/{total}: {caminho.name}")

        try:

            dino_original = converter_vetor(
                extrair_dino(modelo, caminho)
            )

            original_padronizado = (
                vetor_original - medias
            ) / desvios

            for tipo, intensidades in EXPERIMENTOS.items():

                for intensidade in intensidades:

                    try:

                        imagem_t, mascara_t = transformar(
                            imagem,
                            mascara,
                            tipo,
                            intensidade
                        )

                        caracteristicas_t = extrair_caracteristicas(
                            imagem_t, mascara_t
                        )

                        if caracteristicas_t is None:
                            print(
                                "[SEM REGIAO]",
                                tipo,
                                intensidade
                            )
                            continue

                        vetor_t = np.array(
                            [
                                caracteristicas_t[n]
                                for n in NOMES_CARACTERISTICAS
                            ],
                            dtype=np.float64
                        )

                        transformado_padronizado = (
                            vetor_t - medias
                        ) / desvios

                        sim_tradicional = similaridade_cosseno(
                            original_padronizado,
                            transformado_padronizado
                        )

                        # Salvar imagem temporaria
                        pasta = PASTA_TEMP / tipo
                        pasta.mkdir(parents=True, exist_ok=True)

                        nome_temp = (
                            f"{caminho.stem}_{tipo}_{intensidade}.png"
                        )

                        caminho_temp = pasta / nome_temp

                        cv2.imwrite(
                            str(caminho_temp), imagem_t
                        )

                        # Extrair DINOv2
                        dino_transformado = converter_vetor(
                            extrair_dino(modelo, caminho_temp)
                        )

                        sim_dino = similaridade_cosseno(
                            dino_original,
                            dino_transformado
                        )

                        resultados.append({
                            "imagem": caminho.name,
                            "transformacao": tipo,
                            "intensidade": intensidade,
                            "similaridade_tradicional": sim_tradicional,
                            "similaridade_dinov2": sim_dino
                        })

                        print(
                            f"  {tipo} {intensidade}: "
                            f"Tradicional={sim_tradicional:.4f} | "
                            f"DINOv2={sim_dino:.4f}"
                        )

                    except Exception as erro:
                        print(
                            "[ERRO NA TRANSFORMACAO]",
                            tipo, intensidade, erro
                        )
                        erros += 1

        except Exception as erro:
            print("[ERRO NA IMAGEM]", caminho.name, erro)
            erros += 1

    # ======================================
    # 5. SALVAR RESULTADOS
    # ======================================

    if not resultados:
        print("\nNenhum resultado foi gerado.")
        return

    df = pd.DataFrame(resultados)

    df.to_csv(
        ARQUIVO_SAIDA,
        index=False,
        encoding="utf-8-sig"
    )

    resumo = (
        df.groupby(["transformacao", "intensidade"])[
            [
                "similaridade_tradicional",
                "similaridade_dinov2"
            ]
        ]
        .mean()
        .reset_index()
    )

    resumo.to_csv(
        PASTA_RESULTADOS / "resumo_intensidades.csv",
        index=False,
        encoding="utf-8-sig"
    )

    print("\n===================================")
    print("EXPERIMENTOS FINALIZADOS")
    print("===================================")

    print("Comparacoes realizadas:", len(df))
    print("Erros:", erros)

    print("\nResumo dos resultados:")
    print(resumo.to_string(index=False))

    print("\nArquivos salvos:")
    print(ARQUIVO_SAIDA)
    print(PASTA_RESULTADOS / "resumo_intensidades.csv")


if __name__ == "__main__":
    executar()
