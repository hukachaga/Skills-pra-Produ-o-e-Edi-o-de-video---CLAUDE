"""Estudo da voz, rodada 2: siglas e entonação de pergunta/exclamação no Qwen3-TTS.

Gera as frases de frases_r2.json numa grade  referência × grafia das siglas × temperatura, várias sementes,
em lote (uma chamada por configuração e semente).
  .venv-qwen3tts\\Scripts\\python.exe tools\\voz_estudo_r2.py projetos\\_voz\\estudo --refs r04,m1_perg
        --grafias fund,hif,cru --temps 0.9 --sementes 1,2 [--saida r2]
Grafias:  fund = regra atual do glossário (cepeú)   hif = alternativa hifenizada (cê-pê-u)
          cru  = sigla escrita como está (CPU): o Qwen decide como ler   esp = letras separadas (cê pê u)
Saída: <saida>/<ref>__<grafia>__t<temp>/s<semente>/<frase>.wav + textos.json (texto falado de cada frase).
"""
from __future__ import annotations
import argparse, json, re, sys, time
from pathlib import Path
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "tools"))
from narrar import carregar_pronuncia, preparar_texto, por_extenso, LETRA, SIGLA  # noqa: E402


def falar(texto: str, regras: list[dict], grafia: str) -> str:
    if grafia == "fund":
        return preparar_texto(texto, regras, {})[0]
    if grafia == "hif":
        return preparar_texto(texto, regras, {k: 1 for k in re.findall(r"[A-Z]{2,6}(?: \d+)?", texto)})[0]
    # cru / esp: protege as siglas da regra, converte o resto (números, símbolos) e devolve
    siglas = []
    def guarda(m):
        siglas.append(m.group(1))
        return f"qzq{chr(97 + len(siglas) - 1)}qzq"
    def num(d):   # número de modelo (RTX 3060 -> trinta sessenta), como nas regras do glossário
        return f" {por_extenso(int(d[:2]))} {por_extenso(int(d[2:]))}" if len(d) == 4 else (f" {d}" if d else "")
    t = SIGLA.sub(lambda m: guarda(m) + m.group(2) + num(m.group(3)), re.sub(r"\b(RAM)\b", "ram", re.sub(
        r"\b([A-Z]{2,6}) (\d\d)(\d\d)\b", lambda m: f"{m[1]} {por_extenso(int(m[2]))} {por_extenso(int(m[3]))}", texto)))
    t = preparar_texto(t, regras, {})[0]
    for i, s in enumerate(siglas):
        rep = s if grafia == "cru" else " ".join(LETRA[c] for c in s)
        t = t.replace(f"qzq{chr(97 + i)}qzq", rep)
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("estudo"); ap.add_argument("--refs", default="r04"); ap.add_argument("--grafias", default="fund")
    ap.add_argument("--temps", default="0.9"); ap.add_argument("--sementes", default="1,2"); ap.add_argument("--saida", default="r2")
    a = ap.parse_args()
    import torch, soundfile as sf
    from qwen_tts import Qwen3TTSModel
    E = Path(a.estudo).resolve()
    frases = json.loads((E / "frases_r2.json").read_text(encoding="utf-8"))
    refs = {r["id"]: r["texto"] for r in json.loads((E / "refs" / "refs.json").read_text(encoding="utf-8"))}
    regras = carregar_pronuncia()
    t0 = time.time()
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-Base", device_map="cuda:0", dtype=torch.bfloat16,
                                      attn_implementation="sdpa")
    print(f"[qwen] carregado em {time.time() - t0:.0f}s", flush=True)
    for rid in a.refs.split(","):
        wav = E / "refs" / f"{rid}.wav"
        txt = refs.get(rid) or (E / "refs" / f"{rid}.txt").read_text(encoding="utf-8").strip()
        p = m.create_voice_clone_prompt(ref_audio=str(wav), ref_text=txt)
        p = p[0] if isinstance(p, list) else p
        for gr in a.grafias.split(","):
            textos = {f["id"]: falar(f["texto"], regras, gr) for f in frases}
            for temp in (float(x) for x in a.temps.split(",")):
                cfg = E / a.saida / f"{rid}__{gr}__t{temp:g}"
                cfg.mkdir(parents=True, exist_ok=True)
                (cfg / "textos.json").write_text(json.dumps(textos, ensure_ascii=False, indent=1), encoding="utf-8")
                for sem in (int(x) for x in a.sementes.split(",")):
                    pasta = cfg / f"s{sem}"
                    if pasta.exists() and len(list(pasta.glob("*.wav"))) == len(frases):
                        continue
                    pasta.mkdir(exist_ok=True)
                    torch.manual_seed(sem); t = time.time()
                    ids = [f["id"] for f in frases]
                    ws, sr = m.generate_voice_clone(text=[textos[i] for i in ids], language=["Portuguese"] * len(ids),
                                                    voice_clone_prompt=[p] * len(ids), temperature=temp,
                                                    subtalker_temperature=temp,
                                                    max_new_tokens=int(12 * (max(len(textos[i]) for i in ids) / 7 + 4)))
                    for i, w in zip(ids, ws):
                        sf.write(str(pasta / f"{i}.wav"), w, sr)
                    print(f"  {cfg.name}/s{sem}: {sum(len(w) for w in ws) / sr:.1f}s em {time.time() - t:.1f}s", flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); main()
