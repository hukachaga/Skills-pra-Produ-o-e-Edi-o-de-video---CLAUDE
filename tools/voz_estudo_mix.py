"""Estudo da voz (rodada 2): referências COMPOSTAS para o Qwen3-TTS (clonagem por contexto).

O Qwen imita a prosódia e a pronúncia do que ouve na referência. Uma referência só afirmativa não ensina a
entonação de pergunta; uma referência sem siglas não ensina como o professor fala "GPU". Este script junta o
trecho vencedor (r04) com perguntas reais e siglas faladas por ele, com pausas curtas entre os pedaços.

Uso: .venv\\Scripts\\python.exe tools\\voz_estudo_mix.py projetos\\_voz\\estudo
Grava refs\\<id>.wav (24 kHz, −20 LUFS por pedaço) + refs\\<id>.txt e acrescenta em refs\\mix.json.
Pedaço = (fonte, início, fim) em segundos; o texto e as bordas exatas saem das palavras do Whisper.
"""
from __future__ import annotations
import json, subprocess, sys
from pathlib import Path
from comum import FFMPEG

PAUSA = 0.35
PERG = [("orientacao_alunos", 508.0, 511.9),        # Por que eu estou falando isso, pessoal?
        ("orientacao_alunos", 66.3, 68.85),          # Qual que é o intuito dessa gravação hoje?
        ("orientacao_professores", 375.7, 379.1)]   # Como que vocês vão estabelecer a rotina com essa turma?
SIGLA = [("placa_mae", 651.85, 654.2),               # Pode perder um processador, pode perder uma GPU
         ("placa_mae", 475.0, 481.3)]               # Que é a RAM, GPU, SATA, PCI Express mais rápido
MIXES = {
    "m1_perg": [("r04",), *PERG[:2]],
    "m2_perg_sigla": [("r04",), PERG[0], SIGLA[0], PERG[1]],
    "m3_tudo": [("r04",), PERG[0], SIGLA[0], PERG[2], SIGLA[1]],
}


def pedaco(base: Path, fonte: str, ini: float, fim: float) -> tuple[Path, str]:
    d = json.loads((base / "fontes" / f"{fonte}.palavras.json").read_text(encoding="utf-8"))
    todas = [w for s in d["segmentos"] for w in s["palavras"]]
    idx = [i for i, w in enumerate(todas) if ini <= (w["inicio"] + w["fim"]) / 2 <= fim]
    ws = [todas[i] for i in idx]
    antes = todas[idx[0] - 1]["fim"] if idx[0] > 0 else 0.0              # não pega pedaço da palavra vizinha
    depois = todas[idx[-1] + 1]["inicio"] if idx[-1] + 1 < len(todas) else 1e9
    a = max(ws[0]["inicio"] - 0.06, antes + 0.02)
    b = min(ws[-1]["fim"] + 0.18, depois - 0.03)
    texto = " ".join(w["palavra"].strip() for w in ws)
    saida = base / "refs" / "_pedacos" / f"{fonte}_{ini:.0f}.wav"
    saida.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([FFMPEG, "-v", "error", "-y", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", str(base / "fontes" / f"{fonte}.wav"),
                    "-ac", "1", "-ar", "24000", "-af", "loudnorm=I=-20:TP=-2:LRA=11", str(saida)], check=True)
    return saida, texto


def main():
    base = Path(sys.argv[1]).resolve()
    refs = {r["id"]: r for r in json.loads((base / "refs" / "refs.json").read_text(encoding="utf-8"))}
    import numpy as np, soundfile as sf
    info = {}
    for mid, partes in MIXES.items():
        audios, textos = [], []
        for p in partes:
            if len(p) == 1:
                arq, txt = base / "refs" / f"{p[0]}.wav", refs[p[0]]["texto"]
            else:
                arq, txt = pedaco(base, *p)
            w, sr = sf.read(str(arq), dtype="float32")
            audios += [w, np.zeros(int(PAUSA * sr), dtype="float32")]
            textos.append(txt)
        w = np.concatenate(audios[:-1])
        sf.write(str(base / "refs" / f"{mid}.wav"), w, sr)
        texto = " ".join(textos)
        (base / "refs" / f"{mid}.txt").write_text(texto + "\n", encoding="utf-8")
        info[mid] = {"id": mid, "dur": round(len(w) / sr, 2), "texto": texto}
        print(f"{mid}: {len(w) / sr:.1f}s  {texto}")
    (base / "refs" / "mix.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
