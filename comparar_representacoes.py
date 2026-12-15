
from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parent
PASTA = BASE / "resultados"

tradicional = pd.read_csv(
    PASTA / "caracteristicas_tradicionais.csv"
)

dinov2 = pd.read_csv(
    PASTA / "resultados_experimentos.csv"
)

print("\n===== CARACTERÍSTICAS TRADICIONAIS =====")
print("Quantidade de registros:", len(tradicional))
print("Colunas:")
print(list(tradicional.columns))

print("\n===== RESULTADOS DINOv2 =====")
print("Quantidade de registros:", len(dinov2))
print("Colunas:")
print(list(dinov2.columns))

print("\n===== COMPARAÇÃO INICIAL =====")

resumo = (
    dinov2.groupby("transformacao")["similaridade"]
    .agg(["mean", "min", "max"])
    .reset_index()
)

resumo.columns = [
    "transformacao",
    "media_similaridade",
    "menor_similaridade",
    "maior_similaridade"
]

arquivo = PASTA / "comparacao_inicial_dinov2.csv"
resumo.to_csv(arquivo, index=False, encoding="utf-8-sig")

print(resumo.to_string(index=False))
print("\nArquivo salvo em:", arquivo)
