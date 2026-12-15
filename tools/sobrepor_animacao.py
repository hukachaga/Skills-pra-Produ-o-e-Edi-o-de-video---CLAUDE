"""Compõe uma animação HTML transparente sobre um vídeo vertical.

A animação fica em animacao/index.html e expõe window.__pronto,
window.__render(t) e window.__info.cenas (id, ini e fim), como o motor do estúdio.
No modo capa, a página recebe ?render=1&capa=1&t=S.
"""
from __future__ import annotations

import argparse
import json
import math
import multiprocessing as mp
import os
import re
import subprocess
import tempfile
from contextlib import contextmanager
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from urllib.parse import urlencode

from comum import FFMPEG, FFPROBE, tem_nvenc

W, H, FPS = 1080, 1920, 30
TAXA_AUDIO = 48_000
TAXA_VIDEO = 90_000


def ffmpeg(*args, entrada=None):
    r = subprocess.run(
        [FFMPEG, "-hide_banner", "-v", "error", *map(str, args)],
        input=entrada, capture_output=True,
    )
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8", "replace").strip() or "Falha no FFmpeg.")
    return r.stdout


def sondar_fluxos(video):
    r = subprocess.run(
        [FFPROBE, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)],
        capture_output=True,
    )
    if r.returncode:
        raise ValueError(r.stderr.decode("utf-8", "replace").strip())
    return json.loads(r.stdout)


def duracao_video(info):
    for fluxo in info["streams"]:
        if fluxo["codec_type"] != "video":
            continue
        if fluxo.get("duration_ts") not in (None, "N/A"):
            return int(fluxo["duration_ts"]) * Fraction(fluxo["time_base"])
        d = fluxo.get("duration")
        if d in (None, "N/A"):
            d = info["format"].get("duration")
        if d not in (None, "N/A"):
            return Fraction(d)
    raise ValueError("O arquivo precisa ter um fluxo de vídeo com duração conhecida.")


def caminho(pasta, nome):
    return (pasta / nome).resolve()


def numero(valor):
    try:
        n = float(valor)
    except ValueError as e:
        raise argparse.ArgumentTypeError("Informe um número usando ponto decimal.") from e
    if not math.isfinite(n):
        raise argparse.ArgumentTypeError("Informe um número finito.")
    return n


def segundos(valor):
    n = numero(valor)
    if n < 0:
        raise argparse.ArgumentTypeError("O tempo deve ser positivo ou zero.")
    return n


def trecho(valor):
    try:
        intervalo, ganho = valor.split(":")
        ini, fim = intervalo.split("-")
        ini, fim, ganho = segundos(ini), segundos(fim), numero(ganho.lower().removesuffix("db"))
        if ini < fim:
            return ini, fim, ganho
    except (ValueError, argparse.ArgumentTypeError):
        pass
    raise argparse.ArgumentTypeError('Use "ini-fim:dB", por exemplo "7.5-9.5:-12".')


def decimal(tempo):
    tempo = Fraction(tempo)
    return f"{Decimal(tempo.numerator) / Decimal(tempo.denominator):.9f}"


@contextmanager
def navegador(pasta, erros, **consulta):
    from playwright.sync_api import sync_playwright

    html = pasta / "animacao" / "index.html"
    if not html.is_file():
        raise FileNotFoundError(f"Animação ausente: {html}")
    url = html.as_uri() + "?" + urlencode({"render": 1, **consulta})
    with sync_playwright() as pw:
        opcoes = {"args": ["--disable-gpu-vsync", "--font-render-hinting=none"]}
        if not Path(pw.chromium.executable_path).is_file() and not os.environ.get("PLAYWRIGHT_BROWSERS_PATH"):
            # Reaproveita o Chromium do estúdio quando o cache padrão estiver ausente.
            cache = (Path(os.environ.get("LOCALAPPDATA", "")) / "Packages" /
                     "Claude_pzs8sxrjxfjjc" / "LocalCache" / "Local" / "ms-playwright")
            original = Path(pw.chromium.executable_path)
            alternativo = cache.joinpath(*original.parts[-3:])
            if alternativo.is_file():
                opcoes["executable_path"] = str(alternativo)
        nav = pw.chromium.launch(**opcoes)
        try:
            pag = nav.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            pag.on("pageerror", lambda e: erros.append(f"JavaScript: {e}"))
            pag.on("console", lambda m: erros.append(f"{m.type}: {m.text}"))
            pag.goto(url)
            pag.wait_for_function("window.__pronto !== undefined")
            pag.evaluate("window.__pronto")
            yield pag
        finally:
            nav.close()


def capturar(pag, t):
    pag.evaluate("t => window.__render(t)", t)
    return pag.screenshot(type="png", omit_background=True)


