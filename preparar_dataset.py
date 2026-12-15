from pathlib import Path
import zipfile

arquivo = Path(__file__).with_name("dataset_imagens.zip")
raiz = Path(__file__).resolve().parent

if not arquivo.exists():
    raise FileNotFoundError("Não encontrei dataset_imagens.zip na pasta do projeto.")

with zipfile.ZipFile(arquivo, "r") as z:
    z.extractall(raiz)

print("Imagens extraídas com sucesso. A estrutura original do projeto foi restaurada.")
