"""Estudo da voz: gera as frases de teste com um motor/referência/parâmetros (roda no .venv-chatterbox).

  .venv-chatterbox\\Scripts\\python.exe tools\\voz_estudo_gerar.py --motor mtl|ptbr --ref X.wav --saida DIR
        [--frases projetos\\_voz\\estudo\\frases.json] [--so f1,f2] [--exp 0.5] [--cfg 0.5] [--temp 0.8] [--semente 42]
Vários conjuntos de uma vez (o modelo carrega uma vez só): --lote lote.json
  lote.json: [{"motor": "ptbr", "ref": "...", "saida": "...", "exp": .5, "cfg": .5, "so": "f1,f2"}, ...]
Aplica as regras de pronúncia do glossario\\pronuncia.txt (as mesmas do narrar.py).
"""
from __future__ import annotations
import argparse, json, sys, time
from pathlib import Path
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "tools")); sys.path.insert(0, str(RAIZ / "modelos" / "pacotes"))
from narrar import carregar_pronuncia, preparar_texto  # noqa: E402

_MODELOS = {}

def modelo(motor: str):
    if motor not in _MODELOS:
        t = time.time()
        if motor == "ptbr":
            from chatterbox_ptbr.tts import ChatterboxTTS
            _MODELOS[motor] = ChatterboxTTS.from_pretrained("cuda")
        else:
            from chatterbox.mtl_tts import ChatterboxMultilingualTTS
            _MODELOS[motor] = ChatterboxMultilingualTTS.from_pretrained(device="cuda")
        print(f"[{motor}] carregado em {time.time() - t:.0f}s", flush=True)
    return _MODELOS[motor]

def rodar(job: dict, frases: list, regras) -> None:
    import torch, torchaudio as ta
    m = modelo(job["motor"]); saida = Path(job["saida"]); saida.mkdir(parents=True, exist_ok=True)
    so = {x for x in str(job.get("so", "")).split(",") if x}
    for f in frases:
        if so and f["id"] not in so:
            continue
        falado, _ = preparar_texto(f["texto"], regras, {})
        torch.manual_seed(job.get("semente", 42))
        t = time.time()
        w = m.generate(falado, audio_prompt_path=job["ref"], language_id="pt", exaggeration=job.get("exp", .5),
                       cfg_weight=job.get("cfg", .5), temperature=job.get("temp", .8))
        ta.save(str(saida / f"{f['id']}.wav"), w, m.sr)
        print(f"  {saida.name}/{f['id']}: {w.shape[-1] / m.sr:.1f}s em {time.time() - t:.1f}s", flush=True)
    (saida / "config.json").write_text(json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lote"); ap.add_argument("--motor", default="ptbr"); ap.add_argument("--ref"); ap.add_argument("--saida")
    ap.add_argument("--frases", default=str(RAIZ / "projetos/_voz/estudo/frases.json")); ap.add_argument("--so", default="")
    ap.add_argument("--exp", type=float, default=.5); ap.add_argument("--cfg", type=float, default=.5)
    ap.add_argument("--temp", type=float, default=.8); ap.add_argument("--semente", type=int, default=42)
    a = ap.parse_args()
    frases = json.loads(Path(a.frases).read_text(encoding="utf-8")); regras = carregar_pronuncia()
    jobs = json.loads(Path(a.lote).read_text(encoding="utf-8")) if a.lote else [
        {"motor": a.motor, "ref": a.ref, "saida": a.saida, "exp": a.exp, "cfg": a.cfg, "temp": a.temp, "semente": a.semente, "so": a.so}]
    jobs.sort(key=lambda j: j["motor"])           # um modelo de cada vez na GPU
    for j in jobs:
        if _MODELOS and j["motor"] not in _MODELOS:
            import torch; _MODELOS.clear(); torch.cuda.empty_cache()
        rodar(j, frases, regras)

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); main()
