"""Transcreve um vídeo com faster-whisper (GPU), com tempo por palavra.

Uso:
  python tools/transcrever.py VIDEO [--glossario glossario/geral.txt glossario/so.txt] [--modelo large-v3-turbo]

Gera, ao lado do vídeo:
  <nome>.palavras.json  -> segmentos e palavras com início/fim (base para cortes e legendas)
  <nome>.srt            -> legenda simples (para conferência)
  <nome>.txt            -> texto corrido com marcações de tempo (para leitura)
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

from comum import carregar_audio, preparar_cuda, salvar_json, sondar, tc, tc_curto


def ler_glossario(arquivos: list[str]) -> list[str]:
    termos: list[str] = []
    for arq in arquivos or []:
        for linha in Path(arq).read_text(encoding="utf-8-sig").splitlines():
            linha = linha.split("#", 1)[0].strip()
            if linha and linha not in termos:
                termos.append(linha)
    return termos


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--glossario", nargs="*", default=[], help="arquivos .txt com termos técnicos (1 por linha)")
    ap.add_argument("--termos", default="", help="termos extras separados por vírgula")
    ap.add_argument("--modelo", default="large-v3-turbo", help="large-v3-turbo (rápido) ou large-v3 (mais preciso)")
    ap.add_argument("--idioma", default="pt")
    ap.add_argument("--cpu", action="store_true", help="força CPU (lento)")
    a = ap.parse_args()

    video = Path(a.video).resolve()
    info = sondar(video)
    # prioridade: termos extras > último glossário (disciplina) > primeiros (geral)
    termos = []
    for t in [x.strip() for x in a.termos.split(",") if x.strip()] + ler_glossario(list(reversed(a.glossario))):
        if t not in termos:
            termos.append(t)

    preparar_cuda()
    from faster_whisper import WhisperModel

    dispositivo, tipo = ("cpu", "int8") if a.cpu else ("cuda", "float16")
    try:
        modelo = WhisperModel(a.modelo, device=dispositivo, compute_type=tipo)
    except Exception as e:  # sem GPU disponível
        print(f"Aviso: GPU indisponível ({e}); usando CPU.")
        dispositivo, tipo = "cpu", "int8"
        modelo = WhisperModel(a.modelo, device=dispositivo, compute_type=tipo)

    # O prompt inicial "ensina" a grafia dos termos técnicos e mantém hesitações/repetições
    # (essenciais para detectar retomadas de frase no corte).
    # O Whisper só aproveita ~220 tokens de prompt: limita a ~650 caracteres, na ordem de prioridade.
    usados, tam = [], 0
    for t in termos:
        if tam + len(t) + 2 > 650:
            break
        usados.append(t)
        tam += len(t) + 2
    if len(usados) < len(termos):
        print(f"Aviso: {len(termos) - len(usados)} termos do glossário ficaram de fora do prompt (limite do Whisper). "
              f"Use --termos para priorizar os do vídeo.")
    prompt = ("Termos: " + ", ".join(usados) + ". " if usados else "") + "Aula de computação. Ãh, então... é, vamos lá."

    t0 = time.time()
    audio, _ = carregar_audio(video, 16000)  # decodifica via FFmpeg (evita depender do PyAV)
    segmentos, meta = modelo.transcribe(
        audio,
        language=a.idioma,
        word_timestamps=True,
        initial_prompt=prompt,
        condition_on_previous_text=False,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 400, "speech_pad_ms": 150},
        beam_size=5,
    )

    saida_seg = []
    for s in segmentos:
        palavras = [
            {"palavra": w.word.strip(), "inicio": round(w.start, 3), "fim": round(w.end, 3), "prob": round(w.probability, 3)}
            for w in (s.words or [])
            if w.word.strip()
        ]
        saida_seg.append({"inicio": round(s.start, 3), "fim": round(s.end, 3), "texto": s.text.strip(), "palavras": palavras})
        print(f"  [{tc_curto(s.start)}] {s.text.strip()}")

    base = video.with_suffix("")
    salvar_json(f"{base}.palavras.json", {
        "video": video.name,
        "duracao": info["duracao"],
        "modelo": a.modelo,
        "idioma": a.idioma,
        "termos": termos,
        "segmentos": saida_seg,
    })

    with open(f"{base}.srt", "w", encoding="utf-8") as f:
        for i, s in enumerate(saida_seg, 1):
            f.write(f"{i}\n{tc(s['inicio'])} --> {tc(s['fim'])}\n{s['texto']}\n\n")
    with open(f"{base}.txt", "w", encoding="utf-8") as f:
        for s in saida_seg:
            f.write(f"[{tc_curto(s['inicio'])}] {s['texto']}\n")

    dur = time.time() - t0
    print(f"\nOK: {len(saida_seg)} segmentos em {dur:.0f}s ({dispositivo}). Vídeo de {info['duracao']/60:.1f} min.")
    print(f"Arquivos: {base.name}.palavras.json / .srt / .txt")


if __name__ == "__main__":
    main()
