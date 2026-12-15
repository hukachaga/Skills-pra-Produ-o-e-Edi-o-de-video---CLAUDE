"""Funções compartilhadas pelos scripts de edição (FFmpeg, GPU, áudio, tempo)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# Saída do console em UTF-8 (acentos no Windows)
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass



GSAP = RAIZ / "tools" / "web" / "gsap-estudio.min.js"


def garantir_gsap(pasta_html: str | Path) -> None:
    """Se o index.html da pasta usa o GSAP do estúdio, copia tools/web/gsap-estudio.min.js para o lado dele
    (a animação continua offline e a prévia/renderização acham o arquivo pelo caminho relativo)."""
    pasta = Path(pasta_html)
    html = pasta / "index.html"
    destino = pasta / GSAP.name
    if not html.exists() or "gsap-estudio.min.js" not in html.read_text(encoding="utf-8", errors="ignore"):
        return
    if not destino.exists() or destino.stat().st_size != GSAP.stat().st_size:
        import shutil
        shutil.copy2(GSAP, destino)

def _achar_exe(nome: str) -> str:
    achado = shutil.which(nome)
    if achado:
        return achado
    candidato = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links" / f"{nome}.exe"
    if candidato.exists():
        return str(candidato)
    sys.exit(f"ERRO: '{nome}' não encontrado. Instale com: winget install Gyan.FFmpeg")


FFMPEG = _achar_exe("ffmpeg")
FFPROBE = _achar_exe("ffprobe")


def preparar_cuda() -> None:
    """Coloca as DLLs do CUDA (cuBLAS/cuDNN instaladas via pip) no caminho de busca do Windows."""
    try:
        import nvidia  # type: ignore
    except ImportError:
        return
    for base in getattr(nvidia, "__path__", []):
        for sub in ("cublas", "cudnn", "cuda_nvrtc"):
            pasta = Path(base) / sub / "bin"
            if pasta.is_dir():
                os.environ["PATH"] = str(pasta) + os.pathsep + os.environ.get("PATH", "")
                if hasattr(os, "add_dll_directory"):
                    os.add_dll_directory(str(pasta))


def rodar(cmd: list[str], silencioso: bool = True) -> subprocess.CompletedProcess:
    """Executa um comando; em caso de erro, mostra o final do stderr e encerra."""
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print("ERRO ao executar:", " ".join(cmd[:6]), "...", file=sys.stderr)
        print(r.stderr[-3000:], file=sys.stderr)
        sys.exit(r.returncode)
    if not silencioso and r.stdout:
        print(r.stdout)
    return r


def sondar(caminho: str | Path) -> dict:
    """Informações do vídeo: duração, largura, altura, fps, se tem áudio."""
    r = rodar([FFPROBE, "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(caminho)])
    info = json.loads(r.stdout)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    fps = 30.0
    if v and v.get("avg_frame_rate", "0/0") != "0/0":
        n, d = v["avg_frame_rate"].split("/")
        fps = float(n) / float(d) if float(d) else 30.0
    rot = 0
    if v:
        for sd in v.get("side_data_list", []) or []:
            if "rotation" in sd:
                rot = int(sd["rotation"])
    w, h = (v["width"], v["height"]) if v else (0, 0)
    if abs(rot) in (90, 270):
        w, h = h, w
    return {
        "duracao": float(info["format"].get("duration", 0)),
        "largura": w,
        "altura": h,
        "fps": fps,
        "tem_audio": a is not None,
        "taxa_audio": int(a["sample_rate"]) if a else 0,
    }


def carregar_audio(caminho: str | Path, taxa: int = 16000):
    """Decodifica o áudio em mono float32 (numpy) na taxa pedida."""
    import numpy as np

    r = subprocess.run(
        [FFMPEG, "-v", "error", "-i", str(caminho), "-vn", "-ac", "1", "-ar", str(taxa), "-f", "f32le", "-"],
        capture_output=True,
    )
    if r.returncode != 0:
        sys.exit("ERRO ao decodificar áudio: " + r.stderr.decode("utf-8", "replace")[-2000:])
    return np.frombuffer(r.stdout, dtype=np.float32), taxa


def envelope_db(audio, taxa: int, janela_s: float = 0.01):
    """Energia em dB a cada 10 ms (para achar o fim/início real da fala)."""
    import numpy as np

    n = max(1, int(taxa * janela_s))
    blocos = len(audio) // n
    if blocos == 0:
        return np.array([-100.0]), janela_s
    rms = np.sqrt(np.mean(audio[: blocos * n].reshape(blocos, n) ** 2, axis=1) + 1e-12)
    return 20 * np.log10(rms + 1e-9), janela_s


def tc(seg: float, sep: str = ",") -> str:
    """Segundos -> 00:00:00,000 (SRT)."""
    seg = max(0.0, seg)
    ms = int(round(seg * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def tc_curto(seg: float) -> str:
    """Segundos -> M:SS ou H:MM:SS (capítulos)."""
    seg = int(seg)
    h, r = divmod(seg, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def ler_json(p: str | Path) -> dict:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def salvar_json(p: str | Path, dados) -> None:
    Path(p).write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def tem_nvenc() -> bool:
    r = subprocess.run([FFMPEG, "-hide_banner", "-encoders"], capture_output=True, text=True)
    return "h264_nvenc" in r.stdout


def args_video(qualidade: str = "alta") -> list[str]:
    """Codificador H.264: NVENC (GPU) se existir, senão libx264."""
    if tem_nvenc():
        cq = {"alta": "19", "intermediario": "17"}.get(qualidade, "19")
        return ["-c:v", "h264_nvenc", "-preset", "p6", "-tune", "hq", "-rc", "vbr", "-cq", cq,
                "-b:v", "0", "-profile:v", "high", "-pix_fmt", "yuv420p"]
    crf = {"alta": "19", "intermediario": "16"}.get(qualidade, "19")
    return ["-c:v", "libx264", "-preset", "medium", "-crf", crf, "-pix_fmt", "yuv420p"]
