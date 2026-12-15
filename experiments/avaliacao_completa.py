"""Avaliação reproduzível das representações PDI tradicional e DINOv2.

Uso (a partir da raiz):
  python experiments/avaliacao_completa.py --dataset data/sample_smoke --output resultados/avaliacao_unidade3
  python experiments/avaliacao_completa.py --dataset caminho/dataset --approaches traditional

O dataset deve conter subpastas por classe (uma pasta por objeto/categoria).
DINOv2 baixa os pesos do Hugging Face na primeira execução.
"""
from __future__ import annotations
import argparse, csv, json, platform, statistics, sys, time, tracemalloc
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import app  # noqa: F401 - garante KMP_DUPLICATE_LIB_OK no macOS antes de torch/opencv
import cv2
import numpy as np
from app.pdi import DinoV2Extractor, TraditionalExtractor, load_image_rgb, segment_object

EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}


def _stratified_sample(paths: list[Path], max_images: int) -> list[Path]:
    """Seleciona imagens distribuídas entre todas as subpastas de classe em round-robin."""
    if max_images <= 0 or len(paths) <= max_images:
        return paths
    groups: dict[str, list[Path]] = {}
    for p in paths:
        groups.setdefault(p.parent.name, []).append(p)
    selected: list[Path] = []
    idx = 0
    keys = sorted(groups)
    while len(selected) < max_images:
        added_any = False
        for k in keys:
            if idx < len(groups[k]):
                selected.append(groups[k][idx])
                added_any = True
                if len(selected) >= max_images:
                    break
        if not added_any:
            break
        idx += 1
    return selected

def transform(img: np.ndarray, kind: str, level: float) -> np.ndarray:
    h, w = img.shape[:2]; center = (w / 2, h / 2)
    if kind == "escala":
        m = cv2.getRotationMatrix2D(center, 0, level); return cv2.warpAffine(img, m, (w,h), borderValue=(255,255,255))
    if kind == "translacao":
        m = np.float32([[1,0,level*w],[0,1,level*h]]); return cv2.warpAffine(img,m,(w,h),borderValue=(255,255,255))
    if kind == "rotacao":
        m = cv2.getRotationMatrix2D(center, level, 1); return cv2.warpAffine(img,m,(w,h),borderValue=(255,255,255))
    if kind == "espelhamento": return cv2.flip(img, 1)
    if kind == "cisalhamento":
        m=np.float32([[1,level,0],[0,1,0]]); return cv2.warpAffine(img,m,(w,h),borderValue=(255,255,255))
    if kind == "brilho": return cv2.convertScaleAbs(img, alpha=1, beta=level)
    if kind == "contraste": return cv2.convertScaleAbs(img, alpha=level, beta=0)
    if kind == "textura_gaussiana":
        rng=np.random.default_rng(2026); noise=rng.normal(0,level,img.shape)
        return np.clip(img.astype(np.float32)+noise,0,255).astype(np.uint8)
    if kind == "textura_desfoque":
        k=int(level); k += (k%2==0); return cv2.GaussianBlur(img,(k,k),0)
    raise ValueError(kind)

TRANSFORMS = {
    "escala": [0.5,0.7,0.9,1.1,1.3],
    "translacao": [0.05,0.10,0.20,0.30],
    "rotacao": [15,30,45,90,180],
    "espelhamento": [1],
    "cisalhamento": [0.1,0.2,0.3,0.4],
    "brilho": [-60,-30,30,60],
    "contraste": [0.5,0.75,1.25,1.5],
    "textura_gaussiana": [5,10,20,30],
    "textura_desfoque": [3,5,9],
}

