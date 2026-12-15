"""Estudo da voz: gera as frases de teste com o Qwen3-TTS 1.7B Base (clonagem com a referência + transcrição dela).
  .venv-qwen3tts\\Scripts\\python.exe tools\\voz_estudo_qwen.py --ref projetos\\_voz\\estudo\\refs\\r04.wav --saida DIR
"""
from __future__ import annotations
import argparse, json, sys, time
from pathlib import Path
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "tools"))
from narrar import carregar_pronuncia, preparar_texto  # noqa: E402

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--ref", required=True); ap.add_argument("--saida", required=True)
    ap.add_argument("--frases", default=str(RAIZ / "projetos/_voz/estudo/frases.json")); ap.add_argument("--semente", type=int, default=42)
    a = ap.parse_args()
    import torch, soundfile as sf
    from qwen_tts import Qwen3TTSModel
    ref = Path(a.ref); refs = json.loads((ref.parent / "refs.json").read_text(encoding="utf-8"))
    ref_text = next(r["texto"] for r in refs if r["id"] == ref.stem)
    t = time.time()
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-Base", device_map="cuda:0", dtype=torch.bfloat16)
    print(f"[qwen] carregado em {time.time() - t:.0f}s", flush=True)
    prompt = m.create_voice_clone_prompt(ref_audio=str(ref), ref_text=ref_text)
    saida = Path(a.saida); saida.mkdir(parents=True, exist_ok=True); regras = carregar_pronuncia()
    for f in json.loads(Path(a.frases).read_text(encoding="utf-8")):
        falado, _ = preparar_texto(f["texto"], regras, {})
        torch.manual_seed(a.semente); t = time.time()
        wavs, sr = m.generate_voice_clone(text=falado, language="Portuguese", voice_clone_prompt=prompt)
        sf.write(str(saida / f"{f['id']}.wav"), wavs[0], sr)
        print(f"  {saida.name}/{f['id']}: {len(wavs[0]) / sr:.1f}s em {time.time() - t:.1f}s", flush=True)
    (saida / "config.json").write_text(json.dumps({"motor": "qwen3-tts-1.7b-base", "ref": str(ref)}, indent=1), encoding="utf-8")

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); main()
