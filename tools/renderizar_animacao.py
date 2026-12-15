"""Reels animado: sincroniza a narração com a animação HTML (baseada em tempo) e renderiza o vídeo quadro a quadro.

Pasta do Reels (projetos\\reels\\AAAA-MM-DD-<tema>\\):
  narracao.json            roteiro: [{"id": "c01", "texto": "...falado...", "legenda": "...opcional, escrito..."}]
  narracao_audio\\          WAVs gerados por narrar.py (um por cena)
  animacao\\index.html      motor de Reels (window.__render(t), marcadores /*TEMPOS*/…/*FIM-TEMPOS*/)
  img\\                     imagens usadas pela animação (../img/x.png)

Subcomandos (sempre com .venv\\Scripts\\python.exe, a partir da raiz do estúdio):
  sincronizar PASTA [--velocidade X] [--pausa 0.3] [--glossario glossario\\ia-aplicada.txt]
      Junta as falas (sem silêncios, 1,15x sem mudar o tom) em narracao.wav, transcreve com o Whisper,
      confere cada fala com o roteiro, alinha as palavras do roteiro ao tempo do Whisper
      (narracao.alinhado.json -> legenda sem erro de grafia) e grava os TEMPOS no index.html.
  painel PASTA [--video X.mp4] [--zonas]
      Capturas para o crítico visual: 2 quadros por cena numa grade (capturas\\painel.png).
  renderizar PASTA [--fps 30] [--processos 3] [--finalizar] [--altura-legenda 0.72]
      Captura todos os quadros com Playwright (determinístico), codifica com NVENC, mistura a narração:
      <tema>_EDITADO.mp4 (+ .palavras.json). Com --finalizar: legenda dinâmica (legendas.py --estilo reels),
      finalizar.py --preset reels (-14 LUFS) -> <tema>_REELS.mp4, e a capa.png.
  capa PASTA [--t 2.5]
      capa.png 1080x1920 (função CAPA da animação; ou o instante --t).
"""
from __future__ import annotations

import argparse
import difflib
import json
import math
import multiprocessing as mp
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

from comum import FFMPEG, RAIZ, args_video, garantir_gsap, ler_json, rodar, salvar_json, sondar

TAXA = 48000
MARCA = re.compile(r"/\*TEMPOS\*/.*?/\*FIM-TEMPOS\*/", re.S)


def nome_tema(pasta: Path) -> str:
    return re.sub(r"^\d{4}-\d{2}-\d{2}-", "", pasta.name)


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in s if unicodedata.category(c) != "Mn"))


# ----------------------------------------------------------------------------- sincronizar
def fala_processada(wav: Path, velocidade: float):
    """Tira silêncio do início/fim, acelera sem mudar o tom e padroniza o volume. Devolve numpy float32 48 kHz."""
    import numpy as np

    r = subprocess.run([FFMPEG, "-v", "error", "-i", str(wav), "-af",
                        "silenceremove=start_periods=1:start_threshold=-55dB:start_silence=0.03,afade=t=in:d=0.01,areverse,"
                        "silenceremove=start_periods=1:start_threshold=-55dB:start_silence=0.12,afade=t=in:d=0.05,areverse,"
                        f"atempo={velocidade:g},loudnorm=I=-16:TP=-1.5:LRA=11",
                        "-ac", "1", "-ar", str(TAXA), "-f", "f32le", "-"], capture_output=True)
    if r.returncode != 0:
        sys.exit("ERRO no ffmpeg: " + r.stderr.decode("utf-8", "replace")[-1500:])
    return np.frombuffer(r.stdout, dtype=np.float32)


def salvar_wav(audio, destino: Path) -> None:
    r = subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "f32le", "-ar", str(TAXA), "-ac", "1", "-i", "-",
                        "-c:a", "pcm_s16le", str(destino)], input=audio.tobytes(), capture_output=True)
    if r.returncode != 0:
        sys.exit("ERRO ao gravar WAV: " + r.stderr.decode("utf-8", "replace")[-1500:])


