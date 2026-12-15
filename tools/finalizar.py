"""Exportação final: enquadramento, volume padronizado, legenda queimada e capítulos.

Uso:
  python tools/finalizar.py VIDEO_EDITADO.mp4 --preset aula  [--queimar] [--capitulos capitulos.txt]
  python tools/finalizar.py VIDEO_EDITADO.mp4 --preset reels [--enquadrar auto|rosto|centro|borrado] [--sem-legenda]

aula  -> 1920x1080, áudio -16 LUFS (YouTube/Moodle/Classroom), legenda .srt separada
         (ou queimada com --queimar), capítulos embutidos se houver capitulos.txt.
reels -> 1080x1920, 30 fps, áudio -14 LUFS, legenda dinâmica (.reels.ass) queimada.
         Se o vídeo não for vertical: "rosto" recorta seguindo seu rosto, "centro" recorta
         no meio, "borrado" encaixa o vídeo inteiro sobre um fundo desfocado.

capitulos.txt: uma linha por capítulo, "0:00 Introdução" / "3:15 Pipeline de 5 estágios".
Gera <nome>_FINAL.mp4 (aula) ou <nome>_REELS.mp4 (reels).
"""
from __future__ import annotations

import argparse
import json
import re
import tempfile
from pathlib import Path

from comum import FFMPEG, args_video, rodar, sondar, tc_curto


def medir_loudness(video: Path, alvo: float) -> dict | None:
    r = rodar([FFMPEG, "-hide_banner", "-i", str(video), "-vn", "-af",
               f"loudnorm=I={alvo}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"])
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    return json.loads(m.group(0)) if m else None


