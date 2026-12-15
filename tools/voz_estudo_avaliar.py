"""Estudo da voz: mede cada conjunto de frases geradas.

  1) .venv\\Scripts\\python.exe tools\\voz_estudo_avaliar.py whisper PASTA_SAIDAS      (acerto: WER contra o texto)
  2) .venv-qwen3tts\\Scripts\\python.exe tools\\voz_estudo_avaliar.py voz PASTA_SAIDAS  (semelhança ECAPA com os trechos
     reais da sua voz + DNSMOS: qualidade do sinal/artefatos) e junta tudo em PASTA_SAIDAS\\metricas.json + tabela.
PASTA_SAIDAS tem uma subpasta por configuração com f1.wav, f2.wav… O estudo fica em projetos\\_voz\\estudo\\.
"""
from __future__ import annotations
import json, re, sys, unicodedata
from pathlib import Path
RAIZ = Path(__file__).resolve().parent.parent
ESTUDO = RAIZ / "projetos" / "_voz" / "estudo"

def norm(s):
    s = unicodedata.normalize("NFD", s.lower()); s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"\b100\b", "cem", s)
    return re.sub(r"[^a-z0-9 ]", " ", s).split()

def wer(ref, hip):
    r, h = norm(ref), norm(hip); d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        ant, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            ant, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, ant + (r[i - 1] != h[j - 1]))
    return d[len(h)] / max(1, len(r))

def cmd_whisper(pasta: Path):
    from faster_whisper import WhisperModel
    frases = {f["id"]: f["texto"] for f in json.loads((ESTUDO / "frases.json").read_text(encoding="utf-8"))}
    sys.path.insert(0, str(RAIZ / "tools"))
    from comum import carregar_audio, preparar_cuda
    preparar_cuda()
    m = WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")
    out = {}
    for wav in sorted(pasta.glob("*/f*.mp3")):
        segs, _ = m.transcribe(carregar_audio(wav, 16000)[0], language="pt", beam_size=5, word_timestamps=True, vad_filter=False)
        segs = list(segs); txt = " ".join(s.text.strip() for s in segs)
        ws = [w for s in segs for w in s.words]
        fala = (ws[-1].end - ws[0].start) if ws else 0
        out[f"{wav.parent.name}/{wav.stem}"] = {"ouvido": txt, "wer": round(wer(frases[wav.stem], txt), 3),
                                                "ppm": round(60 * len(ws) / fala) if fala else 0}
        print(f"{wav.parent.name}/{wav.stem}: WER {out[f'{wav.parent.name}/{wav.stem}']['wer']:.0%}  {txt[:80]}", flush=True)
    (pasta / "whisper.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

def cmd_voz(pasta: Path):
    import numpy as np, torch, torchaudio, librosa
    from speechbrain.inference.speaker import EncoderClassifier
    from speechmos import dnsmos
    enc = EncoderClassifier.from_hparams(source="speechbrain/spkrec-ecapa-voxceleb",
                                         savedir=str(RAIZ / "modelos" / "ecapa"), run_opts={"device": "cuda"})
    def emb(arq):
        w, _ = librosa.load(str(arq), sr=16000)
        e = enc.encode_batch(torch.tensor(w).unsqueeze(0)).squeeze()
        return torch.nn.functional.normalize(e, dim=0).cpu().numpy()
    reais = [emb(a) for a in sorted((ESTUDO / "reais").glob("*.wav"))]
    centro = np.mean(reais, 0); centro /= np.linalg.norm(centro)
    teto = float(np.mean([r @ centro for r in reais]))          # semelhança de um trecho REAL com o "centro" da sua voz
    wh = json.loads((pasta / "whisper.json").read_text(encoding="utf-8")) if (pasta / "whisper.json").exists() else {}
    tab = {}
    for d in sorted(p for p in pasta.iterdir() if p.is_dir()):
        linhas = []
        for wav in sorted(d.glob("f*.mp3")):
            w, _ = librosa.load(str(wav), sr=16000)
            mos = dnsmos.run(np.clip(w, -1, 1), sr=16000)
            k = f"{d.name}/{wav.stem}"
            linhas.append({"frase": wav.stem, "sim": float(emb(wav) @ centro), "ovrl": mos["ovrl_mos"], "sig": mos["sig_mos"],
                           **{x: wh.get(k, {}).get(x) for x in ("wer", "ppm")}})
        if not linhas:
            continue
        med = lambda c: (float(np.mean([l[c] for l in linhas if l[c] is not None])) if any(l[c] is not None for l in linhas) else None)
        tab[d.name] = {"semelhanca": med("sim"), "dnsmos": med("ovrl"), "sig": med("sig"), "wer": med("wer"), "ppm": med("ppm"),
                       "frases": linhas}
    (pasta / "metricas.json").write_text(json.dumps({"teto_real": teto, "configs": tab}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Semelhança de um trecho REAL seu com o centro da sua voz (teto): {teto:.3f}")
    print(f"{'config':26} {'semelh.':>8} {'% teto':>7} {'DNSMOS':>7} {'SIG':>5} {'WER':>6} {'ppm':>5}")
    for n, v in sorted(tab.items(), key=lambda kv: -kv[1]["semelhanca"]):
        f = lambda x, fmt: (fmt % x) if x is not None else "-"
        print(f"{n:26} {v['semelhanca']:8.3f} {v['semelhanca'] / teto:7.0%} {v['dnsmos']:7.2f} {v['sig']:5.2f} "
              f"{f(v['wer'] and v['wer'] * 100, '%5.1f%%') if v['wer'] is not None else '-':>6} {f(v['ppm'], '%5.0f'):>5}")

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"whisper": cmd_whisper, "voz": cmd_voz}[sys.argv[1]](Path(sys.argv[2]).resolve())