def alinhar(tokens: list[str], whisper: list[dict], ini: float, fim: float) -> list[dict]:
    """Dá a cada palavra do roteiro (grafia certa) o tempo da palavra correspondente no Whisper."""
    a = [norm(t) for t in tokens]
    b = [norm(w["palavra"]) for w in whisper]
    tempos: list[tuple[float, float] | None] = [None] * len(tokens)
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                tempos[i1 + k] = (whisper[j1 + k]["inicio"], whisper[j1 + k]["fim"])
        elif tag == "replace":   # ex.: "3.584" x "três mil..." -> divide o trecho pelo tamanho das palavras
            t0, t1 = whisper[j1]["inicio"], whisper[j2 - 1]["fim"]
            pesos = [max(1, len(a[i])) for i in range(i1, i2)]
            acc = t0
            for k, p in enumerate(pesos):
                d = (t1 - t0) * p / sum(pesos)
                tempos[i1 + k] = (acc, acc + d)
                acc += d
    # palavras do roteiro que o Whisper não ouviu: interpola entre as vizinhas
    i = 0
    while i < len(tempos):
        if tempos[i] is None:
            j = i
            while j < len(tempos) and tempos[j] is None:
                j += 1
            t0 = tempos[i - 1][1] if i > 0 else ini
            t1 = tempos[j][0] if j < len(tempos) else fim
            passo = max(0.05, (t1 - t0) / (j - i))
            for k in range(i, j):
                tempos[k] = (t0 + (k - i) * passo, t0 + (k - i + 1) * passo)
            i = j
        i += 1
    return [{"palavra": t, "inicio": round(s, 3), "fim": round(max(e, s + 0.05), 3)} for t, (s, e) in zip(tokens, tempos)]


def cmd_sincronizar(a) -> None:
    import numpy as np

    pasta = Path(a.pasta).resolve()
    roteiro = ler_json(pasta / "narracao.json")
    meta = {m["id"]: m for m in ler_json(pasta / a.audio / "narracao.json")}
    falta = [r["id"] for r in roteiro if r["id"] not in meta]
    if falta:
        sys.exit(f"ERRO: sem áudio para {', '.join(falta)}. Rode narrar.py (ou --so {','.join(falta)}).")

    partes, cenas, t = [], [], a.inicio
    partes.append(np.zeros(int(a.inicio * TAXA), np.float32))
    for k, item in enumerate(roteiro):
        vel = a.velocidade or meta[item["id"]].get("velocidade", 1.15)   # qwen: 1.0 · chatterbox antigo: 1.15
        audio = fala_processada(pasta / a.audio / meta[item["id"]]["arquivo"], vel)
        dur = len(audio) / TAXA
        cenas.append({"id": item["id"], "ini": 0.0 if k == 0 else round(t - a.antecipa, 3),
                      "fala_ini": round(t, 3), "fala_fim": round(t + dur, 3)})
        partes += [audio, np.zeros(int(a.pausa * TAXA), np.float32)]
        t += dur + a.pausa
    for k, c in enumerate(cenas):
        c["fim"] = cenas[k + 1]["ini"] if k + 1 < len(cenas) else round(c["fala_fim"] + a.cauda, 3)
    total = cenas[-1]["fim"]
    narr = np.concatenate(partes)
    narr = np.concatenate([narr, np.zeros(max(0, int(total * TAXA) - len(narr)), np.float32)])
    wav = pasta / "narracao.wav"
    salvar_wav(narr, wav)
    vels = sorted({a.velocidade or m.get("velocidade", 1.15) for m in meta.values()})
    print(f"narracao.wav: {total:.1f} s ({len(cenas)} cenas, velocidade {'/'.join(f'{v:g}' for v in vels)}x)")
    if total > 60:
        print(f"Aviso: {total:.0f} s passa de 60 s. Enxugue o roteiro (o ideal para Reels é 30 a 60 s).")

    # Whisper (GPU) para conferir as falas e obter o tempo de cada palavra
    glos = [str(RAIZ / "glossario" / "geral.txt")] + [str(Path(g).resolve()) for g in a.glossario]
    termos = ",".join(sorted({w.strip(".,;:!?") for r in roteiro for w in r.get("legenda", r["texto"]).split()
                              if re.search(r"[A-Z]{2,}|\d", w)}))
    rodar([sys.executable, str(RAIZ / "tools" / "transcrever.py"), str(wav), "--glossario", *glos, "--termos", termos])
    whisper = [w for s in ler_json(pasta / "narracao.palavras.json")["segmentos"] for w in s["palavras"]]

    print("\nConferência (roteiro x Whisper):")
    segmentos, ruins = [], []
    for item, c in zip(roteiro, cenas):
        folga = min(0.25, a.pausa / 2)
        ws = [w for w in whisper if c["fala_ini"] - folga <= (w["inicio"] + w["fim"]) / 2 < c["fala_fim"] + folga]
        esperado = [norm(x) for x in item["texto"].split() if norm(x)]
        ouvido = [norm(w["palavra"]) for w in ws if norm(w["palavra"])]
        nota = difflib.SequenceMatcher(None, esperado, ouvido, autojunk=False).ratio()
        marca = "OK " if nota >= a.limiar else "VER"
        if nota < a.limiar:
            ruins.append(item["id"])
        print(f"  [{marca}] {item['id']} {nota:.0%}  ouvido: {' '.join(w['palavra'] for w in ws)}")
        tokens = [x for x in item.get("legenda", item["texto"]).split() if norm(x)]
        pal = alinhar(tokens, ws, c["fala_ini"], c["fala_fim"])
        segmentos.append({"inicio": c["fala_ini"], "fim": c["fala_fim"], "texto": " ".join(tokens), "palavras": pal})
        c["palavras"] = [{"w": p["palavra"], "i": round(p["inicio"] - c["ini"], 3), "f": round(p["fim"] - c["ini"], 3)}
                         for p in pal]
    salvar_json(pasta / "narracao.alinhado.json", {"video": "narracao.wav", "duracao": total, "quebrar_segmentos": True,
                                                     "segmentos": segmentos})

    tempos = {"total": total, "cenas": [{k: c[k] for k in ("id", "ini", "fim", "fala_ini", "fala_fim", "palavras")}
                                        for c in cenas]}
    salvar_json(pasta / "tempos.json", tempos)
    html = pasta / "animacao" / "index.html"
    garantir_gsap(html.parent)
    txt = html.read_text(encoding="utf-8")
    if not MARCA.search(txt):
        sys.exit("ERRO: o index.html não tem os marcadores /*TEMPOS*/…/*FIM-TEMPOS*/.")
    html.write_text(MARCA.sub(lambda _: "/*TEMPOS*/" + json.dumps(tempos, ensure_ascii=False) + "/*FIM-TEMPOS*/", txt),
                    encoding="utf-8")
    print(f"\nOK: TEMPOS gravados em animacao\\index.html; legenda alinhada em narracao.alinhado.json")
    if ruins:
        print(f"Atenção: confira/refaça a narração de {', '.join(ruins)} (narrar.py --so {','.join(ruins)}).")


