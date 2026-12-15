"""Estudo da voz, rodada 2: mede siglas, sotaque e entonação de cada configuração gerada por voz_estudo_r2.py.

  1) .venv\\Scripts\\python.exe tools\\voz_estudo_r2_avaliar.py whisper projetos\\_voz\\estudo\\r2
     Whisper SEM dica de termos (rigoroso): a sigla só conta se ele a escrever sozinho (CPU, GPU, SSD, RTX).
     Também roda a detecção de idioma: P(português) baixa = sotaque estrangeiro.
  2) .venv-qwen3tts\\Scripts\\python.exe tools\\voz_estudo_r2_avaliar.py voz projetos\\_voz\\estudo\\r2
     ECAPA (semelhança com a voz real), DNSMOS e a SUBIDA final do tom nas perguntas sim/não (semitons;
     o professor sobe ~+X st no "tá bom?"). Junta tudo em r2\\metricas.json e imprime a tabela.
"""
from __future__ import annotations
import json, re, sys, unicodedata
from pathlib import Path
RAIZ = Path(__file__).resolve().parent.parent
ESTUDO = RAIZ / "projetos" / "_voz" / "estudo"
SIGLAS = {"p1": ["GPU"], "p2": ["CPU"], "p3": ["SSD"], "e1": ["RTX"], "e2": ["CPU", "GPU"], "d1": ["CPU", "GPU", "RTX"]}
PERG = {"p1", "p2", "p3", "p4"}   # o Whisper põe "?" quando OUVE entonação de pergunta (medida de entonação)
SOBE = ["p1"]                 # pergunta sim/não no fim da frase: em português o tom sobe


def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"[^a-z0-9 ]", " ", "".join(c for c in s if unicodedata.category(c) != "Mn")).split()


def wavs(pasta: Path):
    return sorted(pasta.glob("*/s*/*.wav"))


def chave(w: Path):
    return f"{w.parent.parent.name}/{w.parent.name}/{w.stem}"


