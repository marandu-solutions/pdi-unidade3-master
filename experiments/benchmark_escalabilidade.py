"""Microbenchmark de escalabilidade do FAISS com dimensões reais do projeto.

Executar: python experiments/benchmark_escalabilidade.py --sizes 20 100 500 1000 5000 --repeats 7
Mede separadamente construção do índice e latência de busca, sem incluir extração PDI.
"""
from __future__ import annotations
import argparse, csv, os, platform, statistics, time
from pathlib import Path
import numpy as np
import faiss

def quantile_iqr(values):
    q1,q3=np.percentile(values,[25,75]); return float(q1),float(q3-q1)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--sizes',nargs='+',type=int,default=[20,100,500,1000,5000]); p.add_argument('--repeats',type=int,default=7); p.add_argument('--output',type=Path,default=Path('resultados/benchmark_escalabilidade.csv')); a=p.parse_args()
    a.output.parent.mkdir(parents=True,exist_ok=True); rows=[]; rng=np.random.default_rng(42)
    for dim,approach in [(34,'traditional'),(384,'deep')]:
        for n in a.sizes:
            vectors=rng.normal(size=(n,dim)).astype('float32'); faiss.normalize_L2(vectors); q=vectors[0:1].copy()
            build=[]; search=[]
            for _ in range(a.repeats):
                t=time.perf_counter(); idx=faiss.IndexFlatIP(dim); idx.add(vectors); build.append((time.perf_counter()-t)*1000)
                t=time.perf_counter(); idx.search(q,min(10,n)); search.append((time.perf_counter()-t)*1000)
            build_med,build_iqr=quantile_iqr(build); search_med,search_iqr=quantile_iqr(search)
            rows.append(dict(abordagem=approach,dimensao=dim,quantidade_imagens=n,repeticoes=a.repeats,construcao_mediana_ms=round(build_med,4),construcao_iqr_ms=round(build_iqr,4),busca_top10_mediana_ms=round(search_med,4),busca_top10_iqr_ms=round(search_iqr,4),memoria_vetores_mb=round(vectors.nbytes/1024/1024,4),faiss=faiss.__version__,plataforma=platform.platform()))
            print(rows[-1])
    with a.output.open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f'CSV salvo em {a.output}')
if __name__=='__main__': main()
