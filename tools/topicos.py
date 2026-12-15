"""Títulos numerados por tópico para Reels gravado ("5 coisas sobre X"): um cartão fixo no topo enquanto
o professor fala de cada item (número grande + título + subtítulo + selo), com entrada e saída suaves.

topicos.json (na pasta do vídeo; tempos do vídeo EDITADO, em segundos):
  {"total": 5, "cor": "FFD400",
   "topicos": [{"ini": 2.1, "fim": 25.3, "numero": 1, "titulo": "HyperFrames",
                "sub": "HTML vira vídeo", "selo": "grátis e open source"}, ...]}
  total/cor são opcionais (total mostra "1 de 5" no selo). "numero" padrão = posição na lista.

Uso (sempre com .venv\\Scripts\\python.exe, a partir da raiz do estúdio):
  gerar  PASTA\\topicos.json [--video X_EDITADO.mp4]
      Renderiza os cartões em PNG transparente (PASTA\\topicos\\topico_NN.png) e, com --video, a conferência
      PASTA\\topicos\\conferencia.png (cada cartão sobre um quadro do vídeo, com as zonas do Instagram).
  Depois: finalizar.py X_EDITADO.mp4 --preset reels --topicos PASTA\\topicos.json
      (os cartões entram por cima do vídeo e por baixo da legenda dinâmica).
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
from pathlib import Path

from comum import FFMPEG, RAIZ, ler_json, rodar

MODELO = RAIZ / "tools" / "web" / "topico.html"
Y_CARTAO = 270          # topo do cartão no vídeo 1080x1920 (logo abaixo da interface do Instagram)
ENTRA, SAI, DESLIZA = 0.30, 0.22, 36   # s, s, px


def ler_topicos(arq: Path) -> dict:
    d = ler_json(arq)
    tops = d["topicos"] if isinstance(d, dict) else d
    meta = d if isinstance(d, dict) else {}
    for i, t in enumerate(tops):
        t.setdefault("numero", i + 1)
        if t["fim"] <= t["ini"]:
            sys.exit(f"ERRO: tópico {t['numero']} com fim <= início.")
    for a, b in zip(tops, tops[1:]):
        if b["ini"] < a["fim"]:
            sys.exit(f"ERRO: tópicos {a['numero']} e {b['numero']} se sobrepõem ({a['fim']:.2f} > {b['ini']:.2f}).")
    return {"total": meta.get("total"), "cor": meta.get("cor"), "topicos": tops}


def pasta_pngs(arq: Path) -> Path:
    return arq.parent / "topicos"


def cmd_gerar(a) -> None:
    from playwright.sync_api import sync_playwright

    arq = Path(a.json).resolve()
    d = ler_topicos(arq)
    destino = pasta_pngs(arq)
    destino.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        nav = pw.chromium.launch(args=["--font-render-hinting=none"])
        pag = nav.new_page(viewport={"width": 1080, "height": 400})
        for t in d["topicos"]:
            dados = {k: t.get(k) for k in ("numero", "titulo", "sub", "selo")}
            dados.update(total=d["total"], cor=d["cor"])
            pag.goto(MODELO.as_uri() + "?dados=" + urllib.parse.quote(json.dumps(dados, ensure_ascii=False)))
            pag.wait_for_function("window.__ok !== undefined")
            ok = pag.evaluate("window.__ok")
            png = destino / f"topico_{int(t['numero']):02d}.png"
            pag.screenshot(path=str(png), omit_background=True)
            aviso = "" if ok["cabe"] else "  ATENÇÃO: título não coube nem a 56 px; encurte."
            print(f"  {png.name}: {t['ini']:6.1f}–{t['fim']:6.1f} s  \"{t['titulo']}\" (título {ok['fonte']} px){aviso}")
        nav.close()
    if a.video:
        conferencia(Path(a.video).resolve(), d, destino)
    print(f"OK: {len(d['topicos'])} cartões em {destino}")


def conferencia(video: Path, d: dict, destino: Path) -> None:
    """Cada cartão sobre um quadro do vídeo (meio do tópico), com as zonas do Instagram, lado a lado."""
    import cv2
    import numpy as np

    W, H = 1080, 1920
    quadros = []
    for t in d["topicos"]:
        meio = (t["ini"] + t["fim"]) / 2
        tmp = destino / "_q.png"
        rodar([FFMPEG, "-y", "-v", "error", "-ss", f"{meio:.2f}", "-i", str(video), "-frames:v", "1",
               "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}", str(tmp)])
        base = cv2.imread(str(tmp))
        tmp.unlink(missing_ok=True)
        if base is None:
            continue
        png = cv2.imread(str(destino / f"topico_{int(t['numero']):02d}.png"), cv2.IMREAD_UNCHANGED)
        h = png.shape[0]
        alfa = png[:, :, 3:4] / 255.0
        reg = base[Y_CARTAO:Y_CARTAO + h]
        base[Y_CARTAO:Y_CARTAO + h] = (png[:, :, :3] * alfa + reg * (1 - alfa)).astype(np.uint8)
        zona = base.copy()
        cv2.rectangle(zona, (0, 0), (W, 270), (60, 0, 255), -1)
        cv2.rectangle(zona, (0, 1440), (W, H), (60, 0, 255), -1)
        cv2.rectangle(zona, (0, 1250), (W, 1400), (0, 212, 255), -1)
        base = cv2.addWeighted(zona, .25, base, .75, 0)
        cv2.putText(base, f"{t['numero']}  {meio:.1f}s", (30, 1900), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (255, 255, 255), 3)
        quadros.append(cv2.resize(base, (W // 2, H // 2), interpolation=cv2.INTER_AREA))
    if quadros:
        grade = np.hstack(quadros[:6]) if len(quadros) <= 6 else np.vstack(
            [np.hstack(quadros[i:i + 4] + [np.zeros_like(quadros[0])] * (4 - len(quadros[i:i + 4])))
             for i in range(0, len(quadros), 4)])
        cv2.imwrite(str(destino / "conferencia.png"), grade)
        print(f"Conferência: {destino / 'conferencia.png'}")


def entradas_ffmpeg(arq: Path, inicio_idx: int) -> tuple[list[str], list[str]]:
    """Para o finalizar.py: (argumentos -i dos PNGs, filtros) que sobrepõem os cartões ao rótulo [v0] -> [vt]."""
    d = ler_topicos(arq)
    pngs = pasta_pngs(arq)
    args, filtros, atual = [], [], "vt0"
    for k, t in enumerate(d["topicos"]):
        png = pngs / f"topico_{int(t['numero']):02d}.png"
        if not png.exists():
            sys.exit(f"ERRO: {png} não existe. Rode: tools\\topicos.py gerar {arq}")
        dur = t["fim"] - t["ini"]
        args += ["-loop", "1", "-framerate", "30", "-t", f"{dur:.3f}", "-i", str(png)]
        i = inicio_idx + k
        filtros.append(f"[{i}:v]format=rgba,fade=t=in:st=0:d={ENTRA}:alpha=1,"
                       f"fade=t=out:st={max(0.0, dur - SAI):.3f}:d={SAI}:alpha=1,"
                       f"setpts=PTS-STARTPTS+{t['ini']:.3f}/TB[tp{k}]")
        prox = f"vt{k + 1}"
        y = f"{Y_CARTAO}-{DESLIZA}*max(0\\,1-(t-{t['ini']:.3f})/{ENTRA})"
        filtros.append(f"[{atual}][tp{k}]overlay=x=0:y='{y}':eval=frame:eof_action=pass:"
                       f"enable='between(t,{t['ini']:.3f},{t['fim']:.3f})'[{prox}]")
        atual = prox
    return args, filtros + [f"[{atual}]null[vt]"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gerar")
    g.add_argument("json")
    g.add_argument("--video", help="vídeo EDITADO, para a folha de conferência")
    a = ap.parse_args()
    if a.cmd == "gerar":
        cmd_gerar(a)


if __name__ == "__main__":
    main()
