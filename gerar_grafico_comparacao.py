
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

BASE = Path(__file__).resolve().parent
PASTA = BASE / "resultados"
ARQUIVO = PASTA / "resumo_comparacao_metodos.csv"

# Ler CSV usando vírgula como separador
df = pd.read_csv(ARQUIVO, sep=",", encoding="utf-8-sig")

# Limpar nomes das colunas
df.columns = [
    coluna.strip().lower().replace("\ufeff", "")
    for coluna in df.columns
]

print("Colunas encontradas:", df.columns.tolist())

# Conferir os dados necessários
colunas = [
    "transformacao",
    "similaridade_tradicional",
    "similaridade_dinov2"
]

for coluna in colunas:
    if coluna not in df.columns:
        raise ValueError(f"Coluna não encontrada: {coluna}")

# Organizar os dados
df = df.sort_values("transformacao")

x = np.arange(len(df))
largura = 0.35

# Criar gráfico
plt.figure(figsize=(12, 7))

plt.bar(
    x - largura / 2,
    df["similaridade_tradicional"],
    largura,
    label="Método tradicional"
)

plt.bar(
    x + largura / 2,
    df["similaridade_dinov2"],
    largura,
    label="DINOv2"
)

plt.title("Comparação entre Método Tradicional e DINOv2")
plt.xlabel("Transformações")
plt.ylabel("Similaridade média")

plt.xticks(x, df["transformacao"], rotation=30, ha="right")
plt.ylim(0, 1.08)

plt.legend()
plt.grid(axis="y", alpha=0.3)
plt.tight_layout()

# Salvar gráfico
saida = PASTA / "grafico_comparacao_tradicional_dinov2.png"

plt.savefig(saida, dpi=300)
plt.show()

print("\nGRÁFICO GERADO COM SUCESSO!")
print("Arquivo:", saida)
