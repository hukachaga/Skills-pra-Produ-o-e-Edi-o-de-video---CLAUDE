"""Estudo da voz: pós-processa as versões brutas e monta a página de audição às cegas.

  .venv\\Scripts\\python.exe tools\\voz_estudo_pagina.py projetos\\_voz\\estudo
bruto\\<config>\\fN.wav -> final\\<config>\\fN.wav (silêncio das pontas cortado, velocidade da receita, -16 LUFS)
e escuta\\index.html (letras embaralhadas por frase; o professor ouve, dá nota 1–5 e escolhe a melhor; no fim a
página mostra o ranking e o texto para colar no chat). Abra direto no navegador (funciona offline).
"""
from __future__ import annotations
import json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import FFMPEG, rodar

# receita de cada configuração final: (pasta bruta, filtro de velocidade)
RECEITAS = {
    "A_atual":         ("A_atual", "atempo=1.15"),
    "B_ptbr_amostra":  ("B_ptbr_amostra", "atempo=1.15"),
    "C_ptbr_r04":      ("C_ptbr_r04", None),
    "D_ptbr_r04_rb":   ("C_ptbr_r04", "rubberband=tempo=1.10:formant=preserved:pitchq=quality"),
    "E_qwen_r04":      ("E_qwen_r04", None),
    "F_ptbr_r02":      ("F_ptbr_r02", None),
}
PONTAS = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08,areverse"

def main():
    base = Path(sys.argv[1]); frases = json.loads((base / "frases.json").read_text(encoding="utf-8"))
    ok = {}
    for nome, (src, vel) in RECEITAS.items():
        org = base / "bruto" / src
        if not (org / "f1.wav").exists():
            print(f"(sem {src}, pulando {nome})"); continue
        dst = base / "final" / nome; dst.mkdir(parents=True, exist_ok=True)
        for f in frases:
            filtro = ",".join(x for x in (PONTAS, vel, "loudnorm=I=-16:TP=-1.5:LRA=11") if x)
            rodar([FFMPEG, "-y", "-v", "error", "-i", str(org / f"{f['id']}.wav"), "-af", filtro, "-ar", "48000", "-ac", "1",
                   "-c:a", "libmp3lame", "-q:a", "2", str(dst / f"{f['id']}.mp3")])
        ok[nome] = True
    nomes = list(ok)
    # amostra real (fala espontânea de aula) como referência de "como é a voz de verdade"
    reais = sorted((base / "reais").glob("*.wav"))[:2]
    (base / "escuta").mkdir(exist_ok=True)
    for i, r in enumerate(reais):
        rodar([FFMPEG, "-y", "-v", "error", "-i", str(r), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-c:a", "libmp3lame", "-q:a", "2",
               str(base / "escuta" / f"real_{i + 1}.mp3")])
    rnd = random.Random(7); linhas = []
    for f in frases:
        ordem = nomes[:]; rnd.shuffle(ordem)
        (base / "escuta" / "audio").mkdir(exist_ok=True)
        ops = []
        for k, nome in enumerate(ordem):
            arq = f"audio/{f['id']}_{chr(97 + k)}.mp3"          # nome neutro: não revela a configuração
            (base / "escuta" / arq).write_bytes((base / "final" / nome / f"{f['id']}.mp3").read_bytes())
            ops.append({"letra": chr(65 + k), "cfg": nome, "src": arq})
        linhas.append({"id": f["id"], "texto": f["texto"], "opcoes": ops})
    html = PAGINA.replace("__DADOS__", json.dumps(linhas, ensure_ascii=False)).replace("__NREAIS__", str(len(reais)))
    (base / "escuta" / "index.html").write_text(html, encoding="utf-8")
    print(f"OK: {len(nomes)} versões × {len(frases)} frases -> {base / 'escuta' / 'index.html'}")

