"""Confere falas sintetizadas com o Whisper: a frase bate com o roteiro? Cada sigla foi ouvida?

Chamado pelo narrar.py (que roda no .venv-chatterbox) depois de gerar as falas; roda no .venv:
  .venv\\Scripts\\python.exe tools\\conferir_fala.py PEDIDO.json RESULTADO.json

PEDIDO.json:    [{"id": "c01", "arquivo": "D:/.../c01.wav", "texto": "texto escrito do roteiro", "siglas": ["PS2", "RTX 3060"]}]
RESULTADO.json: {"c01": {"nota": 0.93, "falhas": ["PS2"], "ouvido": "..."}}

- nota: semelhança (0–1) entre as palavras do roteiro e as ouvidas.
- falhas: siglas que o Whisper não reconheceu. A comparação é tolerante: "SPE" ouvido como "SP" ou "SPI" passa,
  "ECTI" não. O prompt do Whisper recebe as siglas esperadas, para ele escrevê-las como sigla quando a voz acerta.
"""
from __future__ import annotations

import difflib
import json
import re
import sys
import unicodedata
from pathlib import Path

from comum import carregar_audio, preparar_cuda

LIMIAR_SIGLA = 0.66


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in s if unicodedata.category(c) != "Mn"))


def sigla_ouvida(sigla: str, ouvido: list[str]) -> bool:
    alvo = norm(sigla)
    alvos = {alvo, alvo.rstrip("s")} if alvo.endswith("s") and len(alvo) > 2 else {alvo}
    letras = norm(re.match(r"[A-Za-z]*", sigla.replace(" ", "")).group())
    if len(letras) >= 3 and any(w.startswith(letras) and len(w) - len(letras) >= 2 and w[len(letras):].isalpha()
                                for w in ouvido):
        return False                          # "RTXIS" no lugar de "RTX": a voz arrastou a última letra
    for n in (1, 2, 3):                       # "RTX 3060" pode vir em 2 palavras; "RP CS3" em 2
        for i in range(len(ouvido) - n + 1):
            junto = "".join(ouvido[i:i + n])
            if any(difflib.SequenceMatcher(None, a, junto).ratio() >= LIMIAR_SIGLA for a in alvos):
                return True
    return False


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    pedido = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    preparar_cuda()
    from faster_whisper import WhisperModel

    try:
        modelo = WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")
    except Exception:
        modelo = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8")
    res = {}
    for it in pedido:
        siglas = it.get("siglas", [])
        prompt = ("Termos: " + ", ".join(siglas) + ". " if siglas else "") + "Narração de computação."
        audio, _ = carregar_audio(it["arquivo"], 16000)
        segs, _ = modelo.transcribe(audio, language="pt", initial_prompt=prompt, beam_size=5,
                                    condition_on_previous_text=False)
        texto_ouvido = " ".join(s.text.strip() for s in segs).strip()
        ouvido = [norm(w) for w in texto_ouvido.split() if norm(w)]
        esperado = [norm(w) for w in it["texto"].split() if norm(w)]
        nota = difflib.SequenceMatcher(None, esperado, ouvido, autojunk=False).ratio()
        res[it["id"]] = {"nota": round(nota, 3), "falhas": [s for s in siglas if not sigla_ouvida(s, ouvido)],
                         "ouvido": texto_ouvido}
    Path(sys.argv[2]).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