def filtro_loudness(video: Path, alvo: float) -> str:
    m = medir_loudness(video, alvo)
    if not m or m["input_i"] in ("-inf", "inf"):
        return f"loudnorm=I={alvo}:TP=-1.5:LRA=11"
    return (f"loudnorm=I={alvo}:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
            f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")


def centro_rosto(video: Path, dur: float) -> float | None:
    """Posição horizontal média do rosto (0-1), amostrando ~40 quadros."""
    import cv2
    import numpy as np

    cas = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    cap = cv2.VideoCapture(str(video))
    xs = []
    for k in range(40):
        cap.set(cv2.CAP_PROP_POS_MSEC, (k + 0.5) / 40 * dur * 1000)
        ok, q = cap.read()
        if not ok:
            continue
        esc = 640 / q.shape[1]
        g = cv2.cvtColor(cv2.resize(q, None, fx=esc, fy=esc), cv2.COLOR_BGR2GRAY)
        faces = cas.detectMultiScale(g, 1.1, 6, minSize=(40, 40))
        if len(faces):
            x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
            xs.append((x + w / 2) / g.shape[1])
    cap.release()
    return float(np.median(xs)) if len(xs) >= 5 else None


def caminho_filtro(p: Path) -> str:
    """Caminho seguro para usar dentro de um filtro do FFmpeg no Windows."""
    return str(p).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def metadados_capitulos(arq: Path, dur: float) -> Path:
    caps = []
    for linha in arq.read_text(encoding="utf-8-sig").splitlines():
        m = re.match(r"^\s*(?:(\d+):)?(\d{1,2}):(\d{2})\s+(.+)$", linha)
        if m:
            h, mi, s, titulo = m.groups()
            caps.append((int(h or 0) * 3600 + int(mi) * 60 + int(s), titulo.strip()))
    caps.sort()
    txt = ";FFMETADATA1\n"
    for k, (ini, tit) in enumerate(caps):
        fim = caps[k + 1][0] if k + 1 < len(caps) else int(dur)
        txt += f"[CHAPTER]\nTIMEBASE=1/1000\nSTART={ini * 1000}\nEND={fim * 1000}\ntitle={tit}\n"
    tmp = Path(tempfile.gettempdir()) / f"caps_{arq.stem}.txt"
    tmp.write_text(txt, encoding="utf-8")
    return tmp


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--preset", choices=["aula", "reels"], required=True)
    ap.add_argument("--queimar", action="store_true", help="(aula) queima a legenda no vídeo")
    ap.add_argument("--sem-legenda", action="store_true", help="(reels) não queimar legenda")
    ap.add_argument("--legenda", help="arquivo .ass específico (padrão: <nome>.aula.ass / <nome>.reels.ass)")
    ap.add_argument("--capitulos", help="(aula) arquivo de capítulos")
    ap.add_argument("--enquadrar", choices=["auto", "rosto", "centro", "borrado"], default="auto")
    ap.add_argument("--zoom", type=float, default=1.0,
                    help="(borrado) amplia o vídeo da frente e corta as laterais (ex.: 1.2)")
    ap.add_argument("--centro-y", type=float, default=0.5,
                    help="(borrado) altura do centro do vídeo da frente, 0=topo 1=base (ex.: 0.47 abre espaço p/ legenda)")
    ap.add_argument("--topicos", help="(reels) topicos.json: cartões numerados por tópico (gere antes com tools/topicos.py gerar)")
    ap.add_argument("--saida")
    a = ap.parse_args()

    video = Path(a.video).resolve()
    base = video.with_suffix("")
    info = sondar(video)
    W, H = (1920, 1080) if a.preset == "aula" else (1080, 1920)
    filtros: list[str] = []

    if a.preset == "aula":
        filtros.append(f"scale={W}:{H}:force_original_aspect_ratio=decrease:flags=lanczos,"
                       f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1")
        fps = min(info["fps"], 60)
    else:
        prop = info["largura"] / max(1, info["altura"])
        modo = a.enquadrar
        if modo == "auto":
            modo = "direto" if abs(prop - 9 / 16) < 0.02 else "rosto"
        if modo == "direto":
            filtros.append(f"scale={W}:{H}:flags=lanczos,setsar=1")
        elif modo == "borrado":
            filtros.append(f"split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                           f"boxblur=30:5,eq=brightness=-0.08[fundo];"
                           f"[b]scale={round(W * a.zoom / 2) * 2}:-2:flags=lanczos,crop={W}:ih[frente];"
                           f"[fundo][frente]overlay=(W-w)/2:H*{a.centro_y:.3f}-h/2,setsar=1")
        else:
            cx = centro_rosto(video, info["duracao"]) if modo == "rosto" else None
            if modo == "rosto":
                print(f"Rosto: {'x=%.2f' % cx if cx is not None else 'não encontrado, usando o centro'}")
            cx = 0.5 if cx is None else cx
            filtros.append(f"crop=ih*9/16:ih:max(0\\,min(iw-ih*9/16\\,iw*{cx:.3f}-ih*9/32)):0,"
                           f"scale={W}:{H}:flags=lanczos,setsar=1")
        fps = 30

    ass = Path(a.legenda) if a.legenda else Path(f"{base}.{a.preset}.ass")
    legenda = None
    if (a.preset == "aula" and a.queimar) or (a.preset == "reels" and not a.sem_legenda):
        if ass.exists():
            legenda = f"subtitles='{caminho_filtro(ass)}'"
        else:
            print(f"Aviso: legenda {ass.name} não encontrada; gere com tools/legendas.py")

    alvo = -16.0 if a.preset == "aula" else -14.0
    saida = Path(a.saida) if a.saida else video.with_name(
        f"{video.stem.replace('_EDITADO', '')}_{'FINAL' if a.preset == 'aula' else 'REELS'}.mp4")

    cmd = [FFMPEG, "-y", "-v", "error", "-stats", "-i", str(video)]
    caps = None
    if a.preset == "aula" and a.capitulos:
        caps = metadados_capitulos(Path(a.capitulos), info["duracao"])
        cmd += ["-i", str(caps), "-map_metadata", "1", "-map_chapters", "1"]
    grafo = f"[0:v]{','.join(filtros)}[vt0]"
    if a.topicos:
        if a.preset != "reels":
            print("Aviso: --topicos é para o preset reels; ignorado.")
            grafo += ";[vt0]null[vt]"
        else:
            from topicos import entradas_ffmpeg
            extra, ftop = entradas_ffmpeg(Path(a.topicos).resolve(), 1 + (1 if caps else 0))
            cmd += extra
            grafo += ";" + ";".join(ftop)
    else:
        grafo += ";[vt0]null[vt]"
    grafo += f";[vt]{legenda}[v]" if legenda else ";[vt]null[v]"
    cmd += ["-filter_complex", grafo, "-map", "[v]"]
    if info["tem_audio"]:
        cmd += ["-map", "0:a:0", "-af", filtro_loudness(video, alvo), "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
    cmd += args_video("alta") + ["-r", f"{fps:.3f}", "-movflags", "+faststart", str(saida)]
    rodar(cmd)

    if a.preset == "aula" and not a.queimar and Path(f"{base}.srt").exists():
        destino = saida.with_suffix(".srt")
        destino.write_text(Path(f"{base}.srt").read_text(encoding="utf-8"), encoding="utf-8")
    final = sondar(saida)
    print(f"OK: {saida.name}  {final['largura']}x{final['altura']}  {tc_curto(final['duracao'])}  "
          f"(áudio normalizado em {alvo:g} LUFS)")
    if a.preset == "reels" and final["duracao"] > 180:
        print("Aviso: Reels com mais de 3 min. Considere encurtar.")


if __name__ == "__main__":
    main()