def conferir_console(erros):
    if erros:
        raise RuntimeError("Console da animação:\n" + "\n".join(dict.fromkeys(erros)))


def filtro_base(cor):
    filtros = [f"scale={W}:{H}:flags=lanczos", "setsar=1", "unsharp=5:5:0.28:5:5:0"]
    if cor == "quente":
        filtros.extend([
            "colorbalance=rs=.018:gs=.004:bs=-.014:rm=.016:bm=-.017:rh=.008:bh=-.009:pl=1",
            "vignette=angle=PI/10",
        ])
    return ",".join(filtros)


def quadro_composto(video, t, camada, cor, duracao):
    import cv2
    import numpy as np

    # Buscar o último quadro pelo timestamp de apresentação, sem atingir o EOF.
    instante = min(Fraction(str(t)), max(Fraction(0), duracao - Fraction(1, FPS)))
    png = ffmpeg(
        "-filter_threads", 1, "-ss", decimal(instante), "-i", video, "-an", "-frames:v", 1,
        "-vf", filtro_base(cor), "-c:v", "png", "-threads", 1, "-f", "image2pipe", "-",
    )
    base = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
    frente = cv2.imdecode(np.frombuffer(camada, np.uint8), cv2.IMREAD_UNCHANGED)
    if base is None or frente is None or frente.shape != (H, W, 4):
        raise RuntimeError("A captura precisa conter um quadro de vídeo e uma camada RGBA 1080x1920.")
    alfa = frente[:, :, 3:4].astype(np.float32) / 255
    return np.rint(base * (1 - alfa) + frente[:, :, :3] * alfa).astype(np.uint8)


def gravar_png(destino, quadro):
    import cv2

    ok, dados = cv2.imencode(".png", quadro)
    if not ok:
        raise RuntimeError(f"Falha ao codificar {destino}.")
    dados.tofile(str(destino))


def cmd_painel(a):
    import cv2
    import numpy as np

    video = caminho(a.pasta, "bruto.mp4")
    d = duracao_video(sondar_fluxos(video))
    destino = a.pasta / "capturas"
    destino.mkdir(exist_ok=True)
    erros, celulas = [], []
    try:
        consulta = {"zonas": 1} if a.zonas else {}
        with navegador(a.pasta, erros, **consulta) as pag:
            tempos = a.tempos
            if tempos is None:
                cenas = pag.evaluate("window.__info?.cenas ?? []")
                tempos = [
                    round(c["ini"] + (c["fim"] - c["ini"]) * frac, 3)
                    for c in cenas for frac in (.44, .85)
                ]
            if not tempos:
                raise ValueError("Informe --tempos ou publique as cenas em window.__info.cenas.")
            for i, t in enumerate(tempos, 1):
                if t > float(d) + .02:
                    raise ValueError(f"Instante {t:g} s fora do vídeo ({float(d):.3f} s).")
                im = quadro_composto(video, t, capturar(pag, t), "nenhuma", d)
                gravar_png(destino / f"painel_{i:02d}_{t:.3f}s.png", im)
                mini = cv2.resize(im, (270, 480), interpolation=cv2.INTER_AREA)
                rotulo = np.full((30, 270, 3), (28, 24, 22), dtype=np.uint8)
                cv2.putText(rotulo, f"{t:.3f} s".replace(".", ","), (12, 21),
                            cv2.FONT_HERSHEY_SIMPLEX, .55, (246, 240, 232), 1, cv2.LINE_AA)
                celulas.append(np.vstack([rotulo, mini]))
    finally:
        (destino / "console.txt").write_text("\n".join(erros), encoding="utf-8")
    conferir_console(erros)
    celulas.extend(np.full_like(celulas[0], 28) for _ in range((-len(celulas)) % 4))
    grade = np.vstack([np.hstack(celulas[i:i + 4]) for i in range(0, len(celulas), 4)])
    gravar_png(destino / "painel.png", grade)
    print(f"Painel e {len(tempos)} quadros compostos em {destino}")


def cmd_capa(a):
    video = caminho(a.pasta, "bruto.mp4")
    d = duracao_video(sondar_fluxos(video))
    if a.t >= float(d):
        raise ValueError(f"Instante fora do vídeo ({float(d):.3f} s).")
    erros = []
    consulta = {"capa": 1, "t": a.t}
    if a.titulo:
        consulta["titulo"] = 1
    with navegador(a.pasta, erros, **consulta) as pag:
        im = quadro_composto(video, a.t, capturar(pag, a.t), "quente", d)
    conferir_console(erros)
    saida = a.pasta / "capa.png"
    gravar_png(saida, im)
    print(f"Capa gravada em {saida}")


