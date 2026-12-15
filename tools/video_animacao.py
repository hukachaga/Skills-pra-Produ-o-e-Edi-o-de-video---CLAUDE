"""Vídeo 16:9 a partir das animações de etapas (aula-animada), com a narração embutida.

Cada animação é tocada do começo ao fim como o aluno veria no "Assistir": tela de abertura (com o aviso da voz por
IA), cada etapa animada e a narração dela, 0,7 s de folga e a próxima etapa. A captura é QUADRO A QUADRO, com o
relógio da página controlado (setTimeout, Date, performance.now) e as animações Web (element.animate) posicionadas
no tempo exato de cada quadro: o vídeo sai liso mesmo que o PC esteja ocupado.

Uso (a partir da raiz do estúdio):
  .venv\\Scripts\\python.exe tools\\video_animacao.py PASTA_DA_AULA --animacoes slug1,slug2,... [--nome NOME]
      [--fps 30] [--processos 4] [--abertura 4] [--teste 20]

Saída em PASTA_DA_AULA\\video\\:
  <slug>.mp4 (vídeo de cada animação, já com a voz) · <NOME>_EDITADO.mp4 (todas, com transição) ·
  capitulos.txt · <NOME>_FINAL.mp4 (finalizar.py --preset aula: 1920x1080, -16 LUFS, capítulos).
--teste N grava só os N primeiros segundos de cada animação (para conferir o enquadramento).
"""
from __future__ import annotations

import argparse
import base64
import json
import multiprocessing as mp
import re
import subprocess
import sys
import time
from pathlib import Path

from comum import FFMPEG, RAIZ, args_video, carregar_audio, ler_json, rodar, sondar, tc_curto

W, H = 1920, 1080
TAXA = 48_000
FOLGA = 0.7        # pausa depois da fala, igual ao motor (700 ms)
FIM = 2.3          # quadro final parado depois da última etapa
TRANS = 0.4        # fade entre animações

# Antes de qualquer script da página: prende cada element.animate() no tempo do relógio falso.
INICIO_JS = r"""
(() => {
  const vivas = new Set();
  window.__vivas = vivas;
  window.__sujo = true;
  const animar = Element.prototype.animate;
  Element.prototype.animate = function (k, o) {
    const a = animar.call(this, k, o);
    a.pause(); a.currentTime = 0; a.__t0 = performance.now();
    vivas.add(a); window.__sujo = true;
    return a;
  };
  window.__sincronizar = () => {
    const agora = performance.now();
    let n = 0;
    for (const a of [...vivas]) {
      if (a.playState === 'idle') { vivas.delete(a); continue; }
      n++;
      const fim = a.effect ? a.effect.getComputedTiming().endTime : 0;
      const t = agora - a.__t0;
      if (t >= fim) { vivas.delete(a); try { a.finish(); } catch (e) { a.currentTime = fim; } }
      else a.currentTime = t;
    }
    return n;
  };
  window.__estado = () => { const s = window.__sujo; window.__sujo = false; return [s, vivas.size]; };
  addEventListener('DOMContentLoaded', () => new MutationObserver(() => { window.__sujo = true; })
    .observe(document.documentElement, { subtree: true, childList: true, attributes: true, characterData: true }));
})();
"""

# Aparência no vídeo: sem botões, legenda maior, abertura sem as instruções de toque.
VIDEO_CSS = """
.ctrl > button, #ficha { display: none !important; }
.ctrl { padding: 6px 20px 16px !important; }
.cap { font-size: 25px !important; margin: 0 20px !important; }
.cont { font-size: 17px !important; min-width: 70px !important; }
header { padding: 16px 24px 2px !important; }
.kicker { font-size: 15px !important; }
h1 { font-size: 34px !important; }
#btnAssistir, #abertura small:not(#avisoVoz), #abertura p { display: none !important; }
#abertura h2 { font-size: 54px !important; margin: 12px 0 26px !important; }
#abertura .card { max-width: 1100px !important; }
#abertura .kicker { font-size: 20px !important; }
#avisoVoz { display: block !important; font-size: 21px !important; }
"""


def narracoes(html: Path, destino: Path) -> list[Path]:
    """Extrai os MP3 embutidos (já na velocidade final) do index.html."""
    m = re.search(r"/\*NARRACAO\*/(\[.*?\])", html.read_text(encoding="utf-8"), re.S)
    if not m or m.group(1) == "[]":
        return []
    lista = json.loads(m.group(1))
    destino.mkdir(parents=True, exist_ok=True)
    arqs = []
    for i, uri in enumerate(lista):
        arq = destino / f"e{i + 1:02d}.mp3"
        if uri:
            arq.write_bytes(base64.b64decode(uri.split(",", 1)[1]))
        arqs.append(arq if uri else None)
    return arqs


