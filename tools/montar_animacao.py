r"""Monta animacoes/<slug>/index.html a partir do motor da referência + conteúdo (conteudo.js, extra.css, meta.json).
Uso: .venv\Scripts\python.exe tools\montar_animacao.py <pasta_da_animacao>
Utilidades comuns: <pasta>/../comum.js.txt (se existir) ou .claude/skills/aula-animada/referencia/comum.js,
inseridas antes da parte 1 (E, $, comp, grupo, T, voar, apaga, marca, pulsa, escolheLay).
meta.json: titulo, h2, p, aria e kicker ("Aula 02 · Arquitetura de Computadores").
conteudo.js: parte 1 (LAY/INFO/desenhar/ajudantes) + '//@@ETAPAS@@' + parte 2 (const ETAPAS = [...];)
Imagens: '__IMG:arquivo.webp__' vira data URI (arquivos em ../../img/).
Depois de montar, rode de novo o embutir_narracao.py (o index.html volta sem voz).
"""
import base64, json, re, sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
REF = RAIZ / ".claude/skills/aula-animada/referencia/von-neumann.html"

pasta = Path(sys.argv[1])
ref = REF.read_text(encoding="utf-8").replace("\r\n", "\n")
meta = json.loads((pasta / "meta.json").read_text(encoding="utf-8"))
js = (pasta / "conteudo.js").read_text(encoding="utf-8")
css = (pasta / "extra.css").read_text(encoding="utf-8") if (pasta / "extra.css").exists() else ""
p1, p2 = js.split("//@@ETAPAS@@")
comum = pasta.parent / "comum.js.txt"
if not comum.exists():
    comum = RAIZ / ".claude/skills/aula-animada/referencia/comum.js"
p1 = comum.read_text(encoding="utf-8") + "\n" + p1

def troca(txt, ini, fim, novo):
    a = txt.index(ini); b = txt.index(fim, a)
    return txt[:a] + novo + txt[b:]

h = ref
h = troca(h, "// ---------- layouts (paisagem e retrato) ----------", "// ---------- motor de etapas ----------", p1.strip() + "\n\n")
h = troca(h, "const ETAPAS = [", "// ---------- narração", p2.strip() + "\n\n")
h = h.replace("</style>", css + "\n</style>", 1)
h = h.replace("<title>Arquitetura de von Neumann</title>", f"<title>{meta['titulo']}</title>")
h = h.replace("Aula 01 · Arquitetura de Computadores", meta.get("kicker", "Aula 01 · Arquitetura de Computadores"))
h = h.replace("<h1>Arquitetura de von Neumann</h1>", f"<h1>{meta['titulo']}</h1>")
h = h.replace('aria-label="Diagrama animado da arquitetura de von Neumann"', f'aria-label="{meta["aria"]}"')
h = h.replace("<h2>O modelo que ainda usamos</h2>", f"<h2>{meta['h2']}</h2>")
h = re.sub(r"(<div class=\"card\">.*?<h2>.*?</h2>\s*<p>).*?(</p>)", lambda m: m.group(1) + meta["p"] + m.group(2), h, count=1, flags=re.S)

def img(m):
    arq = pasta.parent.parent / "img" / m.group(1)
    tipo = "image/webp" if arq.suffix == ".webp" else "image/png"
    return f"data:{tipo};base64," + base64.b64encode(arq.read_bytes()).decode()
h = re.sub(r"__IMG:([\w.\-]+)__", img, h)

(pasta / "index.html").write_text(h, encoding="utf-8", newline="\n")
print("OK", pasta / "index.html", len(h.encode()) // 1024, "KB")