def renderizar_trecho(tarefa):
    pasta, inicio, fim, destino = tarefa
    cmd = [FFMPEG, "-hide_banner", "-v", "error", "-filter_threads", "1", "-f", "image2pipe",
           "-framerate", str(FPS), "-c:v", "png", "-threads", "1", "-i", "-", "-an",
           "-c:v", "qtrle", "-pix_fmt", "argb", "-threads", "1", str(destino)]
    erros = []
    with tempfile.TemporaryFile(dir=destino.parent) as log:
        with subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log) as enc:
            try:
                with navegador(pasta, erros) as pag:
                    for i in range(inicio, fim):
                        enc.stdin.write(capturar(pag, i / FPS))
                conferir_console(erros)
                enc.stdin.close()
                if enc.wait():
                    raise BrokenPipeError()
            except BrokenPipeError as e:
                enc.wait()
                log.seek(0)
                msg = log.read().decode("utf-8", "replace").strip()
                raise RuntimeError(f"Falha no clipe alfa a partir do quadro {inicio}: {msg}") from e
            except BaseException:
                if enc.poll() is None:
                    enc.kill()
                raise
    return destino


def clipe_alfa(pasta, tmp, n, processos):
    processos = min(n, processos)
    tarefas = [
        (pasta, i*n//processos, (i+1)*n//processos, tmp / f"trecho_{i:02d}.mov")
        for i in range(processos)
    ]
    with mp.Pool(processos) as pool:
        trechos = pool.map(renderizar_trecho, tarefas)
    lista = tmp / "lista.txt"
    lista.write_text("".join(f"file '{t.name}'\n" for t in trechos), encoding="utf-8")
    alfa = tmp / "animacao.mov"
    ffmpeg("-f", "concat", "-i", lista, "-c:v", "copy", alfa)
    return alfa


def filtros_audio(d, disponivel, a):
    dur = decimal(d)
    trecho_musica = min(d, disponivel)
    if trecho_musica <= 0:
        raise ValueError("--inicio-trilha precisa apontar para um trecho disponível da trilha.")
    fade_saida = min(Fraction("1.5"), trecho_musica)
    cadeia = (
        f"[2:a:0]aresample={TAXA_AUDIO},aformat=channel_layouts=stereo,"
        f"atrim=duration={decimal(trecho_musica)},asetpts=PTS-STARTPTS,volume={a.volume_trilha:g}dB,"
        f"afade=t=in:d={decimal(min(Fraction('.3'), trecho_musica))},"
        f"afade=t=out:st={decimal(trecho_musica-fade_saida)}:d={decimal(fade_saida)},"
        f"apad,atrim=duration={dur}[trilha]"
    )
    filtros, entradas = [cadeia], ["[trilha]"]
    originais = [(ini, min(fim, float(d)), db) for ini, fim, db in a.original if ini < float(d)]
    if originais:
        ramos = "".join(f"[orig{i}]" for i in range(len(originais)))
        filtros.append(f"[0:a:0]aresample={TAXA_AUDIO},aformat=channel_layouts=stereo,"
                       f"asetpts=PTS-STARTPTS,asplit={len(originais)}{ramos}")
        for i, (ini, fim, db) in enumerate(originais):
            atraso = round(ini * TAXA_AUDIO)
            filtros.append(
                f"[orig{i}]atrim=start={ini:.9f}:end={fim:.9f},asetpts=PTS-STARTPTS,"
                f"volume={db:g}dB,adelay={atraso}S:all=1[trecho{i}]"
            )
            entradas.append(f"[trecho{i}]")
    mix = (f"amix=inputs={len(entradas)}:duration=first:normalize=0," if originais else "")
    filtros.append("".join(entradas) + mix + f"alimiter=limit=0.97:level=0:latency=1,atrim=duration={dur}[audio]")
    return filtros


def cmd_renderizar(a):
    video, trilha = caminho(a.pasta, a.video), caminho(a.pasta, a.trilha)
    tema = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", a.pasta.name)
    saida = caminho(a.pasta, a.saida or f"{tema}_EDITADO.mp4")
    if saida.suffix.lower() != ".mp4" or saida in {video, trilha, caminho(a.pasta, "bruto.mp4")}:
        raise ValueError("Escolha um MP4 de saída distinto dos arquivos de entrada.")
    info = sondar_fluxos(video)
    d = duracao_video(info)
    if a.ate is not None:
        d = min(d, Fraction(str(a.ate)))
    ticks = round(d * TAXA_VIDEO)
    d = Fraction(ticks, TAXA_VIDEO)
    if d <= 0:
        raise ValueError("A duração de renderização precisa ser maior que zero.")
    if a.original and not any(f["codec_type"] == "audio" for f in info["streams"]):
        raise ValueError("--original requer áudio no vídeo de entrada.")
    info_trilha = sondar_fluxos(trilha)
    faixa = next((f for f in info_trilha["streams"] if f["codec_type"] == "audio"), None)
    if faixa is None:
        raise ValueError("A trilha precisa ter áudio.")
    dur_trilha = faixa.get("duration", info_trilha["format"].get("duration", "N/A"))
    disponivel = d if dur_trilha == "N/A" else Fraction(dur_trilha) - Fraction(str(a.inicio_trilha))
    audio = filtros_audio(d, disponivel, a)
    n = math.ceil(d * FPS)
    dur_ultimo = ticks - (n-1) * (TAXA_VIDEO // FPS)
    vf = (
        f"[0:v:0]setpts=PTS-STARTPTS,fps={FPS},tpad=stop=1:stop_mode=clone,"
        f"trim=end_frame={n},{filtro_base(a.cor)}[base];"
        "[1:v:0]settb=1/30,setpts=N,format=rgba[alfa];"
        "[base][alfa]overlay=alpha=straight:format=yuv444:eof_action=pass,format=yuv420p[video]"
    )
    # Os timestamps de apresentação ficam a 30 fps; o último pacote fecha na duração da fonte.
    duracao_pacote = f"setts=duration=if(eq(N\\,{n-1})\\,{dur_ultimo}\\,{TAXA_VIDEO // FPS})"
    print(f"Renderizando {n} quadros em {min(n, a.processos)} processos ({float(d):.3f} s).", flush=True)
    with tempfile.TemporaryDirectory(prefix="_sobrepor_", dir=saida.parent) as nome:
        tmp = Path(nome)
        alfa = clipe_alfa(a.pasta, tmp, n, a.processos)
        parcial = tmp / "composto.mp4"
        args = [
            "-filter_complex_threads", 2, "-i", video, "-i", alfa, "-ss", str(a.inicio_trilha), "-i", trilha,
            "-filter_complex", ";".join([vf, *audio]), "-map", "[video]", "-map", "[audio]",
            "-c:a", "aac", "-b:a", "192k", "-ar", TAXA_AUDIO,
            "-pix_fmt", "yuv420p", "-bf", 0, "-enc_time_base:v", f"1:{TAXA_VIDEO}",
            "-fps_mode:v", "passthrough", "-bsf:v", duracao_pacote,
            "-video_track_timescale", TAXA_VIDEO, "-movflags", "+faststart",
        ]
        nvenc = ["-c:v", "h264_nvenc", "-preset", "p6", "-tune", "hq", "-rc", "vbr", "-cq", "19", "-b:v", "0"]
        cpu = ["-c:v", "libx264", "-preset", "medium", "-crf", "19"]
        if tem_nvenc():
            try:
                ffmpeg("-y", *args, *nvenc, parcial)
            except RuntimeError as e:
                if not re.search(r"nvenc|cuda|nvidia", str(e), re.IGNORECASE):
                    raise
                print("NVENC indisponível nesta execução. Usando libx264.", flush=True)
                ffmpeg("-y", *args, *cpu, parcial)
        else:
            ffmpeg("-y", *args, *cpu, parcial)
        parcial.replace(saida)
    print(f"Vídeo composto em {saida}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    painel = sub.add_parser("painel", help="Compõe uma grade de conferência.")
    painel.add_argument("pasta", type=Path)
    painel.add_argument("--zonas", action="store_true")
    painel.add_argument("--tempos", nargs="+", type=segundos)
    painel.set_defaults(func=cmd_painel)

    render = sub.add_parser("renderizar", help="Compõe e codifica o vídeo.")
    render.add_argument("pasta", type=Path)
    render.add_argument("--video", required=True)
    render.add_argument("--trilha", required=True)
    render.add_argument("--inicio-trilha", type=segundos, default=0)
    render.add_argument("--volume-trilha", type=numero, default=0)
    render.add_argument("--original", type=trecho, action="append", default=[])
    render.add_argument("--cor", choices=["quente", "nenhuma"], default="nenhuma")
    render.add_argument("--saida")
    render.add_argument("--ate", type=segundos)
    render.add_argument("--processos", type=int, default=3)
    render.set_defaults(func=cmd_renderizar)

    capa = sub.add_parser("capa", help="Compõe capa.png no instante indicado.")
    capa.add_argument("pasta", type=Path)
    capa.add_argument("--t", type=segundos, required=True)
    capa.add_argument("--titulo", action="store_true", help="Envia titulo=1 ao modo capa do HTML.")
    capa.set_defaults(func=cmd_capa)

    a = ap.parse_args()
    a.pasta = a.pasta.resolve()
    if getattr(a, "processos", 1) < 1:
        ap.error("--processos precisa ser pelo menos 1.")
    try:
        a.func(a)
    except (OSError, ValueError, RuntimeError) as e:
        ap.exit(1, f"ERRO: {e}\n")


if __name__ == "__main__":
    mp.freeze_support()
    main()
