
from pathlib import Path
import cv2
import numpy as np

BASE = Path(__file__).resolve().parent
ORIGINAIS = BASE / "dataset" / "originais"
REFERENCIAS = BASE / "dataset" / "referencias"

REFERENCIAS.mkdir(parents=True, exist_ok=True)

imagens = sorted([
    p for p in ORIGINAIS.iterdir()
    if p.suffix.lower() in [".jpg", ".jpeg", ".png", ".bmp", ".webp"]
])

print("Imagens encontradas:", len(imagens))

for arquivo in imagens[:10]:
    imagem = cv2.imread(str(arquivo))

    if imagem is None:
        print("Não foi possível abrir:", arquivo.name)
        continue

    escala = min(800 / imagem.shape[1], 600 / imagem.shape[0], 1)
    largura = int(imagem.shape[1] * escala)
    altura = int(imagem.shape[0] * escala)

    visualizacao = cv2.resize(imagem, (largura, altura))

    mascara = np.zeros((altura, largura), dtype=np.uint8)

    pontos = []

    def desenhar(evento, x, y, flags, parametro):
        if evento == cv2.EVENT_LBUTTONDOWN:
            pontos.append((x, y))
            if len(pontos) > 1:
                cv2.line(mascara, pontos[-2], pontos[-1], 255, 2)

    janela = "Contorne a folha - ENTER para finalizar"
    cv2.namedWindow(janela)
    cv2.setMouseCallback(janela, desenhar)

    while True:
        exibicao = visualizacao.copy()

        if len(pontos) > 1:
            cv2.polylines(
                exibicao,
                [np.array(pontos, dtype=np.int32)],
                False,
                (0, 0, 255),
                2
            )

        cv2.imshow(janela, exibicao)
        tecla = cv2.waitKey(20) & 0xFF

        if tecla == 13 and len(pontos) >= 3:
            break

    cv2.fillPoly(
        mascara,
        [np.array(pontos, dtype=np.int32)],
        255
    )

    destino = REFERENCIAS / f"{arquivo.stem}_mascara.png"
    cv2.imwrite(str(destino), mascara)

    cv2.destroyAllWindows()
    print("Referência salva:", destino.name)

cv2.destroyAllWindows()
print("Processo finalizado!")