# ----------------------------------------------------------------------------- Playwright
def url_animacao(pasta: Path, **q) -> str:
    garantir_gsap(pasta / "animacao")
    qs = "&".join(f"{k}={v}" for k, v in q.items())
    return (pasta / "animacao" / "index.html").resolve().as_uri() + ("?" + qs if qs else "")


def abrir(pw, url: str):
    nav = pw.chromium.launch(args=["--disable-gpu-vsync", "--font-render-hinting=none"])
    pag = nav.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
    erros: list[str] = []
    pag.on("pageerror", lambda e: erros.append(str(e)))
    pag.on("console", lambda m: erros.append(m.text) if m.type == "error" else None)
    pag.goto(url)
    pag.wait_for_function("window.__pronto !== undefined")
    pag.evaluate("window.__pronto")
    return nav, pag, erros


def info_animacao(pasta: Path) -> dict:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        nav, pag, erros = abrir(pw, url_animacao(pasta, render=1))
        info = pag.evaluate("window.__info")
        nav.close()
    if erros:
        sys.exit("ERRO de JavaScript na animação:\n  " + "\n  ".join(erros[:10]))
    return info


def _renderizar_trecho(args) -> tuple[int, str, float]:
    pasta, ini, fim, fps, destino, qualidade = args
    from playwright.sync_api import sync_playwright

    cmd = [FFMPEG, "-y", "-v", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(fps), "-i", "-",
           *args_video("intermediario"), "-r", str(fps), str(destino)]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    t0 = time.time()
    with sync_playwright() as pw:
        nav, pag, erros = abrir(pw, url_animacao(Path(pasta), render=1))
        for i in range(ini, fim):
            pag.evaluate(f"window.__render({i / fps})")
            enc.stdin.write(pag.screenshot(type="jpeg", quality=qualidade))
        nav.close()
    enc.stdin.close()
    if enc.wait() != 0:
        return ini, "ERRO no NVENC: " + enc.stderr.read().decode("utf-8", "replace")[-800:], 0
    return ini, "; ".join(erros[:3]), time.time() - t0


