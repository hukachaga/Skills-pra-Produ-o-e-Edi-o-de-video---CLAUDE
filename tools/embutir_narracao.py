"""Embute a narração (gerada por narrar.py) dentro do HTML da animação — continua um arquivo único.

Uso:
  python tools/embutir_narracao.py PASTA_DA_ANIMACAO [--audio narracao_audio] [--kbps 48] [--remover]

- Lê <pasta>/narracao.json (roteiro, define a ordem) e <pasta>/<audio>/narracao.json + WAVs.
- Converte cada trecho para MP3 mono, com volume padronizado, e grava como data URI em index.html
  (entre os marcadores /*NARRACAO*/ … /*FIM-NARRACAO*/). Faz backup em index.sem-voz.html na 1ª vez.
- --remover tira a narração (volta a null).
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import shutil
import subprocess
from pathlib import Path

from comum import FFMPEG, ler_json

MARCA = re.compile(r"/\*NARRACAO\*/.*?/\*FIM-NARRACAO\*/", re.S)


def mp3_base64(wav: Path, kbps: int, velocidade: float) -> str:
    r = subprocess.run([FFMPEG, "-v", "error", "-i", str(wav), "-af",
                        "silenceremove=start_periods=1:start_threshold=-55dB:start_silence=0.03,afade=t=in:d=0.01,areverse,"
                        "silenceremove=start_periods=1:start_threshold=-55dB:start_silence=0.12,afade=t=in:d=0.05,areverse,"
                        f"atempo={velocidade:g},"  # acelera sem mudar o tom da voz
                        "loudnorm=I=-16:TP=-1.5:LRA=11,apad=pad_dur=0.15",
                        "-ac", "1", "-ar", "24000", "-c:a", "libmp3lame", "-b:a", f"{kbps}k", "-f", "mp3", "-"],
                       capture_output=True)
    if r.returncode != 0:
        raise SystemExit("ERRO no ffmpeg: " + r.stderr.decode("utf-8", "replace")[-1500:])
    return "data:audio/mpeg;base64," + base64.b64encode(r.stdout).decode()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("--audio", default="narracao_audio")
    ap.add_argument("--kbps", type=int, default=48)
    ap.add_argument("--remover", action="store_true")
    ap.add_argument("--velocidade", type=float, default=None,
                    help="força uma velocidade (padrão: a gravada pelo narrar.py — 1.08 no qwen, 1.15 no chatterbox antigo)")
    a = ap.parse_args()

    pasta = Path(a.pasta).resolve()
    html = pasta / "index.html"
    txt = html.read_text(encoding="utf-8")
    if not MARCA.search(txt):
        raise SystemExit("ERRO: o index.html não tem os marcadores /*NARRACAO*/…/*FIM-NARRACAO*/.")

    if a.remover:
        dados = "null"
    else:
        roteiro = ler_json(pasta / "narracao.json")
        meta = {m["id"]: m for m in ler_json(pasta / a.audio / "narracao.json")}
        lista, falta = [], []
        for item in roteiro:
            m = meta.get(item["id"])
            if not m:
                falta.append(item["id"])
                lista.append(None)
                continue
            lista.append(mp3_base64(pasta / a.audio / m["arquivo"], a.kbps, a.velocidade or m.get("velocidade", 1.15)))
        if falta:
            print("Aviso: sem áudio para", ", ".join(falta), "(essas etapas ficam sem voz)")
        dados = json.dumps(lista)
        backup = pasta / "index.sem-voz.html"
        if not backup.exists():
            shutil.copy2(html, backup)

    novo = MARCA.sub(lambda _: f"/*NARRACAO*/{dados}/*FIM-NARRACAO*/", txt)
    html.write_text(novo, encoding="utf-8")
    print(f"OK: {html.name} com {'narração removida' if a.remover else str(len(json.loads(dados))) + ' trechos de voz'} "
          f"— {html.stat().st_size / 1024 / 1024:.2f} MB")


if __name__ == "__main__":
    main()
