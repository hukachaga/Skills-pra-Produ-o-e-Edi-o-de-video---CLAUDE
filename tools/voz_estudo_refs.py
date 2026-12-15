"""Estudo da voz: escolhe trechos candidatos de referência (fala espontânea) nas gravações transcritas.

O Chatterbox usa só os primeiros ~10 s da referência (6 s para o estilo, 10 s para o timbre), então cada
candidato tem ~10,5 s de fala contínua, fluente e sem hesitação.
Uso: .venv\\Scripts\\python.exe tools\\voz_estudo_refs.py projetos\\_voz\\estudo [--n 8]
Lê fontes\\*.palavras.json + fontes\\*.wav; grava refs\\rNN.wav (24 kHz) e refs\\refs.json;
também separa trechos "reais" (não usados como referência) em reais\\ para medir a semelhança.
"""
from __future__ import annotations
import argparse, json, re, sys
from pathlib import Path
from comum import FFMPEG, rodar

HESIT = re.compile(r"^(é+|ã+|ah+|hã+|hum+|ahn+|eh+|uh+|tá|né|ok)$", re.I)

def palavras(arq: Path):
    d = json.loads(arq.read_text(encoding="utf-8"))
    return [w for s in d["segmentos"] for w in s["palavras"]]

def janelas(ws, alvo=10.5, max_pausa=0.6):
    for i in range(1, len(ws)):
        if ws[i]["inicio"] - ws[i - 1]["fim"] < 0.25:      # começa depois de uma pausa (início de frase)
            continue
        ini, j = ws[i]["inicio"], i
        while j + 1 < len(ws) and ws[j + 1]["fim"] - ini <= alvo + 0.6:
            j += 1
        trecho = ws[i:j + 1]
        dur = trecho[-1]["fim"] - ini
        if dur < alvo - 1.0:
            continue
        pausas = [b["inicio"] - a["fim"] for a, b in zip(trecho, trecho[1:])]
        if max(pausas, default=0) > max_pausa:
            continue
        limpo = [re.sub(r"[^\wÀ-ú]", "", w["palavra"]).lower() for w in trecho]
        if any(HESIT.match(x) for x in limpo if x):
            continue
        prob = sum(w["prob"] for w in trecho) / len(trecho)
        wps = len(trecho) / dur
        if prob < 0.8 or not 2.2 <= wps <= 3.8:
            continue
        nota = prob - 0.15 * sum(p > 0.35 for p in pausas) / max(1, len(pausas)) - 0.05 * abs(wps - 3.0)
        yield {"ini": round(ini - 0.08, 2), "fim": round(trecho[-1]["fim"] + 0.12, 2), "dur": round(dur, 2),
               "prob": round(prob, 3), "ppm": round(wps * 60), "nota": round(nota, 4),
               "texto": " ".join(w["palavra"] for w in trecho)}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("pasta"); ap.add_argument("--n", type=int, default=8)
    a = ap.parse_args(); base = Path(a.pasta)
    (base / "refs").mkdir(exist_ok=True); (base / "reais").mkdir(exist_ok=True)
    cands = []
    for pj in sorted((base / "fontes").glob("*.palavras.json")):
        wav = pj.with_name(pj.name.replace(".palavras.json", ".wav"))
        for c in janelas(palavras(pj)):
            c["fonte"] = wav.name; cands.append(c)
    cands.sort(key=lambda c: -c["nota"])
    esc, usados = [], []
    for c in cands:                                         # sem sobreposição, no máximo n/2 por arquivo
        if any(u["fonte"] == c["fonte"] and not (c["fim"] < u["ini"] - 5 or c["ini"] > u["fim"] + 5) for u in usados):
            continue
        if sum(u["fonte"] == c["fonte"] for u in esc) >= (a.n + 1) // 2:
            continue
        esc.append(c); usados.append(c)
        if len(esc) == a.n: break
    for k, c in enumerate(esc, 1):
        c["id"] = f"r{k:02d}"
        rodar([FFMPEG, "-y", "-v", "error", "-ss", str(c["ini"]), "-to", str(c["fim"]), "-i", str(base / "fontes" / c["fonte"]),
               "-ac", "1", "-ar", "24000", "-af", "loudnorm=I=-20:TP=-2:LRA=11", str(base / "refs" / f"{c['id']}.wav")])
        print(f"{c['id']} {c['fonte'][:22]:22} {c['ini']:7.1f}s  {c['ppm']} ppm  prob {c['prob']}  {c['texto'][:90]}")
    (base / "refs" / "refs.json").write_text(json.dumps(esc, ensure_ascii=False, indent=1), encoding="utf-8")
    # trechos reais para medir semelhança: 12 por arquivo, 6 s, longe dos candidatos
    for pj in sorted((base / "fontes").glob("*.palavras.json")):
        wav = pj.with_name(pj.name.replace(".palavras.json", ".wav")); ws = palavras(pj)
        tot = ws[-1]["fim"]; k = 0
        for i in range(12):
            t = 20 + i * (tot - 40) / 12
            if any(u["fonte"] == wav.name and u["ini"] - 8 < t < u["fim"] + 2 for u in esc): t += 15
            rodar([FFMPEG, "-y", "-v", "error", "-ss", f"{t:.1f}", "-t", "6", "-i", str(wav), "-ac", "1", "-ar", "24000",
                   str(base / "reais" / f"{wav.stem}_{i:02d}.wav")]); k += 1
    print(f"OK: {len(esc)} referências em refs\\, trechos reais em reais\\")

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); main()
