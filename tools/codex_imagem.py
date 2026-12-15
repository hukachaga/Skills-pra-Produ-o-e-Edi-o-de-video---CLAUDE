"""Gera uma imagem pelo Codex (app Codex Desktop, login do ChatGPT — sem API paga).

Uso:
  python tools/codex_imagem.py --descricao "CPU com pipeline de 5 estágios" --saida projetos/x/img/cpu.png
        [--fundo transparente|solido] [--proporcao quadrada|16:9|9:16|4:5]
        [--ref foto.jpg ...] [--sem-estilo] [--modelo gpt-6.2-sol]

- O estilo visual padrão vem de estilo-visual.md (raiz do projeto); --sem-estilo ignora.
- --ref anexa imagens de referência (ex.: sua foto para thumbnail, ou um exemplo de estilo).
- Confere se o PNG existe e, se pediu fundo transparente, se ele tem transparência de verdade.
- Várias imagens? Rode várias vezes (dá para rodar em paralelo; cada uma leva ~1 min).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from comum import RAIZ

MODELO_PADRAO = "gpt-6.2-sol"


def achar_codex() -> str:
    """Prefere o codex.exe do app Codex Desktop (sempre atualizado com o app)."""
    if os.environ.get("CODEX_EXE") and Path(os.environ["CODEX_EXE"]).exists():
        return os.environ["CODEX_EXE"]
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-AppxPackage -Name OpenAI.Codex).InstallLocation"],
                           capture_output=True, text=True, timeout=30)
        loc = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
        exe = Path(loc) / "app" / "resources" / "codex.exe"
        if loc and exe.exists():
            return str(exe)
    except Exception:
        pass
    achado = shutil.which("codex")
    if achado:
        return achado
    sys.exit("ERRO: Codex não encontrado. Instale o app Codex Desktop (ou defina CODEX_EXE).")


def tem_transparencia(png: Path) -> tuple[bool, float]:
    import cv2
    import numpy as np

    im = cv2.imdecode(np.fromfile(str(png), np.uint8), cv2.IMREAD_UNCHANGED)
    if im is None or im.ndim < 3 or im.shape[2] < 4:
        return False, 0.0
    frac = float((im[:, :, 3] < 10).mean())
    return frac > 0.02, frac


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--descricao", required=True, help="o que deve aparecer na imagem")
    ap.add_argument("--saida", required=True, help="caminho do PNG final")
    ap.add_argument("--fundo", choices=["transparente", "solido"], default="transparente")
    ap.add_argument("--proporcao", default="quadrada", help="quadrada, 16:9, 9:16, 4:5 ...")
    ap.add_argument("--ref", nargs="*", default=[], help="imagens de referência anexadas")
    ap.add_argument("--sem-estilo", action="store_true")
    ap.add_argument("--modelo", default=os.environ.get("CODEX_MODELO", MODELO_PADRAO))
    ap.add_argument("--tentativas", type=int, default=2)
    a = ap.parse_args()

    saida = Path(a.saida).resolve()
    saida.parent.mkdir(parents=True, exist_ok=True)
    estilo = ""
    arq_estilo = RAIZ / "estilo-visual.md"
    if not a.sem_estilo and arq_estilo.exists():
        estilo = arq_estilo.read_text(encoding="utf-8-sig").strip()

    fundo = ("Fundo: TRANSPARENTE de verdade (PNG com canal alfa), sem sombra de fundo, sem moldura."
             if a.fundo == "transparente" else "Fundo: sólido, combinando com o estilo.")
    refs = ("\nAs imagens anexadas são REFERÊNCIA (pessoa/estilo/composição); respeite-as." if a.ref else "")
    prompt = f"""Gere UMA imagem usando sua ferramenta nativa de geração de imagens (não escreva código para desenhar).
Descrição: {a.descricao}
{fundo}
Proporção: {a.proporcao}.
Não inclua logos de marcas reais nem texto, a menos que a descrição peça texto explicitamente.{refs}
{('Guia de estilo visual:' + chr(10) + estilo) if estilo else ''}

Depois de gerar, copie o PNG gerado para este caminho exato: {saida}
Responda no final apenas com o caminho do arquivo salvo."""

    codex = achar_codex()
    gerados = Path.home() / ".codex" / "generated_images"
    cmd = [codex, "exec", "-m", a.modelo, "-c", 'model_reasoning_effort="low"', "--skip-git-repo-check",
           "--sandbox", "workspace-write", "--add-dir", str(gerados), "-C", str(saida.parent),
           "--color", "never", "--json", "--ephemeral"]
    for r in a.ref:
        cmd += ["-i", str(Path(r).resolve())]
    cmd.append("-")

    for tentativa in range(1, a.tentativas + 1):
        if saida.exists():
            saida.unlink()
        t0 = time.time()
        print(f"Codex gerando ({a.modelo}, tentativa {tentativa})… ", end="", flush=True)
        r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=900)
        erros = []
        for linha in r.stdout.splitlines():
            try:
                ev = json.loads(linha)
            except ValueError:
                continue
            if ev.get("type") in ("error", "turn.failed"):
                erros.append(ev.get("message") or ev.get("error", {}).get("message", ""))
        print(f"{time.time() - t0:.0f}s")
        if any("not supported" in e for e in erros):
            sys.exit(f"ERRO do Codex: {erros[-1]}\nModelos disponíveis: veja ~/.codex/models_cache.json "
                     f"e use --modelo <slug> (ou a variável CODEX_MODELO).")
        if not saida.exists():
            print("  Imagem não foi salva." + (f" Erro: {erros[-1]}" if erros else ""))
            continue
        if a.fundo == "transparente":
            ok, frac = tem_transparencia(saida)
            if not ok:
                print("  A imagem veio sem fundo transparente; tentando de novo.")
                continue
            print(f"  Transparência OK ({frac * 100:.0f}% da área).")
        print(f"OK: {saida}")
        return
    sys.exit("ERRO: o Codex não entregou a imagem como pedido. Veja a mensagem acima.")


if __name__ == "__main__":
    main()