PAGINA = r"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Teste às cegas da voz</title>
<style>
body{font-family:"Segoe UI",Arial,sans-serif;background:#0f1320;color:#e9edf7;margin:0;padding:28px;max-width:1100px}
h1{font-size:26px;margin:0 0 6px} p{color:#b6bfd6;line-height:1.5;margin:6px 0}
.frase{background:#171c2e;border:1px solid #29304a;border-radius:14px;padding:16px 18px;margin:16px 0}
.frase h2{font-size:17px;margin:0 0 10px;color:#fff;font-weight:600}
.op{display:grid;grid-template-columns:34px minmax(240px,1fr) auto auto;gap:12px;align-items:center;padding:6px 0;border-top:1px solid #222842}
.op b{font-size:20px;color:#ffd400;text-align:center} audio{width:100%}
.notas button{background:#232a44;color:#e9edf7;border:1px solid #39416a;border-radius:8px;width:38px;height:32px;cursor:pointer;margin-right:4px}
.notas button.on{background:#ffd400;color:#111;border-color:#ffd400;font-weight:700}
label{color:#b6bfd6;font-size:14px;cursor:pointer} .real{display:flex;gap:16px;flex-wrap:wrap}
#fim{background:#1d2440;border:1px solid #ffd400;border-radius:14px;padding:16px 18px;margin-top:20px;display:none}
#fim textarea{width:100%;height:150px;background:#0f1320;color:#e9edf7;border:1px solid #39416a;border-radius:8px;font:14px Consolas,monospace}
.btn{background:#ffd400;color:#111;font-weight:700;border:0;border-radius:10px;padding:12px 20px;font-size:16px;cursor:pointer;margin-top:10px}
</style></head><body>
<h1>Teste às cegas: qual voz soa mais como você?</h1>
<p>Cada frase tem várias versões com letras embaralhadas (a letra A de uma frase não é a A da outra). Ouça de fone,
dê uma nota de 1 a 5 para cada versão (<b>5 = parece você falando naturalmente</b>, 1 = robótica/forçada) e marque a melhor de cada frase.
No fim, clique em "Ver resultado" e cole o texto no chat.</p>
<div class="frase"><h2>Referência: trechos reais seus (das gravações de orientação)</h2><div class="real" id="reais"></div></div>
<div id="lista"></div>
<button class="btn" id="ver">Ver resultado</button>
<div id="fim"><h2>Resultado</h2><div id="rank"></div><p>Copie e cole no chat:</p><textarea id="txt" readonly></textarea></div>
<script>
const D = __DADOS__, NREAIS = __NREAIS__, notas = {}, melhor = {};
const reais = document.getElementById("reais");
for (let i = 1; i <= NREAIS; i++) reais.insertAdjacentHTML("beforeend", `<div style="flex:1;min-width:300px"><audio controls preload="none" src="real_${i}.mp3"></audio></div>`);
const lista = document.getElementById("lista");
D.forEach((f, fi) => {
  const c = document.createElement("div"); c.className = "frase";
  c.innerHTML = `<h2>${fi + 1}. “${f.texto}”</h2>`;
  f.opcoes.forEach(o => {
    const l = document.createElement("div"); l.className = "op";
    l.innerHTML = `<b>${o.letra}</b><audio controls preload="none" src="${o.src}"></audio>
      <div class="notas">${[1,2,3,4,5].map(n => `<button data-n="${n}">${n}</button>`).join("")}</div>
      <label><input type="radio" name="m_${f.id}"> melhor</label>`;
    l.querySelectorAll(".notas button").forEach(b => b.onclick = () => {
      notas[f.id + o.letra] = { cfg: o.cfg, n: +b.dataset.n };
      l.querySelectorAll(".notas button").forEach(x => x.classList.toggle("on", x === b)); });
    l.querySelector("input").onchange = () => { melhor[f.id] = o.cfg; };
    l.querySelector("audio").addEventListener("play", e => document.querySelectorAll("audio").forEach(a => a !== e.target && a.pause()));
    c.appendChild(l);
  });
  lista.appendChild(c);
});
document.getElementById("ver").onclick = () => {
  const s = {};
  Object.values(notas).forEach(({ cfg, n }) => { (s[cfg] ??= { soma: 0, k: 0, melhor: 0 }); s[cfg].soma += n; s[cfg].k++; });
  Object.values(melhor).forEach(cfg => { (s[cfg] ??= { soma: 0, k: 0, melhor: 0 }); s[cfg].melhor++; });
  const r = Object.entries(s).map(([cfg, v]) => ({ cfg, media: v.k ? v.soma / v.k : 0, k: v.k, melhor: v.melhor }))
    .sort((a, b) => b.media - a.media || b.melhor - a.melhor);
  document.getElementById("rank").innerHTML = "<ol>" + r.map(x => `<li><b>${x.cfg}</b>: nota média ${x.media.toFixed(2)} (${x.k} notas), melhor em ${x.melhor} frase(s)</li>`).join("") + "</ol>";
  document.getElementById("txt").value = "Resultado do teste às cegas da voz:\n" + r.map(x => `${x.cfg}: média ${x.media.toFixed(2)} (${x.k} notas), melhor em ${x.melhor}`).join("\n");
  document.getElementById("fim").style.display = "block";
};
</script></body></html>"""

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); main()