def cmd_whisper(pasta: Path):
    from faster_whisper import WhisperModel
    sys.path.insert(0, str(RAIZ / "tools"))
    from comum import carregar_audio, preparar_cuda
    preparar_cuda()
    m = WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")
    frases = {f["id"]: f["texto"] for f in json.loads((ESTUDO / "frases_r2.json").read_text(encoding="utf-8"))}
    out = {}
    for w in wavs(pasta):
        a = carregar_audio(w, 16000)[0]
        segs, _ = m.transcribe(a, language="pt", beam_size=5, condition_on_previous_text=False)
        txt = " ".join(s.text.strip() for s in segs)
        _, info = m.transcribe(a[:16000 * 8], beam_size=1, without_timestamps=True)
        up = txt.upper().replace("-", "")
        ok = [s for s in SIGLAS.get(w.stem, []) if re.search(rf"\b{s}\b", up)]
        out[chave(w)] = {"ouvido": txt, "siglas_ok": len(ok), "siglas_tot": len(SIGLAS.get(w.stem, [])),
                         "perg_ok": (1 if "?" in txt else 0) if w.stem in PERG else None,
                         "p_pt": round(info.language_probability if info.language == "pt" else 0.0, 3),
                         "lingua": info.language}
        print(f"{chave(w)}: {len(ok)}/{len(SIGLAS.get(w.stem, []))} pt={out[chave(w)]['p_pt']:.2f}  {txt[:70]}", flush=True)
    (pasta / "whisper.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


def subida(w, sr):
    """Tom do fim (últimos 0,35 s com voz) menos a mediana da frase inteira, em semitons."""
    import numpy as np, librosa
    f0, vo, _ = librosa.pyin(w, fmin=65, fmax=400, sr=sr, frame_length=1024, hop_length=160)
    t = np.arange(len(f0)) * 160 / sr
    ok = vo & ~np.isnan(f0)
    if ok.sum() < 10:
        return None
    fim = t[ok][-1]
    ult = f0[ok & (t >= fim - 0.35)]
    return float(12 * np.log2(np.median(ult) / np.median(f0[ok])))


def cmd_voz(pasta: Path):
    import numpy as np, torch, librosa
    from speechbrain.inference.speaker import EncoderClassifier
    from speechmos import dnsmos
    enc = EncoderClassifier.from_hparams(source="speechbrain/spkrec-ecapa-voxceleb",
                                         savedir=str(RAIZ / "modelos" / "ecapa"), run_opts={"device": "cuda"})
    def emb(w):
        e = enc.encode_batch(torch.tensor(w).unsqueeze(0)).squeeze()
        return torch.nn.functional.normalize(e, dim=0).cpu().numpy()
    reais = [emb(librosa.load(str(a), sr=16000)[0]) for a in sorted((ESTUDO / "reais").glob("*.wav"))]
    centro = np.mean(reais, 0); centro /= np.linalg.norm(centro)
    teto = float(np.mean([r @ centro for r in reais]))
    # referência de entonação: os "tá bom?" / perguntas sim/não reais do professor
    alvo = []
    for f in ("orientacao_alunos", "orientacao_professores"):
        d = json.loads((ESTUDO / "fontes" / f"{f}.palavras.json").read_text(encoding="utf-8"))
        w_all, sr0 = librosa.load(str(ESTUDO / "fontes" / f"{f}.wav"), sr=16000)
        ps = [p for s in d["segmentos"] for p in s["palavras"]]
        for i, p in enumerate(ps):
            if p["palavra"].endswith("?") and p["palavra"].lower().strip("?") in ("bom", "tá", "ok", "certo", "perfeito", "inscrição"):
                ini = ps[max(0, i - 4)]["inicio"]
                s = subida(w_all[int(ini * 16000):int((p["fim"] + 0.1) * 16000)], 16000)
                if s is not None:
                    alvo.append(s)
    alvo_med = float(np.median(alvo)) if alvo else None
    wh = json.loads((pasta / "whisper.json").read_text(encoding="utf-8")) if (pasta / "whisper.json").exists() else {}
    tab = {}
    for cfg in sorted(p for p in pasta.iterdir() if p.is_dir()):
        ls = []
        for w in sorted(cfg.glob("s*/*.wav")):
            a, _ = librosa.load(str(w), sr=16000)
            mos = dnsmos.run(np.clip(a, -1, 1), sr=16000)
            k = chave(w)
            ls.append({"k": k, "frase": w.stem, "sim": float(emb(a) @ centro), "ovrl": mos["ovrl_mos"],
                       "subida": subida(a, 16000) if w.stem in SOBE else None, **wh.get(k, {})})
        if not ls:
            continue
        med = lambda c: float(np.mean([l[c] for l in ls if l.get(c) is not None])) if any(l.get(c) is not None for l in ls) else None
        sok = sum(l.get("siglas_ok", 0) for l in ls); stot = sum(l.get("siglas_tot", 0) for l in ls)
        tab[cfg.name] = {"perg": med("perg_ok"), "sim": med("sim"), "dnsmos": med("ovrl"), "p_pt": med("p_pt"), "subida": med("subida"),
                         "siglas": f"{sok}/{stot}", "siglas_pct": sok / stot if stot else None, "itens": ls}
    (pasta / "metricas.json").write_text(json.dumps({"teto": teto, "subida_real": alvo_med, "n_real": len(alvo), "configs": tab},
                                                    ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"teto de semelhança {teto:.3f} · subida final real do professor nas perguntas: {alvo_med:+.1f} st ({len(alvo)} perguntas)")
    print(f"{'config':32} {'siglas':>7} {'pergunta':>8} {'subida':>7} {'semelh':>7} {'DNSMOS':>6}")
    for n, v in sorted(tab.items(), key=lambda kv: (-(kv[1]['siglas_pct'] or 0), -(kv[1]['perg'] or 0))):
        print(f"{n:32} {v['siglas']:>7} {v['perg'] or 0:8.0%} {v['subida'] if v['subida'] is not None else 0:+7.1f} "
              f"{v['sim'] / teto:7.0%} {v['dnsmos']:6.2f}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"whisper": cmd_whisper, "voz": cmd_voz}[sys.argv[1]](Path(sys.argv[2]).resolve())
