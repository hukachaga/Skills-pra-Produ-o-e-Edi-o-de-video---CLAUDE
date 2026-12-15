"""Captura cada etapa de uma animação HTML (estado final) em desktop e celular, para o crítico visual.

Uso:
  python tools/capturar_animacao.py PASTA_DA_ANIMACAO [--so 3,7] [--sem-celular]

Requer que o index.html aceite ?etapa=N&captura=1 (o modelo de animação já aceita).
Gera em <pasta>/capturas/:
  desktop_NN.png, celular_NN.png   uma imagem por etapa
  painel_desktop.png, painel_celular.png   todas as etapas numa grade (economiza leitura)
  console.txt                      erros de JavaScript encontrados (vazio = OK)
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np

VIEWS = {"desktop": dict(width=1280, height=720, scale=1), "celular": dict(width=390, height=844, scale=2)}


def grade(imgs: list[Path], destino: Path, colunas: int, larg: int) -> None:
    quadros = []
    for p in imgs:
        im = cv2.imdecode(np.fromfile(str(p), np.uint8), cv2.IMREAD_COLOR)
        h = int(im.shape[0] * larg / im.shape[1])
        im = cv2.resize(im, (larg, h), interpolation=cv2.INTER_AREA)
        faixa = np.full((26, larg, 3), 40, np.uint8)
        cv2.putText(faixa, p.stem.split("_")[-1], (8, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
        quadros.append(np.vstack([faixa, im]))
    h = max(q.shape[0] for q in quadros)
    quadros = [np.vstack([q, np.full((h - q.shape[0], larg, 3), 255, np.uint8)]) for q in quadros]
    while len(quadros) % colunas:
        quadros.append(np.full_like(quadros[0], 255))
    linhas = [np.hstack(quadros[i:i + colunas]) for i in range(0, len(quadros), colunas)]
    cv2.imencode(".png", np.vstack(linhas))[1].tofile(str(destino))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("--so", default="")
    ap.add_argument("--sem-celular", action="store_true")
    a = ap.parse_args()

    from playwright.sync_api import sync_playwright

    pasta = Path(a.pasta).resolve()
    url = (pasta / "index.html").as_uri()
    out = pasta / "capturas"
    out.mkdir(exist_ok=True)
    erros: list[str] = []
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        for nome, v in VIEWS.items():
            if nome == "celular" and a.sem_celular:
                continue
            ctx = nav.new_context(viewport={"width": v["width"], "height": v["height"]},
                                  device_scale_factor=v["scale"], is_mobile=(nome == "celular"))
            pg = ctx.new_page()
            pg.on("pageerror", lambda e, n=nome: erros.append(f"[{n}] {e}"))
            pg.on("console", lambda m, n=nome: erros.append(f"[{n}] {m.text}") if m.type == "error" else None)
            pg.goto(url + "?captura=1")
            total = pg.evaluate("window.__etapas")
            etapas = [int(x) for x in a.so.split(",") if x.strip()] or list(range(1, total + 1))
            for n in etapas:
                pg.goto(f"{url}?etapa={n}&captura=1")
                pg.wait_for_selector("body[data-pronto='1']", timeout=15000)
                pg.wait_for_timeout(150)
                pg.screenshot(path=str(out / f"{nome}_{n:02d}.png"))
            ctx.close()
            imgs = sorted(out.glob(f"{nome}_*.png"))
            grade(imgs, out / f"painel_{nome}.png", 4 if nome == "desktop" else 5, 420 if nome == "desktop" else 260)
        nav.close()
    (out / "console.txt").write_text("\n".join(erros), encoding="utf-8")
    print(f"OK: capturas em {out}  |  erros de JS: {len(erros)}")


if __name__ == "__main__":
    main()
