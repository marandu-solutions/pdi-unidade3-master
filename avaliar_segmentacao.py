
from pathlib import Path
import cv2
import pandas as pd

BASE = Path(__file__).resolve().parent

PASTA_REFERENCIAS = BASE / "dataset" / "referencias"
PASTA_AUTOMATICAS = BASE / "mascaras"
PASTA_RESULTADOS = BASE / "resultados"

resultados = []

for referencia in sorted(PASTA_REFERENCIAS.glob("*_mascara.png")):

    automatica = PASTA_AUTOMATICAS / referencia.name

    if not automatica.exists():
        print("Máscara automática não encontrada:", referencia.name)
        continue

    ref = cv2.imread(str(referencia), cv2.IMREAD_GRAYSCALE)
    auto = cv2.imread(str(automatica), cv2.IMREAD_GRAYSCALE)

    if ref is None or auto is None:
        print("Erro ao abrir:", referencia.name)
        continue

    # Ajustar tamanho usando interpolação para máscaras
    if ref.shape != auto.shape:
        ref = cv2.resize(
            ref,
            (auto.shape[1], auto.shape[0]),
            interpolation=cv2.INTER_NEAREST
        )

    ref = ref > 127
    auto = auto > 127

    intersecao = (ref & auto).sum()
    uniao = (ref | auto).sum()

    soma = ref.sum() + auto.sum()

    iou = intersecao / uniao if uniao > 0 else 1
    dice = (2 * intersecao) / soma if soma > 0 else 1

    resultados.append({
        "imagem": referencia.name,
        "IoU": iou,
        "Dice": dice
    })

    print(
        f"{referencia.name} | "
        f"IoU: {iou:.4f} | Dice: {dice:.4f}"
    )

if resultados:
    df = pd.DataFrame(resultados)

    arquivo = PASTA_RESULTADOS / "avaliacao_segmentacao.csv"
    df.to_csv(arquivo, index=False, encoding="utf-8-sig")

    print("\nMÉDIA DA AVALIAÇÃO")
    print("Imagens avaliadas:", len(df))
    print("IoU médio:", round(df["IoU"].mean(), 4))
    print("Dice médio:", round(df["Dice"].mean(), 4))

    print("\nArquivo salvo em:", arquivo)
else:
    print("Nenhuma imagem pôde ser avaliada.")
