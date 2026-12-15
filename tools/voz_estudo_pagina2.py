"""Estudo da voz, rodada 2: página às cegas focada em siglas e perguntas/exclamações.

  .venv\\Scripts\\python.exe tools\\voz_estudo_pagina2.py projetos\\_voz\\estudo NOME=pasta_com_wavs [NOME=pasta …]
Ex.: A_atual=r2\\r04__fund__t0.9\\s1  B_m2_esp=r3\\m2_perg_sigla__esp__t0.9\\s1
Usa as frases de frases_r2.json; grava escuta_r2\\index.html (mesmo layout e ranking da rodada 1).
"""
from __future__ import annotations
import json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import FFMPEG, rodar
from voz_estudo_pagina import PAGINA, PONTAS


def main():
    base = Path(sys.argv[1]).resolve()
    versoes = dict(a.split("=", 1) for a in sys.argv[2:])
    frases = json.loads((base / "frases_r2.json").read_text(encoding="utf-8"))
    esc = base / "escuta_r2"
    (esc / "audio").mkdir(parents=True, exist_ok=True)
    for i, r in enumerate(sorted((base / "reais").glob("*.wav"))[:2]):
        rodar([FFMPEG, "-y", "-v", "error", "-i", str(r), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-c:a", "libmp3lame",
               "-q:a", "2", str(esc / f"real_{i + 1}.mp3")])
    rnd = random.Random(11)
    linhas = []
    for f in frases:
        ordem = list(versoes)
        rnd.shuffle(ordem)
        ops = []
        for k, nome in enumerate(ordem):
            arq = f"audio/{f['id']}_{chr(97 + k)}.mp3"                       # nome neutro
            rodar([FFMPEG, "-y", "-v", "error", "-i", str(base / versoes[nome] / f"{f['id']}.wav"),
                   "-af", f"{PONTAS},loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-ac", "1",
                   "-c:a", "libmp3lame", "-q:a", "2", str(esc / arq)])
            ops.append({"letra": chr(65 + k), "cfg": nome, "src": arq})
        linhas.append({"id": f["id"], "texto": f"{f['texto']}  ({f['tipo']})", "opcoes": ops})
    html = (PAGINA.replace("__DADOS__", json.dumps(linhas, ensure_ascii=False)).replace("__NREAIS__", "2")
            .replace("Teste às cegas: qual voz soa mais como você?", "Teste às cegas 2: siglas, perguntas e exclamações")
            .replace("(<b>5 = parece você falando naturalmente</b>, 1 = robótica/forçada)",
                     "(<b>5 = parece você falando naturalmente</b>, 1 = robótica/forçada). Preste atenção em "
                     "<b>como saem CPU, GPU, RTX e SSD</b>, se a <b>pergunta soa como pergunta</b> e se há <b>sotaque estranho</b>"))
    (esc / "index.html").write_text(html, encoding="utf-8")
    print(f"OK: {len(versoes)} versões × {len(frases)} frases -> {esc / 'index.html'}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
