
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt

# Caminhos
PASTA = Path(__file__).resolve().parent
ARQUIVO = PASTA / "resultados" / "resultados_experimentos.csv"

PASTA_RESULTADOS = PASTA / "resultados"
PASTA_RESULTADOS.mkdir(exist_ok=True)

# Ler resultados
df = pd.read_csv(ARQUIVO)

# Calcular estatísticas por transformação
resumo = (
    df.groupby("transformacao")["similaridade"]
    .agg(["count", "mean", "std", "min", "max"])
    .reset_index()
)

resumo = resumo.sort_values("mean", ascending=False)

# Salvar tabela
resumo.to_csv(
    PASTA_RESULTADOS / "resumo_similaridade.csv",
    index=False,
    encoding="utf-8-sig"
)

# Criar gráfico
plt.figure(figsize=(11, 6))

plt.bar(
    resumo["transformacao"],
    resumo["mean"]
)

plt.title("Similaridade média do DINOv2 por transformação")
plt.xlabel("Transformação aplicada")
plt.ylabel("Similaridade média")
plt.ylim(0, 1.05)

plt.xticks(rotation=35, ha="right")
plt.grid(axis="y", linestyle="--", alpha=0.4)

plt.tight_layout()

# Salvar gráfico
plt.savefig(
    PASTA_RESULTADOS / "grafico_similaridade_transformacoes.png",
    dpi=300
)

plt.show()

print("\nRESUMO DOS EXPERIMENTOS")
print(resumo.to_string(index=False))

print("\nArquivos salvos em:", PASTA_RESULTADOS)
