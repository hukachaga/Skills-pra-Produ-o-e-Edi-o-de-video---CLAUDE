"""Folha de conferência dos cortes: para cada junção mostra o último quadro antes do corte,
o primeiro depois, e a forma de onda ao redor (linha vermelha = ponto do corte).

Uso:
  python tools/folha_cortes.py VIDEO [--por-pagina 6]

Lê <nome>.cortes.json e gera <nome>.folha_01.png, _02.png ... (o Claude abre as imagens
para checar: olho fechado, boca aberta, gesto cortado, palavra cortada no meio).
"""
from __future__ import annotations

import argparse
import unicodedata
from pathlib import Path

import cv2
import numpy as np

from comum import carregar_audio, ler_json

ALT = 200  # altura de cada linha


def quadro(cap, t: float, w: int) -> np.ndarray:
    cap.set(cv2.CAP_PROP_POS_MSEC, max(0, t) * 1000)
    ok, q = cap.read()
    if not ok:
        q = np.zeros((ALT, w, 3), np.uint8)
    return cv2.resize(q, (w, ALT))


def onda(audio, taxa, t_fim: float, t_ini: float, w: int, janela: float = 0.6) -> np.ndarray:
    img = np.full((ALT, w, 3), 30, np.uint8)
    a = audio[int(max(0, t_fim - janela) * taxa): int(t_fim * taxa)]
    b = audio[int(t_ini * taxa): int((t_ini + janela) * taxa)]
    sinal = np.concatenate([a, b])
    if len(sinal):
        col = np.array_split(np.abs(sinal), w)
        pico = max(1e-4, float(np.max(np.abs(sinal))))
        for x, c in enumerate(col):
            v = float(c.max()) / pico if len(c) else 0
            h = int(v * (ALT / 2 - 8))
            cv2.line(img, (x, ALT // 2 - h), (x, ALT // 2 + h), (90, 200, 120), 1)
    xcorte = int(w * len(a) / max(1, len(sinal)))
    cv2.line(img, (xcorte, 0), (xcorte, ALT), (40, 40, 230), 2)
    return img


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--por-pagina", type=int, default=6)
    a = ap.parse_args()

    video = Path(a.video).resolve()
    base = video.with_suffix("")
    edl = ler_json(f"{base}.cortes.json")
    mant = sorted((t for t in edl["trechos"] if t["manter"]), key=lambda t: t["inicio"])
    juncoes = [(mant[k], mant[k + 1]) for k in range(len(mant) - 1)]
    if not juncoes:
        print("Sem junções para conferir.")
        return

    cap = cv2.VideoCapture(str(video))
    fps = edl.get("fps", 30) or 30
    audio, taxa = carregar_audio(video, 16000)
    larg_q = int(ALT * 16 / 9)
    linhas = []
    for n, (x, y) in enumerate(juncoes, 1):
        qa = quadro(cap, x["fim"] - 1 / fps, larg_q)
        qb = quadro(cap, y["inicio"], larg_q)
        ond = onda(audio, taxa, x["fim"], y["inicio"], 600)
        linha = np.hstack([qa, np.full((ALT, 6, 3), 255, np.uint8), qb, np.full((ALT, 6, 3), 255, np.uint8), ond])
        rotulo = f"#{n}  {x['fim']:.2f}s -> {y['inicio']:.2f}s   ...{x['texto'][-28:]} | {y['texto'][:28]}..."
        faixa = np.full((28, linha.shape[1], 3), 245, np.uint8)
        cv2.putText(faixa, unicodedata.normalize("NFKD", rotulo).encode("ascii", "ignore").decode(), (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                    (20, 20, 20), 1, cv2.LINE_AA)
        linhas.append(np.vstack([faixa, linha]))
    cap.release()

    paginas = [linhas[i:i + a.por_pagina] for i in range(0, len(linhas), a.por_pagina)]
    for p, grupo in enumerate(paginas, 1):
        destino = f"{base}.folha_{p:02d}.png"
        cv2.imencode(".png", np.vstack(grupo))[1].tofile(destino)  # tofile aceita acentos no caminho
    print(f"OK: {len(juncoes)} junções em {len(paginas)} página(s): {base.name}.folha_XX.png")


if __name__ == "__main__":
    main()
