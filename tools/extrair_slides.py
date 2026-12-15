"""Extrai o conteúdo de uma apresentação (PPTX ou PDF) para o Claude planejar animações.

Uso:
  python tools/extrair_slides.py APRESENTACAO.pptx|.pdf --saida projetos/<disc>/aula-NN-tema/fonte

Gera em --saida:
  slides.md          texto de cada slide + notas do apresentador (PPTX) — base do roteiro
  estilo.json        cores mais usadas e fontes (para a animação seguir a identidade do material)
  imagens/           imagens embutidas nos slides (PPTX) — logos, diagramas, fotos
  paginas/pNN.png    (PDF) cada página renderizada, para o Claude ver diagramas e layout
"""
from __future__ import annotations

import argparse
import json
import re
import zipfile
from collections import Counter
from pathlib import Path
import sys
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def pptx(caminho: Path, saida: Path) -> None:
    z = zipfile.ZipFile(caminho)
    nomes = z.namelist()
    slides = sorted((n for n in nomes if re.match(r"ppt/slides/slide\d+\.xml$", n)),
                    key=lambda n: int(re.findall(r"\d+", n)[0]))
    cores, fontes, linhas = Counter(), Counter(), [f"# {caminho.name}", ""]
    (saida / "imagens").mkdir(exist_ok=True)
    for n in slides:
        num = int(re.findall(r"\d+", n)[0])
        x = z.read(n).decode("utf-8")
        cores.update(re.findall(r'srgbClr val="([0-9A-Fa-f]{6})"', x))
        fontes.update(re.findall(r'typeface="([^"+][^"]*)"', x))
        paras = []
        for p in re.findall(r"<a:p>.*?</a:p>", x, re.S):
            t = "".join(re.findall(r"<a:t>(.*?)</a:t>", p, re.S)).strip()
            if t:
                paras.append(t.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">"))
        linhas.append(f"## Slide {num}")
        linhas += [f"- {t}" for t in paras]
        notas = f"ppt/notesSlides/notesSlide{num}.xml"
        if notas in nomes:
            nt = " ".join(t for t in re.findall(r"<a:t>(.*?)</a:t>", z.read(notas).decode("utf-8")) if not t.strip().isdigit())
            if nt.strip():
                linhas.append(f"> Notas: {nt.strip()}")
        rels = f"ppt/slides/_rels/slide{num}.xml.rels"
        if rels in nomes:
            for alvo in re.findall(r'Target="\.\./media/([^"]+)"', z.read(rels).decode("utf-8")):
                destino = saida / "imagens" / f"slide{num:02d}_{alvo}"
                destino.write_bytes(z.read(f"ppt/media/{alvo}"))
                linhas.append(f"- [imagem: imagens/{destino.name}]")
        linhas.append("")
    (saida / "slides.md").write_text("\n".join(linhas), encoding="utf-8")
    json.dump({"cores": [f"#{c.upper()}" for c, _ in cores.most_common(12)],
               "fontes": [f for f, _ in fontes.most_common(4)]},
              open(saida / "estilo.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"OK: {len(slides)} slides → {saida / 'slides.md'}")


def pdf(caminho: Path, saida: Path) -> None:
    import fitz  # PyMuPDF

    doc = fitz.open(caminho)
    (saida / "paginas").mkdir(exist_ok=True)
    cores, fontes, linhas = Counter(), Counter(), [f"# {caminho.name}", ""]
    for i, pg in enumerate(doc, 1):
        linhas.append(f"## Página {i}")
        for bloco in pg.get_text("dict")["blocks"]:
            for ln in bloco.get("lines", []):
                txt = "".join(s["text"] for s in ln["spans"]).strip()
                if txt:
                    linhas.append(f"- {txt}")
                for s in ln["spans"]:
                    cores[f"#{s['color']:06X}"] += len(s["text"])
                    fontes[s["font"]] += len(s["text"])
        pg.get_pixmap(dpi=80).save(saida / "paginas" / f"p{i:02d}.png")
        linhas.append("")
    (saida / "slides.md").write_text("\n".join(linhas), encoding="utf-8")
    json.dump({"cores": [c for c, _ in cores.most_common(12)], "fontes": [f for f, _ in fontes.most_common(4)]},
              open(saida / "estilo.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"OK: {len(doc)} páginas → {saida / 'slides.md'} (+ paginas/*.png)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("arquivo")
    ap.add_argument("--saida", required=True)
    a = ap.parse_args()
    arq, saida = Path(a.arquivo), Path(a.saida)
    saida.mkdir(parents=True, exist_ok=True)
    if arq.suffix.lower() == ".pptx":
        pptx(arq, saida)
    elif arq.suffix.lower() == ".pdf":
        pdf(arq, saida)
    else:
        raise SystemExit("Formato não suportado: envie .pptx ou .pdf")


if __name__ == "__main__":
    main()