def gravar(args) -> dict:
    pasta, saida_video, duracoes, fps, abertura, teste, parte = args
    from playwright.sync_api import sync_playwright

    pasta = Path(pasta)
    url = (pasta / "index.html").resolve().as_uri() + "?captura=1"
    cmd = [FFMPEG, "-y", "-v", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(fps), "-i", "-",
           *args_video("intermediario"), "-r", str(fps), str(saida_video)]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    erros: list[str] = []
    inicios: list[float] = []
    t0 = time.time()
    with sync_playwright() as pw:
        nav = pw.chromium.launch(args=["--font-render-hinting=none"])
        pag = nav.new_page(viewport={"width": W, "height": H}, device_scale_factor=1, reduced_motion="no-preference")
        pag.on("pageerror", lambda e: erros.append(str(e)))
        pag.on("console", lambda m: erros.append(m.text) if m.type == "error" else None)
        pag.clock.install(time=0)
        pag.add_init_script(INICIO_JS)
        pag.goto(url)
        pag.add_style_tag(content=VIDEO_CSS)
        if pag.evaluate("document.body.dataset.pronto") != "1":
            erros.append("a página não ficou pronta")
        n_etapas = pag.evaluate("window.__etapas")
        if len(duracoes) != n_etapas:
            erros.append(f"{n_etapas} etapas, mas {len(duracoes)} narrações")

        estado = {"k": 0, "ms": 0, "ultimo": None, "novos": 0}
        limite = teste * fps if teste else None

        def quadro() -> bool:
            """Avança um quadro (relógio + animações) e grava. False quando o --teste acabou."""
            k = estado["k"]
            alvo = round(k * 1000 / fps)
            if alvo > estado["ms"]:
                pag.clock.run_for(alvo - estado["ms"])
                estado["ms"] = alvo
            n = pag.evaluate("window.__sincronizar()")
            sujo, vivas = pag.evaluate("window.__estado()")
            if sujo or n or vivas or estado["ultimo"] is None:
                estado["ultimo"] = pag.screenshot(type="jpeg", quality=93)
                estado["novos"] += 1
            enc.stdin.write(estado["ultimo"])
            estado["k"] = k + 1
            return limite is None or estado["k"] < limite

        def agora() -> float:
            return estado["k"] / fps

        # abertura
        pag.evaluate("document.getElementById('abertura').style.display = 'flex'; "
                     "document.getElementById('legenda').textContent = ''; "
                     f"document.querySelector('#abertura .kicker').textContent = {json.dumps(parte)}")
        continuar = True
        while continuar and agora() < abertura:
            continuar = quadro()
        pag.evaluate("document.getElementById('abertura').style.display = 'none'")

        for i in range(n_etapas):
            if not continuar:
                break
            pag.evaluate(f"(() => {{ window.__fimEtapa = -1; window.__ir({i}, true).then(() => {{ window.__fimEtapa = {i}; }}); return 1; }})()")
            inicios.append(agora())
            fala_ate = agora() + (duracoes[i] if i < len(duracoes) else 0)
            while continuar and (agora() < fala_ate or pag.evaluate("window.__fimEtapa") != i):
                continuar = quadro()
                if agora() - inicios[-1] > 240:
                    erros.append(f"etapa {i + 1} não terminou em 4 min")
                    break
            espera = agora() + (FOLGA if i < n_etapas - 1 else FIM)
            while continuar and agora() < espera:
                continuar = quadro()
        nav.close()
    enc.stdin.close()
    if enc.wait() != 0:
        erros.append("ERRO no codificador: " + enc.stderr.read().decode("utf-8", "replace")[-800:])
    return {"pasta": str(pasta), "inicios": inicios, "quadros": estado["k"], "novos": estado["novos"],
            "erros": erros, "segundos": time.time() - t0}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("aula", help="pasta da aula (com animacoes\\<slug>\\index.html)")
    ap.add_argument("--animacoes", required=True, help="slugs na ordem do vídeo, separados por vírgula")
    ap.add_argument("--nome", default="animacoes", help="nome do vídeo final")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--processos", type=int, default=4)
    ap.add_argument("--abertura", type=float, default=4.0, help="segundos da tela de abertura")
    ap.add_argument("--teste", type=float, default=0, help="grava só os N primeiros segundos de cada animação")
    a = ap.parse_args()

    aula = Path(a.aula).resolve()
    slugs = [s.strip() for s in a.animacoes.split(",") if s.strip()]
    saida = aula / "video"
    (saida / "_tmp").mkdir(parents=True, exist_ok=True)

    tarefas, audios = [], {}
    for s in slugs:
        pasta = aula / "animacoes" / s
        arqs = narracoes(pasta / "index.html", saida / "_tmp" / s)
        clips = [carregar_audio(f, TAXA)[0] if f else None for f in arqs]
        audios[s] = clips
        dur = [len(c) / TAXA if c is not None else 0.0 for c in clips]
        parte = f"Parte {len(tarefas) + 1} de {len(slugs)}" if len(slugs) > 1 else "Animação"
        tarefas.append((str(pasta), str(saida / "_tmp" / f"{s}_video.mp4"), dur, a.fps, a.abertura, a.teste, parte))
        print(f"{s}: {len(arqs)} narrações, {sum(dur) / 60:.1f} min de fala")

    t0 = time.time()
    with mp.Pool(min(a.processos, len(tarefas))) as pool:
        res = pool.map(gravar, tarefas)
    print(f"Quadros gravados em {time.time() - t0:.0f} s.")
    falhou = False
    for s, r in zip(slugs, res):
        print(f"  {s}: {r['quadros']} quadros ({r['quadros'] / a.fps:.1f} s), {r['novos']} capturados, "
              f"{r['segundos']:.0f} s")
        for e in r["erros"][:5]:
            print(f"    ERRO: {e}")
            falhou = True
    if falhou:
        sys.exit("Corrija os erros acima antes de juntar o vídeo.")

    import numpy as np
    import wave

    # áudio de cada animação: cada narração começa junto com a sua etapa
    partes, capitulos, inicio = [], [], 0.0
    for s, r, (pasta, video, *_rest) in zip(slugs, res, tarefas):
        dur = r["quadros"] / a.fps
        trilha = np.zeros(int(round(dur * TAXA)), dtype=np.float32)
        for t, clip in zip(r["inicios"], audios[s]):
            if clip is None:
                continue
            ini = int(round(t * TAXA))
            fim = min(len(trilha), ini + len(clip))
            trilha[ini:fim] += clip[: fim - ini]
        wav = saida / "_tmp" / f"{s}.wav"
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(TAXA)
            w.writeframes((np.clip(trilha, -1, 1) * 32767).astype("<i2").tobytes())
        clip_final = saida / f"{s}.mp4"
        rodar([FFMPEG, "-y", "-v", "error", "-i", video, "-i", str(wav), "-map", "0:v", "-map", "1:a",
               "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", str(TAXA), "-shortest",
               "-movflags", "+faststart", str(clip_final)])
        meta = ler_json(Path(pasta) / "meta.json")
        capitulos.append(f"{tc_curto(inicio)} {meta.get('titulo', s)}")
        partes.append((clip_final, dur))
        inicio += dur
        print(f"OK: {clip_final.name}  {tc_curto(dur)}")

    # todas juntas, com fade de entrada e saída em cada animação
    cmd = [FFMPEG, "-y", "-v", "error", "-stats"]
    filtros, rotulos = [], []
    for i, (arq, dur) in enumerate(partes):
        cmd += ["-i", str(arq)]
        f = max(0.0, dur - TRANS)
        filtros.append(f"[{i}:v]fade=t=in:st=0:d={TRANS},fade=t=out:st={f:.3f}:d={TRANS},setsar=1[v{i}]")
        filtros.append(f"[{i}:a]afade=t=in:st=0:d={TRANS},afade=t=out:st={f:.3f}:d={TRANS}[a{i}]")
        rotulos.append(f"[v{i}][a{i}]")
    filtros.append("".join(rotulos) + f"concat=n={len(partes)}:v=1:a=1[v][a]")
    editado = saida / f"{a.nome}_EDITADO.mp4"
    cmd += ["-filter_complex", ";".join(filtros), "-map", "[v]", "-map", "[a]", *args_video("intermediario"),
            "-r", str(a.fps), "-c:a", "aac", "-b:a", "192k", "-ar", str(TAXA), "-movflags", "+faststart", str(editado)]
    rodar(cmd)
    caps = saida / "capitulos.txt"
    caps.write_text("\n".join(capitulos) + "\n", encoding="utf-8")
    print(f"OK: {editado.name}  {tc_curto(sondar(editado)['duracao'])}")
    print(rodar([sys.executable, str(RAIZ / "tools" / "finalizar.py"), str(editado), "--preset", "aula",
                 "--capitulos", str(caps)]).stdout.strip())
    print("Capítulos:\n  " + "\n  ".join(capitulos))


if __name__ == "__main__":
    main()