def load_extractors(names):
    result={}
    if "traditional" in names: result["traditional"]=TraditionalExtractor()
    if "deep" in names: result["deep"]=DinoV2Extractor()
    return result

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--dataset',type=Path,default=ROOT/'data/sample_smoke')
    ap.add_argument('--output',type=Path,default=ROOT/'resultados/avaliacao_unidade3')
    ap.add_argument('--approaches',nargs='+',choices=['traditional','deep'],default=['traditional','deep'])
    ap.add_argument('--max-images',type=int,default=0,help='0 = todas')
    ap.add_argument('--skip-transformations',action='store_true')
    args=ap.parse_args(); args.output.mkdir(parents=True,exist_ok=True)
    paths=[p for p in sorted(args.dataset.rglob('*')) if p.is_file() and p.suffix.lower() in EXTS]
    if args.max_images: paths=_stratified_sample(paths, args.max_images)
    if not paths: raise SystemExit(f'Nenhuma imagem encontrada em {args.dataset}')
    extractors=load_extractors(args.approaches); rows=[]; segmentation=[]; baseline={}
    tracemalloc.start(); started=time.perf_counter()
    for path in paths:
        rgb=load_image_rgb(path); label=path.parent.name
        for name,ext in extractors.items():
            t=time.perf_counter(); out=ext.extract(rgb,include_artifacts=(name=='traditional'))
            elapsed=(time.perf_counter()-t)*1000; baseline[(path,name)]=out.vector
            rows.append(dict(imagem=str(path.relative_to(args.dataset)),classe=label,abordagem=name,transformacao='original',intensidade=0,similaridade_cosseno=1.0,tempo_extracao_ms=round(elapsed,3),dimensao=out.dimension))
        seg=segment_object(rgb)
        # Medidas automáticas de plausibilidade; não substituem máscaras anotadas.
        segmentation.append(dict(imagem=str(path.relative_to(args.dataset)),metodo=seg.method_used,area_frontal_ratio=seg.foreground_ratio,bbox_largura=seg.bbox[2],bbox_altura=seg.bbox[3]))
        if not args.skip_transformations:
            for kind,levels in TRANSFORMS.items():
                for level in levels:
                    changed=transform(rgb,kind,level)
                    for name,ext in extractors.items():
                        t=time.perf_counter(); vec=ext.extract(changed).vector; elapsed=(time.perf_counter()-t)*1000
                        sim=float(np.dot(baseline[(path,name)],vec))
                        rows.append(dict(imagem=str(path.relative_to(args.dataset)),classe=label,abordagem=name,transformacao=kind,intensidade=level,similaridade_cosseno=round(sim,6),tempo_extracao_ms=round(elapsed,3),dimensao=len(vec)))
        print(f'Processada: {path.name}')
    elapsed_total=time.perf_counter()-started; current,peak=tracemalloc.get_traced_memory(); tracemalloc.stop()
    def write_csv(name,data):
        if data:
            with (args.output/name).open('w',newline='',encoding='utf-8-sig') as f:
                w=csv.DictWriter(f,fieldnames=list(data[0])); w.writeheader(); w.writerows(data)
    write_csv('similaridade_transformacoes.csv',rows); write_csv('diagnostico_segmentacao.csv',segmentation)
    summary=[]
    for approach in args.approaches:
        subset=[r for r in rows if r['abordagem']==approach and r['transformacao']!='original']
        groups={}
        for r in subset: groups.setdefault(r['transformacao'],[]).append(r['similaridade_cosseno'])
        for kind,vals in groups.items(): summary.append(dict(abordagem=approach,transformacao=kind,similaridade_media=round(statistics.mean(vals),6),similaridade_min=round(min(vals),6),similaridade_max=round(max(vals),6),amostras=len(vals)))
    write_csv('resumo_transformacoes.csv',summary)
    report={"dataset":str(args.dataset),"images":len(paths),"classes":len({p.parent.name for p in paths}),"approaches":args.approaches,"python":sys.version,"platform":platform.platform(),"opencv":cv2.__version__,"elapsed_seconds":round(elapsed_total,3),"images_per_second":round(len(paths)/elapsed_total,3) if elapsed_total else None,"python_memory_peak_mb":round(peak/1024/1024,2),"python_memory_current_mb":round(current/1024/1024,2),"note":"Memória medida por tracemalloc não inclui toda a memória nativa de PyTorch/OpenCV."}
    (args.output/'metadados_execucao.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(report,indent=2,ensure_ascii=False)); print(f'Resultados: {args.output}')
if __name__=='__main__': main()