def cmd_renderizar(a) -> None:
    pasta = Path(a.pasta).resolve()
    tema = a.nome or nome_tema(pasta)
    info = info_animacao(pasta)
    n = math.ceil(info["total"] * a.fps)
    print(f"Renderizando {n} quadros ({info['total']:.1f} s a {a.fps} fps) em {a.processos} processos…")
    tmp = pasta / "_quadros"
    tmp.mkdir(exist_ok=True)
    fatias = [(round(k * n / a.processos), round((k + 1) * n / a.processos)) for k in range(a.processos)]
    tarefas = [(str(pasta), i, f, a.fps, str(tmp / f"trecho_{k:02d}.mp4"), a.qualidade) for k, (i, f) in enumerate(fatias)]
    t0 = time.time()
    with mp.Pool(a.processos) as pool:
        res = pool.map(_renderizar_trecho, tarefas)
    for ini, erro, _ in res:
        if erro:
            sys.exit(f"ERRO no trecho que começa no quadro {ini}: {erro}")
    print(f"Quadros prontos em {time.time() - t0:.0f} s ({n / (time.time() - t0):.1f} quadros/s).")

    lista = tmp / "lista.txt"
    lista.write_text("".join(f"file '{Path(t[4]).as_posix()}'\n" for t in tarefas), encoding="utf-8")
    editado = pasta / f"{tema}_EDITADO.mp4"
    wav = pasta / "narracao.wav"
    cmd = [FFMPEG, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lista)]
    if wav.exists():
        cmd += ["-i", str(wav), "-map", "0:v", "-map", "1:a", "-af", "apad", "-shortest",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
    else:
        print("Aviso: sem narracao.wav (rode 'sincronizar'); vídeo sem som.")
    rodar(cmd + ["-c:v", "copy", "-movflags", "+faststart", str(editado)])
    shutil.rmtree(tmp, ignore_errors=True)
    alinhado = pasta / "narracao.alinhado.json"
    if alinhado.exists():
        shutil.copy2(alinhado, editado.with_suffix(".palavras.json"))
    s = sondar(editado)
    print(f"OK: {editado.name}  {s['largura']}x{s['altura']}  {s['duracao']:.1f} s")

    if a.finalizar:
        py = sys.executable
        cmd_leg = [py, str(RAIZ / "tools" / "legendas.py"), str(editado), "--estilo", "reels",
                   "--altura", str(a.altura_legenda), "--cor-destaque", a.cor_destaque]
        if a.correcoes:
            cmd_leg += ["--correcoes", a.correcoes]
        print(rodar(cmd_leg).stdout.strip())
        print(rodar([py, str(RAIZ / "tools" / "finalizar.py"), str(editado), "--preset", "reels"]).stdout.strip())
        cmd_capa(argparse.Namespace(pasta=str(pasta), t=None))


# ----------------------------------------------------------------------------- capa e painel
def cmd_capa(a) -> None:
    from playwright.sync_api import sync_playwright

    pasta = Path(a.pasta).resolve()
    url = url_animacao(pasta, render=1, t=a.t) if a.t is not None else url_animacao(pasta, capa=1)
    with sync_playwright() as pw:
        nav, pag, erros = abrir(pw, url)
        pag.screenshot(path=str(pasta / "capa.png"))
        nav.close()
    if erros:
        print("Aviso (JS):", "; ".join(erros[:3]))
    print(f"OK: capa.png (1080x1920; no perfil aparece o centro 1080x1350)")


def grade(imgs: list[tuple[str, "object"]], destino: Path, colunas: int = 4, larg: int = 270) -> None:
    import cv2
    import numpy as np

    quadros = []
    for rot, im in imgs:
        h = int(im.shape[0] * larg / im.shape[1])
        im = cv2.resize(im, (larg, h), interpolation=cv2.INTER_AREA)
        faixa = np.full((24, larg, 3), 40, np.uint8)
        cv2.putText(faixa, rot, (6, 17), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        quadros.append(np.vstack([faixa, im]))
    while len(quadros) % colunas:
        quadros.append(np.full_like(quadros[0], 255))
    linhas = [np.hstack(quadros[i:i + colunas]) for i in range(0, len(quadros), colunas)]
    cv2.imencode(".png", np.vstack(linhas))[1].tofile(str(destino))


def cmd_painel(a) -> None:
    import cv2
    import numpy as np

    pasta = Path(a.pasta).resolve()
    saida = pasta / "capturas"
    saida.mkdir(exist_ok=True)
    tempos = ler_json(pasta / "tempos.json") if (pasta / "tempos.json").exists() else None
    if tempos is None:
        info = info_animacao(pasta)
        cenas = info["cenas"]
    else:
        cenas = tempos["cenas"]
    instantes = []
    for c in cenas:
        d = c["fim"] - c["ini"]
        instantes += [(f"{c['id']} meio", c["ini"] + d * 0.5), (f"{c['id']} fim", c["fim"] - 0.35)]
    imgs = []
    if a.video:
        video = Path(a.video).resolve()
        for rot, t in instantes:
            arq = saida / f"v_{rot.replace(' ', '_')}.png"
            rodar([FFMPEG, "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", str(arq)])
            imgs.append((f"{rot} {t:.1f}s", cv2.imdecode(np.fromfile(str(arq), np.uint8), cv2.IMREAD_COLOR)))
        destino = saida / "painel_video.png"
    else:
        from playwright.sync_api import sync_playwright

        q = {"render": 1, **({"zonas": 1} if a.zonas else {})}
        with sync_playwright() as pw:
            nav, pag, erros = abrir(pw, url_animacao(pasta, **q))
            for rot, t in instantes:
                pag.evaluate(f"window.__render({t})")
                arq = saida / f"{rot.replace(' ', '_')}.png"
                pag.screenshot(path=str(arq))
                imgs.append((f"{rot} {t:.1f}s", cv2.imdecode(np.fromfile(str(arq), np.uint8), cv2.IMREAD_COLOR)))
            nav.close()
        (saida / "console.txt").write_text("\n".join(erros), encoding="utf-8")
        if erros:
            print("Erros de JS:", "; ".join(erros[:5]))
        destino = saida / "painel.png"
    grade(imgs, destino)
    print(f"OK: {destino} ({len(imgs)} quadros; individuais em capturas\\)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("sincronizar")
    s.add_argument("pasta")
    s.add_argument("--audio", default="narracao_audio")
    s.add_argument("--velocidade", type=float, default=None,
                   help="força uma velocidade (padrão: a que o narrar.py gravou — 1.08 no qwen, 1.15 no chatterbox antigo)")
    s.add_argument("--pausa", type=float, default=0.3, help="silêncio entre as falas (s)")
    s.add_argument("--inicio", type=float, default=0.15, help="silêncio antes da 1ª fala (s)")
    s.add_argument("--antecipa", type=float, default=0.12, help="a cena entra este tanto antes da fala (s)")
    s.add_argument("--cauda", type=float, default=1.3, help="tempo de tela depois da última fala (CTA)")
    s.add_argument("--glossario", nargs="*", default=[], help="glossário da disciplina/tema, além do geral")
    s.add_argument("--limiar", type=float, default=0.8, help="semelhança mínima roteiro x Whisper")

    r = sub.add_parser("renderizar")
    r.add_argument("pasta")
    r.add_argument("--fps", type=int, default=30)
    r.add_argument("--processos", type=int, default=3, help="navegadores em paralelo (NVENC aceita até 5 sessões)")
    r.add_argument("--qualidade", type=int, default=95, help="JPEG dos quadros capturados")
    r.add_argument("--nome", help="nome base do arquivo (padrão: pasta sem a data)")
    r.add_argument("--finalizar", action="store_true", help="legenda dinâmica + finalizar.py --preset reels + capa")
    r.add_argument("--altura-legenda", type=float, default=0.72)
    r.add_argument("--cor-destaque", default="FFD400")
    r.add_argument("--correcoes")

    c = sub.add_parser("capa")
    c.add_argument("pasta")
    c.add_argument("--t", type=float)

    p = sub.add_parser("painel")
    p.add_argument("pasta")
    p.add_argument("--video", help="tira os quadros do MP4 (ex.: o _REELS.mp4, com legenda) em vez da animação")
    p.add_argument("--zonas", action="store_true", help="mostra as áreas proibidas do Instagram por cima")

    a = ap.parse_args()
    {"sincronizar": cmd_sincronizar, "renderizar": cmd_renderizar, "capa": cmd_capa, "painel": cmd_painel}[a.cmd](a)


if __name__ == "__main__":
    main()
