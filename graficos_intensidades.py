
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt

# Caminhos
BASE = Path(__file__).resolve().parent
PASTA = BASE / "resultados"

ARQUIVO = PASTA / "experimentos_intensidade.csv"
PASTA_GRAFICOS = PASTA / "graficos_intensidades"

PASTA_GRAFICOS.mkdir(parents=True, exist_ok=True)

# Ler resultados
df = pd.read_csv(ARQUIVO, encoding="utf-8-sig")

# Transformações disponíveis
transformacoes = sorted(df["transformacao"].unique())

print("Gerando gráficos de intensidade...")

for transformacao in transformacoes:

    dados = df[df["transformacao"] == transformacao].copy()

    resumo = (
        dados.groupby("intensidade")[
            [
                "similaridade_tradicional",
                "similaridade_dinov2"
            ]
        ]
        .mean()
        .reset_index()
        .sort_values("intensidade")
    )

    plt.figure(figsize=(10, 6))

    plt.plot(
        resumo["intensidade"],
        resumo["similaridade_tradicional"],
        marker="o",
        label="Método tradicional"
    )

    plt.plot(
        resumo["intensidade"],
        resumo["similaridade_dinov2"],
        marker="o",
        label="DINOv2"
    )

    plt.title(
        f"Similaridade por intensidade - {transformacao}"
    )

    plt.xlabel("Intensidade da transformação")
    plt.ylabel("Similaridade média")

    plt.ylim(-0.05, 1.05)
    plt.legend()
    plt.grid(True, alpha=0.3)

    plt.tight_layout()

    saida = (
        PASTA_GRAFICOS /
        f"grafico_{transformacao}.png"
    )

    plt.savefig(saida, dpi=300)
    plt.close()

    print("Gráfico salvo:", saida.name)

print("\n===================================")
print("TODOS OS GRAFICOS FORAM GERADOS!")
print("===================================")
print("Pasta:", PASTA_GRAFICOS)
