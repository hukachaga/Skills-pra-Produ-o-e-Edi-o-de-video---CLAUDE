"""Delega uma tarefa ao Codex (app Codex Desktop, login do ChatGPT — usa a cota do ChatGPT, não a do Claude).

Uso:
  python tools/codex_tarefa.py --tarefa pedido.md --pasta projetos/x [--saida resposta.md]
        [--imagem a.png b.png] [--modelo gpt-6.2-sol] [--esforco low|medium|high]
        [--somente-leitura] [--add-dir outra/pasta] [--tempo-max 1200]
  python tools/codex_tarefa.py --texto "Escreva ..." --pasta projetos/x --saida resposta.md

- --tarefa: arquivo .md com o pedido (o prompt). --texto: o pedido direto na linha de comando.
- --pasta: onde o Codex trabalha. Ele LÊ qualquer arquivo, mas só ESCREVE dentro de --pasta (e --add-dir).
- --somente-leitura: o Codex não escreve nada (crítico visual, revisão de conteúdo, perguntas).
- --imagem: anexa imagens (capturas para o crítico visual, quadros do vídeo, referências).
- --saida: grava a resposta final do Codex nesse arquivo (padrão: <pasta>/codex_resposta.md).
- Mostra o tempo e o consumo de tokens do Codex no fim (para acompanhar a cota do ChatGPT).

O Claude escreve o pedido, o Codex executa, o Claude confere o resultado (sem refazer o trabalho).
Nunca passe ao Codex: a amostra de voz (projetos/_voz), vídeos ou quadros com dados pessoais ainda não ocultados.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from codex_imagem import MODELO_PADRAO, achar_codex
from comum import RAIZ

PROIBIDOS = ["_voz"]          # pastas que nunca vão para o Codex


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--tarefa", help="arquivo com o pedido")
    g.add_argument("--texto", help="pedido direto")
    ap.add_argument("--pasta", required=True, help="pasta de trabalho (única onde o Codex escreve)")
    ap.add_argument("--saida", help="arquivo da resposta final")
    ap.add_argument("--imagem", nargs="*", default=[])
    ap.add_argument("--add-dir", nargs="*", default=[])
    ap.add_argument("--modelo", default=MODELO_PADRAO)
    ap.add_argument("--esforco", choices=["low", "medium", "high"], default="medium")
    ap.add_argument("--somente-leitura", action="store_true")
    ap.add_argument("--ferramentas", action="store_true",
                    help="deixa o Codex rodar as ferramentas do estúdio (Python do .venv, Playwright, FFmpeg)")
    ap.add_argument("--tempo-max", type=int, default=1500, help="segundos")
    a = ap.parse_args()

    pasta = Path(a.pasta).resolve()
    pasta.mkdir(parents=True, exist_ok=True)
    pedido = Path(a.tarefa).read_text(encoding="utf-8-sig") if a.tarefa else a.texto
    for x in [str(pasta), *a.imagem, *a.add_dir]:  # (pastas de ferramentas entram depois, não são privadas)
        if any(p in Path(x).resolve().parts for p in PROIBIDOS):
            sys.exit(f"ERRO: {x} está numa pasta privada ({PROIBIDOS}); não vai para o Codex.")
    saida = Path(a.saida).resolve() if a.saida else pasta / "codex_resposta.md"
    saida.parent.mkdir(parents=True, exist_ok=True)

    contexto = (f"Você está ajudando no estúdio de vídeo de um professor de computação (raiz: {RAIZ}). "
                "Responda e escreva em português do Brasil. Ferramentas Python do estúdio: use sempre "
                f"{RAIZ / '.venv' / 'Scripts' / 'python.exe'} a partir de {RAIZ}. "
                "Não apague nem mova arquivos que você não criou. Ao terminar, responda com um resumo curto "
                "do que fez e dos arquivos criados ou alterados.\n\n")
    cmd = [achar_codex(), "exec", "-m", a.modelo, "-c", f'model_reasoning_effort="{a.esforco}"',
           "--skip-git-repo-check", "--sandbox", "read-only" if a.somente_leitura else "workspace-write",
           "-C", str(pasta), "--color", "never", "--json", "--ephemeral", "-o", str(saida)]
    dirs = list(a.add_dir)
    if a.ferramentas and not a.somente_leitura:
        # o sandbox do Codex só deixa executar o que está nas pastas liberadas: Python base do .venv e navegadores
        cfg = (RAIZ / ".venv" / "pyvenv.cfg").read_text(encoding="utf-8")
        dirs += [l.split("=", 1)[1].strip() for l in cfg.splitlines() if l.startswith("home")]
        local = Path.home() / "AppData" / "Local"
        for extra in (local / "ms-playwright", local / "Microsoft" / "WinGet" / "Links",
                      local / "Microsoft" / "WinGet" / "Packages"):   # navegadores do Playwright e FFmpeg
            if extra.exists():
                dirs.append(str(extra))
    for d in dirs:
        cmd += ["--add-dir", str(Path(d).resolve())]
    for im in a.imagem:
        cmd += ["-i", str(Path(im).resolve())]
    cmd.append("-")

    t0 = time.time()
    print(f"Codex trabalhando ({a.modelo}, esforço {a.esforco}, "
          f"{'somente leitura' if a.somente_leitura else 'escreve em ' + str(pasta)})…", flush=True)
    try:
        r = subprocess.run(cmd, input=contexto + pedido, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=a.tempo_max)
    except subprocess.TimeoutExpired:
        sys.exit(f"ERRO: o Codex passou de {a.tempo_max} s.")
    uso, erros, comandos = {}, [], 0
    for linha in r.stdout.splitlines():
        try:
            ev = json.loads(linha)
        except ValueError:
            continue
        tipo = ev.get("type", "")
        if tipo == "turn.completed":
            for k, v in (ev.get("usage") or {}).items():
                if isinstance(v, (int, float)):
                    uso[k] = uso.get(k, 0) + v
        elif tipo in ("error", "turn.failed"):
            erros.append(ev.get("message") or (ev.get("error") or {}).get("message", ""))
        elif tipo == "item.completed" and (ev.get("item") or {}).get("type") == "command_execution":
            comandos += 1
    dur = time.time() - t0
    tok = ", ".join(f"{k.replace('_tokens', '')}={v:,}".replace(",", ".") for k, v in uso.items())
    print(f"Codex terminou em {dur:.0f} s · {comandos} comando(s) · tokens: {tok or 'n/d'}")
    if erros:
        print("Erros do Codex:\n  " + "\n  ".join(e for e in erros if e))
    if not saida.exists() or not saida.read_text(encoding="utf-8", errors="replace").strip():
        sys.exit(f"ERRO: o Codex não deixou resposta. Saída bruta (fim):\n{r.stderr[-1500:]}")
    print(f"Resposta: {saida}")


if __name__ == "__main__":
    main()
