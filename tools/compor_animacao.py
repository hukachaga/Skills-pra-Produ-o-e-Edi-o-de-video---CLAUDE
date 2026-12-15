"""Aula com animação: insere painéis animados ao lado do rosto do professor nos momentos-chave da aula.

Pasta de trabalho: <pasta da aula>\\insercoes\\ com
  momentos.json   {"video": "../<nome>_EDITADO.mp4", "momentos": [{"id": "m01", "ini": 83.2, "fim": 112.0,
                   "titulo": "Gargalo de von Neumann", "ideia": "..."}]}   (tempos do vídeo EDITADO)
  index.html      motor de painéis (referência da skill aula-com-animacao), com um MOMENTO por id
  img\\            imagens usadas nos painéis (img/x.png)

Layouts:
  h (16:9, 1920x1080): fora dos momentos, o vídeo original intacto. No momento: rosto à esquerda (768 px) +
                       painel à direita (1152x1080), com transição de 0,4 s.
  v (9:16, 1080x1920): painel/tela em cima (1080x1160), rosto embaixo (1080x760), legenda na emenda.

Subcomandos (sempre com .venv\\Scripts\\python.exe, a partir da raiz do estúdio):
  enquadrar VIDEO [--pasta INSERCOES]
      Detecta se o rosto vem de uma câmera cheia ("camera") ou de uma webcam no canto ("webcam": círculo ou
      retângulo) e grava enquadramento.json + capturas\\enquadramento.png (confira e corrija à mão se precisar).
  sincronizar INSERCOES
      Lê momentos.json + <video>.palavras.json, confere os momentos e grava os TEMPOS no index.html
      (cada momento com as palavras que o professor diz -> M("palavra") na animação).
  painel INSERCOES --formato h|v [--zonas]
      Quadros FINAIS compostos (vídeo + rosto + painel), 3 por momento -> capturas\\painel_<f>.png (crítico visual).
  renderizar INSERCOES --formato h|v [--finalizar] [--queimar] [--capitulos X] [--correcoes X]
      Renderiza os painéis (Playwright quadro a quadro), compõe o vídeo inteiro (NVENC, áudio original intacto)
      -> <nome>_ANIMADA_<H|V>.mp4. Com --finalizar: legenda + finalizar.py
      -> <nome>_HORIZONTAL.mp4 (-16 LUFS, .srt) ou <nome>_VERTICAL.mp4 (-14 LUFS, legenda dinâmica queimada).
"""
from __future__ import annotations

import argparse
import json
import math
import multiprocessing as mp
import re
import shutil
import subprocess
import sys
import time
from fractions import Fraction
from pathlib import Path

from comum import FFMPEG, FFPROBE, RAIZ, args_video, garantir_gsap, ler_json, rodar, salvar_json, sondar

MARCA = re.compile(r"/\*TEMPOS\*/.*?/\*FIM-TEMPOS\*/", re.S)
TRANS = 0.4                       # transição de entrada/saída do painel (s) — igual ao TRANSICAO do motor
LAYOUT = {
    "h": {"saida": (1920, 1080), "painel": (1152, 1080), "painel_xy": (768, 0), "rosto": (768, 1080), "rosto_xy": (0, 0)},
    "v": {"saida": (1080, 1920), "painel": (1080, 1160), "painel_xy": (0, 0), "rosto": (1080, 760), "rosto_xy": (0, 1160)},
}
ALTURA_LEGENDA_V = 0.63           # legenda dinâmica do vertical na emenda painel/rosto
ESCALA_MAX_WEBCAM = 1.7           # ampliação máxima da webcam pequena (acima disso fica borrado)


# ----------------------------------------------------------------------------- utilidades
def fps_texto(video: Path) -> str:
    r = rodar([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=avg_frame_rate,r_frame_rate",
               "-of", "json", str(video)])
    s = json.loads(r.stdout)["streams"][0]
    fr = s.get("avg_frame_rate") or s.get("r_frame_rate")
    if not fr or fr == "0/0":
        fr = s.get("r_frame_rate", "30/1")
    f = Fraction(fr).limit_denominator(1001)
    return f"{f.numerator}/{f.denominator}"


def video_de(pasta: Path) -> Path:
    m = ler_json(pasta / "momentos.json")
    return (pasta / m["video"]).resolve()


def ler_quadro(video: Path, t: float, w: int, h: int):
    import numpy as np

    r = subprocess.run([FFMPEG, "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
                        "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True)
    if r.returncode != 0 or len(r.stdout) < w * h * 3:
        sys.exit(f"ERRO ao ler o quadro em {t:.2f} s: " + r.stderr.decode("utf-8", "replace")[-500:])
    return np.frombuffer(r.stdout[: w * h * 3], np.uint8).reshape(h, w, 3).copy()


def suave(k: float) -> float:
    k = min(1.0, max(0.0, k))
    return k * k * (3 - 2 * k)


# ----------------------------------------------------------------------------- enquadrar
def detectar_rostos(video: Path, info: dict) -> list[tuple[float, float, float, float]]:
    import cv2

    # alt2 em 1280 px: acha o rosto pequeno da webcam do OBS (~90 px) em 100% das amostras; em 640 px, só ~30%
    cas = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_alt2.xml")
    W, dur = info["largura"], info["duracao"]
    n = int(min(1200, max(48, dur / 0.75)))
    cap = cv2.VideoCapture(str(video))
    achados = []
    for k in range(n):
        t = (k + 0.5) / n * dur
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, q = cap.read()
        if not ok:
            continue
        esc = min(1.0, 1280 / W)
        g = cv2.equalizeHist(cv2.cvtColor(cv2.resize(q, None, fx=esc, fy=esc, interpolation=cv2.INTER_AREA),
                                          cv2.COLOR_BGR2GRAY))
        faces = cas.detectMultiScale(g, 1.08, 5, minSize=(int(40 * esc), int(40 * esc)))
        if len(faces):
            x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
            achados.append((t, (x + w / 2) / esc, (y + h / 2) / esc, h / esc))
    cap.release()
    return achados, n


def achar_webcam(video: Path, info: dict, cx: float, cy: float, fh: float) -> dict:
    """Procura a borda da webcam (círculo do OBS) perto do rosto; se não achar, um retângulo pela diferença de quadros."""
    import cv2
    import numpy as np

    W, H, dur = info["largura"], info["altura"], info["duracao"]
    lado = int(min(W, H, 6 * fh))
    x0, y0 = int(max(0, min(W - lado, cx - lado / 2))), int(max(0, min(H - lado, cy - lado / 2)))
    cap = cv2.VideoCapture(str(video))
    quadros, dif = [], np.zeros((lado, lado), np.float32)
    for k in range(12):
        cap.set(cv2.CAP_PROP_POS_MSEC, (k + 0.5) / 12 * dur * 1000)
        ok, a = cap.read()
        for _ in range(8):
            ok2, b = cap.read()
        if not (ok and ok2):
            continue
        ra, rb = a[y0:y0 + lado, x0:x0 + lado], b[y0:y0 + lado, x0:x0 + lado]
        quadros.append(ra)
        d = cv2.absdiff(cv2.cvtColor(ra, cv2.COLOR_BGR2GRAY), cv2.cvtColor(rb, cv2.COLOR_BGR2GRAY))
        dif = np.maximum(dif, cv2.GaussianBlur(d.astype(np.float32), (9, 9), 0))
    cap.release()
    mediana = np.median(np.stack(quadros), axis=0).astype(np.uint8)
    cinza = cv2.GaussianBlur(cv2.cvtColor(mediana, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    circ = cv2.HoughCircles(cinza, cv2.HOUGH_GRADIENT, dp=1.2, minDist=fh / 4, param1=120, param2=35,
                            minRadius=int(1.2 * fh), maxRadius=int(min(lado / 2, 2.6 * fh)))
    fx, fy = cx - x0, cy - y0
    if circ is not None:
        # HoughCircles devolve em ordem de votos: o 1º candidato compatível com o rosto é a borda mais nítida
        cand = [c for c in circ[0] if math.hypot(c[0] - fx, c[1] - fy) < c[2] * 0.6]
        if cand:
            c = cand[0]
            r = float(c[2])
            return {"forma": "circulo", "cx": round(x0 + float(c[0]), 1), "cy": round(y0 + float(c[1]), 1), "r": round(r, 1),
                    "x": round(x0 + float(c[0]) - r), "y": round(y0 + float(c[1]) - r), "w": round(2 * r), "h": round(2 * r),
                    "metodo": "borda do círculo"}
    # retângulo: área que muda de um quadro para o outro (a pessoa se mexe; o slide fica parado)
    m = (dif > 6).astype(np.uint8) * 255
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
    n, rot, est, _ = cv2.connectedComponentsWithStats(m)
    k = rot[int(min(lado - 1, fy)), int(min(lado - 1, fx))]
    if k > 0 and est[k, cv2.CC_STAT_AREA] > (1.5 * fh) ** 2:
        x, y, w, h = (int(v) for v in est[k, :4])
        return {"forma": "retangulo", "x": x0 + x, "y": y0 + y, "w": w, "h": h, "metodo": "movimento (confira!)"}
    r = 1.6 * fh
    return {"forma": "circulo", "cx": round(cx, 1), "cy": round(cy, 1), "r": round(r, 1), "x": round(cx - r),
            "y": round(cy - r), "w": round(2 * r), "h": round(2 * r), "metodo": "estimativa pelo rosto (confira!)"}


def suavizar(amostras: list) -> list:
    """Mediana móvel (5) + média móvel (5) nas posições do rosto."""
    import numpy as np

    if len(amostras) < 5:
        return amostras
    a = np.array(amostras, float)
    out = a.copy()
    for col in (1, 2, 3):
        med = np.array([np.median(a[max(0, i - 2):i + 3, col]) for i in range(len(a))])
        out[:, col] = np.convolve(np.pad(med, 2, mode="edge"), np.ones(5) / 5, mode="valid")
    return [[round(float(v), 2) for v in linha] for linha in out]


def cmd_enquadrar(a) -> None:
    import cv2
    import numpy as np

    video = Path(a.video).resolve()
    pasta = Path(a.pasta).resolve() if a.pasta else video.parent / "insercoes"
    (pasta / "capturas").mkdir(parents=True, exist_ok=True)
    info = sondar(video)
    W, H = info["largura"], info["altura"]
    achados, n = detectar_rostos(video, info)
    enq = {"video": video.name, "largura": W, "altura": H}
    if len(achados) < 0.3 * n:
        enq["tipo"] = "sem-rosto"
        print(f"Rosto em só {len(achados)}/{n} amostras: tipo 'sem-rosto' (o painel entra sobre a tela desfocada).")
    else:
        arr = np.array(achados)
        mx, my = np.median(arr[:, 1]), np.median(arr[:, 2])
        perto = arr[np.hypot(arr[:, 1] - mx, arr[:, 2] - my) < 0.12 * W]   # descarta rostos de fotos nos slides
        fh = float(np.median(perto[:, 3]))
        enq["rosto_altura"] = round(fh, 1)
        grande = arr[:, 3] >= 0.18 * H                 # rosto grande = cena de câmera cheia
        pequeno = arr[:, 3] < 0.12 * H                 # rosto pequeno = webcam no canto da tela
        if grande.sum() >= 0.15 * len(arr) and pequeno.sum() >= 0.15 * len(arr):
            enq["tipo"] = "misto"
            cam, web = arr[grande], arr[pequeno]
            mxw, myw = np.median(web[:, 1]), np.median(web[:, 2])
            web = web[np.hypot(web[:, 1] - mxw, web[:, 2] - myw) < 0.12 * W]
            enq["rosto"] = suavizar(cam.tolist())
            enq["webcam"] = achar_webcam(video, info, float(np.median(web[:, 1])), float(np.median(web[:, 2])),
                                         float(np.median(web[:, 3])))
            # cena de cada amostra (1 = câmera cheia, 0 = tela + webcam) para o compositor escolher o recorte
            enq["cenas"] = [[round(float(t), 2), int(h >= 0.18 * H)] for t, _, _, h in arr if h >= 0.18 * H or h < 0.12 * H]
            w = enq["webcam"]
            print(f"Misto: câmera cheia em {int(grande.sum())} amostras, webcam {w['forma']} {w['w']}x{w['h']} em "
                  f"({w['x']},{w['y']}) em {int(pequeno.sum())} amostras — {w['metodo']}")
        elif fh < 0.25 * H:
            enq["tipo"] = "webcam"
            enq["webcam"] = achar_webcam(video, info, float(np.median(perto[:, 1])), float(np.median(perto[:, 2])), fh)
            w = enq["webcam"]
            print(f"Webcam no canto: {w['forma']} {w['w']}x{w['h']} em ({w['x']},{w['y']}) — {w['metodo']}")
        else:
            enq["tipo"] = "camera"
            enq["rosto"] = suavizar(perto.tolist())
            print(f"Câmera cheia: rosto com ~{fh:.0f} px de altura, {len(perto)} amostras.")
    salvar_json(pasta / "enquadramento.json", enq)

    # conferência visual: quadro do meio com a detecção + prévia dos dois layouts (painel de exemplo cinza)
    q = ler_quadro(video, info["duracao"] / 2, W, H)
    marc = q.copy()
    if enq["tipo"] in ("webcam", "misto"):
        w = enq["webcam"]
        if w["forma"] == "circulo":
            cv2.circle(marc, (int(w["cx"]), int(w["cy"])), int(w["r"]), (0, 255, 255), 4)
        else:
            cv2.rectangle(marc, (w["x"], w["y"]), (w["x"] + w["w"], w["y"] + w["h"]), (0, 255, 255), 4)
    elif enq["tipo"] == "camera":
        for t, x, y, h in enq["rosto"][:: max(1, len(enq["rosto"]) // 30)]:
            cv2.circle(marc, (int(x), int(y)), int(h / 2), (0, 255, 255), 2)
    imgs = [cv2.resize(marc, (960, int(960 * H / W)))]
    comp = Compositor(enq, info)
    for f in ("h", "v"):
        if f == "v" and enq["tipo"] == "sem-rosto":
            continue
        pw, ph = LAYOUT[f]["painel"]
        pain = np.full((ph, pw, 3), 90, np.uint8)
        cv2.putText(pain, f"PAINEL {pw}x{ph}", (40, ph // 2), cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 255, 255), 3)
        out = comp.compor(f, q, info["duracao"] / 2, pain, 1.0)
        imgs.append(cv2.resize(out, (960, int(960 * out.shape[0] / out.shape[1]))) if f == "h"
                    else cv2.resize(out, (int(540 * out.shape[1] / out.shape[0] * 2), 1080)))
    alt = max(i.shape[0] for i in imgs)
    folha = np.hstack([np.vstack([i, np.full((alt - i.shape[0], i.shape[1], 3), 30, np.uint8)]) for i in imgs])
    destino = pasta / "capturas" / "enquadramento.png"
    cv2.imencode(".png", folha)[1].tofile(str(destino))
    print(f"OK: {pasta / 'enquadramento.json'}\n    {destino} (confira a detecção e os dois layouts)")


# ----------------------------------------------------------------------------- composição
class Compositor:
    def __init__(self, enq: dict, info: dict):
        self.enq, self.W, self.H = enq, info["largura"], info["altura"]
        self.tipo = enq["tipo"]
        self._mascaras: dict = {}
        self._fundos: dict = {}
        if self.tipo in ("camera", "misto"):
            import numpy as np
            r = np.array(enq["rosto"], float)
            self.rt, self.rx, self.ry, self.rh = r[:, 0], r[:, 1], r[:, 2], r[:, 3]
        if self.tipo == "misto":
            self.ct = [x[0] for x in enq["cenas"]]
            self.cc = [x[1] for x in enq["cenas"]]

    def camera_em(self, t: float) -> bool:
        """Cena de câmera cheia no instante t? (tipo misto: amostra mais próxima; demais tipos: fixo)."""
        if self.tipo != "misto":
            return self.tipo == "camera"
        import bisect
        i = bisect.bisect_left(self.ct, t)
        cands = [j for j in (i - 1, i) if 0 <= j < len(self.ct)]
        return bool(self.cc[min(cands, key=lambda j: abs(self.ct[j] - t))])

    # --- peças
    def fundo_borrado(self, frame, w: int, h: int, escurecer: float = 0.5, t: float | None = None):
        """Fundo desfocado e escurecido. Recalculado só 6x por segundo (quase não muda): economiza ~14 ms/quadro."""
        import cv2
        import numpy as np

        chave, balde = (w, h, escurecer), None if t is None else int(t * 6)
        guardado = self._fundos.get(chave)
        if guardado is not None and balde is not None and guardado[0] == balde:
            return guardado[1].copy()
        s = max(w / self.W, h / self.H) / 8
        peq = cv2.resize(frame, (max(2, int(self.W * s)), max(2, int(self.H * s))), interpolation=cv2.INTER_NEAREST)
        peq = cv2.convertScaleAbs(cv2.GaussianBlur(peq, (0, 0), 6), alpha=escurecer)
        grande = cv2.resize(peq, (int(self.W * s * 8) + 2, int(self.H * s * 8) + 2), interpolation=cv2.INTER_LINEAR)
        y0, x0 = (grande.shape[0] - h) // 2, (grande.shape[1] - w) // 2
        out = np.ascontiguousarray(grande[y0:y0 + h, x0:x0 + w])
        self._fundos[chave] = (balde, out)
        return out.copy()

    def mascara(self, w: int, h: int, forma: str):
        import cv2
        import numpy as np

        chave = (w, h, forma)
        if chave not in self._mascaras:
            g = 4   # super-amostragem para borda suave
            m = np.zeros((h * g, w * g), np.uint8)
            if forma == "circulo":
                cv2.ellipse(m, (w * g // 2, h * g // 2), (w * g // 2 - g, h * g // 2 - g), 0, 0, 360, 255, -1)
            else:
                r = int(min(w, h) * 0.08) * g
                cv2.rectangle(m, (r, 0), (w * g - r, h * g), 255, -1)
                cv2.rectangle(m, (0, r), (w * g, h * g - r), 255, -1)
                for cx, cy in ((r, r), (w * g - r, r), (r, h * g - r), (w * g - r, h * g - r)):
                    cv2.circle(m, (cx, cy), r, 255, -1)
            m = cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
            anel = np.clip(m - cv2.erode(m, np.ones((7, 7), np.uint8)), 0, 1)
            self._mascaras[chave] = (m, np.ascontiguousarray(1 - m), anel[..., None])
        return self._mascaras[chave]

    def rosto_em(self, t: float):
        import numpy as np

        return (float(np.interp(t, self.rt, self.rx)), float(np.interp(t, self.rt, self.ry)),
                float(np.interp(t, self.rt, self.rh)))

    def vista_rosto(self, frame, t: float, w: int, h: int, alto: float = 0.5):
        """Recorte do rosto para uma área w x h."""
        import cv2
        import numpy as np

        if self.camera_em(t):
            cx, cy, fh = self.rosto_em(t)
            asp = w / h
            ch = min(self.H, max(h / 1.15, 3.4 * fh))
            cw = ch * asp
            if cw > self.W:
                cw, ch = self.W, self.W / asp
            x0 = int(max(0, min(self.W - cw, cx - cw / 2)))
            y0 = int(max(0, min(self.H - ch, cy - 0.42 * ch)))
            rec = frame[y0:y0 + int(ch), x0:x0 + int(cw)]
            return cv2.resize(rec, (w, h), interpolation=cv2.INTER_AREA if cw >= w else cv2.INTER_CUBIC)
        # webcam pequena: cartão (círculo/retângulo) ampliado sobre o fundo desfocado
        wc = self.enq["webcam"]
        fundo = self.fundo_borrado(frame, w, h, 0.45, t)
        x, y, bw, bh = int(wc["x"]), int(wc["y"]), int(wc["w"]), int(wc["h"])
        x, y = max(0, x), max(0, y)
        rec = frame[y:y + bh, x:x + bw]
        bh, bw = rec.shape[:2]
        s = min(ESCALA_MAX_WEBCAM, 0.86 * w / bw, 0.86 * h / bh)
        nw, nh = int(bw * s), int(bh * s)
        rec = cv2.resize(rec, (nw, nh), interpolation=cv2.INTER_CUBIC if s > 1 else cv2.INTER_AREA)
        m, inv, anel = self.mascara(nw, nh, wc["forma"])
        px, py = (w - nw) // 2, int((h - nh) * alto)
        fundo[py:py + nh, px:px + nw] = cv2.blendLinear(rec, fundo[py:py + nh, px:px + nw], m, inv)
        if wc["forma"] == "circulo":   # borda clara do cartão
            cv2.ellipse(fundo, (px + nw // 2, py + nh // 2), (nw // 2 - 2, nh // 2 - 2), 0, 0, 360, (235, 235, 235), 4, cv2.LINE_AA)
        else:
            area = fundo[py:py + nh, px:px + nw].astype(np.float32)
            fundo[py:py + nh, px:px + nw] = (area * (1 - anel * 0.85) + 255 * anel * 0.85).astype(np.uint8)
        return fundo

    def tela_vertical(self, frame, t: float | None = None):
        """Parte de cima do vertical fora dos momentos: a tela (slide) inteira, com a webcam apagada (desfocada)."""
        import cv2
        import numpy as np

        pw, ph = LAYOUT["v"]["painel"]
        fundo = self.fundo_borrado(frame, pw, ph, 0.4, t)
        nh = int(pw * self.H / self.W)
        tela = cv2.resize(frame, (pw, nh), interpolation=cv2.INTER_AREA)
        if self.tipo == "webcam":   # apaga a webcam original (o rosto já aparece embaixo): reduz e amplia = desfoque barato
            wc, e = self.enq["webcam"], pw / self.W
            x, y = max(0, int((wc["x"] - 6) * e)), max(0, int((wc["y"] - 6) * e))
            reg = tela[y:y + int((wc["h"] + 12) * e), x:x + int((wc["w"] + 12) * e)]
            rh, rw = reg.shape[:2]
            peq = cv2.GaussianBlur(cv2.resize(reg, (max(2, rw // 12), max(2, rh // 12)), interpolation=cv2.INTER_AREA), (0, 0), 1.5)
            borrado = cv2.resize(peq, (rw, rh), interpolation=cv2.INTER_LINEAR)
            if wc["forma"] == "circulo":   # só dentro do círculo (sem "quadrado borrado" sobre o slide)
                m = self._mascaras.get(("apagar", rw, rh))
                if m is None:
                    m = np.zeros((rh, rw), np.uint8)
                    cv2.ellipse(m, (rw // 2, rh // 2), (rw // 2, rh // 2), 0, 0, 360, 255, -1, cv2.LINE_AA)
                    self._mascaras[("apagar", rw, rh)] = m = m > 0
                reg[m] = borrado[m]
            else:
                tela[y:y + rh, x:x + rw] = borrado
        y0 = 270 + (830 - nh) // 2
        fundo[y0:y0 + nh] = tela
        return fundo

    # --- quadro final
    def compor(self, formato: str, frame, t: float, painel, k: float):
        import cv2
        import numpy as np

        L = LAYOUT[formato]
        W, H = L["saida"]
        if formato == "h":
            if k <= 0:
                return frame
            if self.tipo == "sem-rosto":
                alvo = self.fundo_borrado(frame, W, H, 0.45, t)
                pw, ph = L["painel"]
                x0 = (W - pw) // 2
                alvo[:, x0:x0 + pw] = painel
            else:
                alvo = np.empty((H, W, 3), np.uint8)
                rw, rh = L["rosto"]
                alvo[:, :rw] = self.vista_rosto(frame, t, rw, rh)
                alvo[:, rw:] = painel
            return alvo if k >= 1 else cv2.addWeighted(frame, 1 - k, alvo, k, 0)
        # vertical
        rw, rh = L["rosto"]
        pw, ph = L["painel"]
        out = np.empty((H, W, 3), np.uint8)
        if self.camera_em(t):
            rosto = self.vista_rosto(frame, t, rw, rh)
            if k >= 1:
                out[:ph], out[ph:] = painel, rosto
                return out
            cheio = self.vista_rosto(frame, t, W, H)
            if k <= 0:
                return cheio
            out[:ph], out[ph:] = painel, rosto
            return cv2.addWeighted(cheio, 1 - k, out, k, 0)
        # cartão do rosto logo abaixo da legenda (longe da descrição do Instagram, que começa em y=1440)
        out[ph:] = self.vista_rosto(frame, t, rw, rh, alto=0.3)
        if k >= 1:
            out[:ph] = painel
        else:
            tela = self.tela_vertical(frame, t)
            out[:ph] = tela if k <= 0 or painel is None else cv2.addWeighted(tela, 1 - k, painel, k, 0)
        return out


def fator(momentos: list[dict], t: float):
    """(momento ativo, k da transição) no instante t."""
    for m in momentos:
        if m["ini"] - TRANS <= t < m["fim"] + TRANS:
            if t < m["ini"]:
                return m, suave((t - (m["ini"] - TRANS)) / TRANS)
            if t > m["fim"]:
                return m, suave(1 - (t - m["fim"]) / TRANS)
            return m, 1.0
    return None, 0.0


# ----------------------------------------------------------------------------- sincronizar
def cmd_sincronizar(a) -> None:
    pasta = Path(a.pasta).resolve()
    dados = ler_json(pasta / "momentos.json")
    video = video_de(pasta)
    pal_arq = video.with_suffix(".palavras.json")
    if not pal_arq.exists():
        sys.exit(f"ERRO: falta {pal_arq.name} (gerado pelo jump-cutter/renderizar_cortes.py).")
    palavras = [w for s in ler_json(pal_arq)["segmentos"] for w in s["palavras"]]
    info = sondar(video)
    ms = sorted(dados["momentos"], key=lambda m: m["ini"])
    problemas = []
    for i, m in enumerate(ms):
        d = m["fim"] - m["ini"]
        if d < 6 or d > 60:
            problemas.append(f"{m['id']}: {d:.1f} s (o ideal é 10 a 40 s)")
        if m["ini"] < TRANS or m["fim"] > info["duracao"] - TRANS:
            problemas.append(f"{m['id']}: encosta no início/fim do vídeo")
        if i and m["ini"] - ms[i - 1]["fim"] < 2 * TRANS + 1.0:
            problemas.append(f"{m['id']}: menos de {2 * TRANS + 1:.1f} s depois de {ms[i - 1]['id']} (junte os dois ou afaste)")
    print(f"Vídeo: {video.name} ({info['duracao']:.1f} s)\n")
    tempos = {"video": dados["video"].replace("\\", "/"), "total": round(info["duracao"], 3), "fps": round(info["fps"], 3), "momentos": []}
    for m in ms:
        ws = [w for w in palavras if m["ini"] - 0.05 <= w["inicio"] < m["fim"]]
        tempos["momentos"].append({"id": m["id"], "titulo": m.get("titulo", m["id"]), "ini": m["ini"], "fim": m["fim"],
                                   "palavras": [{"w": w["palavra"], "i": round(w["inicio"] - m["ini"], 3),
                                                 "f": round(w["fim"] - m["ini"], 3)} for w in ws]})
        txt = " ".join(w["palavra"] for w in ws)
        print(f"  {m['id']} {m['ini']:7.1f}–{m['fim']:7.1f} s ({m['fim'] - m['ini']:4.1f} s, {len(ws)} palavras) {m.get('titulo', '')}")
        print(f"       começa: \"{' '.join(txt.split()[:10])}…\"\n       termina: \"…{' '.join(txt.split()[-10:])}\"")
    html = pasta / "index.html"
    garantir_gsap(pasta)
    if html.exists():
        t = html.read_text(encoding="utf-8")
        if not MARCA.search(t):
            sys.exit("ERRO: o index.html não tem os marcadores /*TEMPOS*/…/*FIM-TEMPOS*/.")
        html.write_text(MARCA.sub(lambda _: "/*TEMPOS*/" + json.dumps(tempos, ensure_ascii=False) + "/*FIM-TEMPOS*/", t),
                        encoding="utf-8")
        ids = set(re.findall(r'\bid:\s*"(m\d+)"', t))
        falta = [m["id"] for m in ms if m["id"] not in ids]
        if falta:
            print(f"\nAviso: index.html ainda sem animação para {', '.join(falta)}.")
    salvar_json(pasta / "tempos.json", tempos)
    print(f"\nOK: TEMPOS gravados ({len(ms)} momentos, {sum(m['fim'] - m['ini'] for m in ms):.0f} s de painel).")
    if problemas:
        print("Atenção:\n  " + "\n  ".join(problemas))


# ----------------------------------------------------------------------------- Playwright
def abrir(pw, pasta: Path, formato: str):
    W, H = LAYOUT[formato]["painel"]
    nav = pw.chromium.launch(args=["--disable-gpu-vsync", "--font-render-hinting=none"])
    pag = nav.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
    erros: list[str] = []
    pag.on("pageerror", lambda e: erros.append(str(e)))
    pag.on("console", lambda m: erros.append(m.text) if m.type == "error" else None)
    garantir_gsap(pasta)
    pag.goto((pasta / "index.html").resolve().as_uri() + f"?render=1&formato={formato}")
    pag.wait_for_function("window.__pronto !== undefined")
    pag.evaluate("window.__pronto")
    return nav, pag, erros


def info_paineis(pasta: Path, formato: str) -> dict:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        nav, pag, erros = abrir(pw, pasta, formato)
        info = pag.evaluate("window.__info")
        nav.close()
    if erros:
        sys.exit("ERRO de JavaScript nos painéis:\n  " + "\n  ".join(erros[:10]))
    if info["sem_animacao"]:
        sys.exit(f"ERRO: momentos sem animação no index.html: {', '.join(info['sem_animacao'])}")
    return info


def _render_momento(args) -> tuple[str, str]:
    pasta, formato, m, fps, destino, qualidade = args
    from playwright.sync_api import sync_playwright

    n = math.ceil((m["fim"] - m["ini"] + 2 * TRANS) * float(Fraction(fps))) + 2
    cmd = [FFMPEG, "-y", "-v", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", fps, "-i", "-",
           *args_video("intermediario"), "-r", fps, str(destino)]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    with sync_playwright() as pw:
        nav, pag, erros = abrir(pw, Path(pasta), formato)
        for j in range(n):
            pag.evaluate(f"window.__render({m['ini'] - TRANS + j / float(Fraction(fps))})")
            enc.stdin.write(pag.screenshot(type="jpeg", quality=qualidade))
        nav.close()
    enc.stdin.close()
    if enc.wait() != 0:
        return m["id"], "ERRO no NVENC: " + enc.stderr.read().decode("utf-8", "replace")[-800:]
    return m["id"], "; ".join(erros[:3])


class LeitorPainel:
    """Lê sequencialmente os quadros do clipe de painel de um momento."""

    def __init__(self, arq: Path, w: int, h: int):
        self.w, self.h, self.i, self.ult = w, h, -1, None
        # stderr descartado: ao trocar de momento o leitor fecha antes do fim do clipe ("Broken pipe" esperado)
        self.p = subprocess.Popen([FFMPEG, "-v", "error", "-i", str(arq), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def quadro(self, j: int):
        import numpy as np

        while self.i < j:
            buf = self.p.stdout.read(self.w * self.h * 3)
            if len(buf) < self.w * self.h * 3:
                break
            self.ult = np.frombuffer(buf, np.uint8).reshape(self.h, self.w, 3)
            self.i += 1
        return self.ult

    def fechar(self):
        self.p.stdout.close()
        self.p.wait()


def fps_alvo(video: Path, original: bool) -> str:
    """Aula com slides não precisa de 60 fps: limita a 30 (metade do trabalho), salvo --fps-original."""
    fps = fps_texto(video)
    return fps if original or float(Fraction(fps)) <= 30.5 else "30/1"


def compor_video(pasta: Path, formato: str, enq: dict, momentos: list[dict], clipes: Path, saida: Path,
                 fps: str) -> None:
    video = video_de(pasta)
    info = sondar(video)
    fpsf = float(Fraction(fps))
    filtro = [] if fps == fps_texto(video) else ["-vf", f"fps={fps}"]
    W, H = info["largura"], info["altura"]
    OW, OH = LAYOUT[formato]["saida"]
    PW, PH = LAYOUT[formato]["painel"]
    comp = Compositor(enq, info)
    dec = subprocess.Popen([FFMPEG, "-v", "error", "-hwaccel", "auto", "-i", str(video), *filtro,
                            "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen([FFMPEG, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{OW}x{OH}",
                            "-framerate", fps, "-i", "-", "-i", str(video), "-map", "0:v", "-map", "1:a?", "-c:a", "copy",
                            *args_video("intermediario"), "-movflags", "+faststart", str(saida)],
                           stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    import numpy as np

    total = int(info["duracao"] * fpsf)
    leitor, ativo, i, t0, prox = None, None, 0, time.time(), 0.1
    tam = W * H * 3
    while True:
        buf = dec.stdout.read(tam)
        if len(buf) < tam:
            break
        t = i / fpsf
        m, k = fator(momentos, t)
        if m is not ativo:
            if leitor:
                leitor.fechar()
            leitor = LeitorPainel(clipes / f"{m['id']}.mp4", PW, PH) if m else None
            ativo = m
        if formato == "h" and k <= 0:
            enc.stdin.write(buf)
        else:
            frame = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
            painel = leitor.quadro(round((t - (m["ini"] - TRANS)) * fpsf)) if m else None
            if painel is None:
                k = 0.0
            enc.stdin.write(np.ascontiguousarray(comp.compor(formato, frame, t, painel, k)).tobytes())
        i += 1
        if total and i / total >= prox:
            el = time.time() - t0
            print(f"  {prox:4.0%}  {i / el:5.1f} quadros/s  (faltam ~{(total - i) / max(1e-6, i / el) / 60:.1f} min)", flush=True)
            prox += 0.1
    if leitor:
        leitor.fechar()
    dec.stdout.close()
    dec.wait()
    enc.stdin.close()
    if enc.wait() != 0:
        sys.exit("ERRO na codificação: " + enc.stderr.read().decode("utf-8", "replace")[-1500:])
    print(f"Composição pronta em {(time.time() - t0) / 60:.1f} min ({i} quadros).")


def cmd_renderizar(a) -> None:
    pasta = Path(a.pasta).resolve()
    f = a.formato
    enq = ler_json(pasta / "enquadramento.json")
    if f == "v" and enq["tipo"] == "sem-rosto":
        sys.exit("ERRO: gravação sem rosto não tem layout vertical (painel em cima + rosto embaixo). Use --formato h.")
    tempos = ler_json(pasta / "tempos.json")
    info = info_paineis(pasta, f)
    video = video_de(pasta)
    fps = fps_alvo(video, a.fps_original)
    clipes = pasta / f"_paineis_{f}"
    clipes.mkdir(exist_ok=True)
    ms = tempos["momentos"]
    print(f"Renderizando {len(ms)} painéis {LAYOUT[f]['painel'][0]}x{LAYOUT[f]['painel'][1]} a {fps} fps "
          f"({sum(m['fim'] - m['ini'] + 2 * TRANS for m in ms):.0f} s) em {a.processos} processos…")
    t0 = time.time()
    tarefas = [(str(pasta), f, m, fps, str(clipes / f"{m['id']}.mp4"), a.qualidade) for m in ms]
    with mp.Pool(min(a.processos, len(tarefas))) as pool:
        for mid, erro in pool.imap_unordered(_render_momento, tarefas):
            if erro:
                sys.exit(f"ERRO no painel {mid}: {erro}")
            print(f"  {mid} ok")
    print(f"Painéis prontos em {time.time() - t0:.0f} s.")

    base = video.stem.replace("_EDITADO", "")
    sufixo = "H" if f == "h" else "V"
    composto = video.with_name(f"{base}_ANIMADA_{sufixo}.mp4")
    print(f"Compondo {composto.name}…")
    t1 = time.time()
    compor_video(pasta, f, enq, ms, clipes, composto, fps)
    for ext in (".palavras.json", ".srt"):
        orig = video.with_suffix(ext)
        if orig.exists():
            shutil.copy2(orig, composto.with_suffix(ext))
    if not a.manter_paineis:
        shutil.rmtree(clipes, ignore_errors=True)
    s = sondar(composto)
    print(f"OK: {composto.name}  {s['largura']}x{s['altura']}  {s['duracao']:.1f} s")

    if a.finalizar:
        py = sys.executable
        final = video.with_name(f"{base}_{'HORIZONTAL' if f == 'h' else 'VERTICAL'}.mp4")
        if f == "h":
            cmd_leg = [py, str(RAIZ / "tools" / "legendas.py"), str(composto), "--estilo", "aula"]
            cmd_fin = [py, str(RAIZ / "tools" / "finalizar.py"), str(composto), "--preset", "aula", "--saida", str(final)]
            if a.queimar:
                cmd_fin.append("--queimar")
            if a.capitulos:
                cmd_fin += ["--capitulos", a.capitulos]
        else:
            cmd_leg = [py, str(RAIZ / "tools" / "legendas.py"), str(composto), "--estilo", "reels",
                       "--altura", str(ALTURA_LEGENDA_V)]
            cmd_fin = [py, str(RAIZ / "tools" / "finalizar.py"), str(composto), "--preset", "reels", "--saida", str(final)]
        if a.correcoes:
            cmd_leg += ["--correcoes", a.correcoes]
        print(rodar(cmd_leg).stdout.strip())
        print(rodar(cmd_fin).stdout.strip())
    print(f"Tempo total: {(time.time() - t0) / 60:.1f} min (painéis {(t1 - t0) / 60:.1f} min).")


# ----------------------------------------------------------------------------- painel (crítico visual)
def cmd_painel(a) -> None:
    import cv2
    import numpy as np
    from playwright.sync_api import sync_playwright

    from renderizar_animacao import grade

    pasta = Path(a.pasta).resolve()
    f = a.formato
    enq = ler_json(pasta / "enquadramento.json")
    tempos = ler_json(pasta / "tempos.json")
    video = video_de(pasta)
    info = sondar(video)
    comp = Compositor(enq, info)
    saida = pasta / "capturas"
    saida.mkdir(exist_ok=True)
    instantes = []
    for m in tempos["momentos"]:
        d = m["fim"] - m["ini"]
        instantes += [(f"{m['id']} ini", m["ini"] + min(0.5, d * 0.1), m), (f"{m['id']} meio", m["ini"] + d * 0.5, m),
                      (f"{m['id']} fim", m["fim"] - 0.3, m)]
    if f == "v" and tempos["momentos"]:
        m0 = tempos["momentos"][0]
        instantes.insert(0, ("fora", max(0.5, m0["ini"] - 3), None))
    imgs, erros = [], []
    with sync_playwright() as pw:
        nav, pag, erros = abrir(pw, pasta, f)
        for rot, t, m in instantes:
            q = ler_quadro(video, t, info["largura"], info["altura"])
            painel = None
            if m:
                pag.evaluate(f"window.__render({t})")
                painel = cv2.imdecode(np.frombuffer(pag.screenshot(type="png"), np.uint8), cv2.IMREAD_COLOR)
            out = comp.compor(f, q, t, painel, 1.0 if m else 0.0).copy()
            if a.zonas and f == "v":
                cam = out.copy()
                cv2.rectangle(cam, (0, 0), (1080, 270), (60, 0, 255), -1)
                cv2.rectangle(cam, (0, 1440), (1080, 1920), (60, 0, 255), -1)
                y = int(1920 * ALTURA_LEGENDA_V)
                cv2.rectangle(cam, (0, y - 110), (1080, y), (0, 212, 255), -1)
                out = cv2.addWeighted(out, 0.72, cam, 0.28, 0)
            arq = saida / f"{f}_{rot.replace(' ', '_')}.png"
            cv2.imencode(".png", out)[1].tofile(str(arq))
            imgs.append((f"{rot} {t:.1f}s", out))
        nav.close()
    (saida / "console.txt").write_text("\n".join(erros), encoding="utf-8")
    if erros:
        print("Erros de JS:", "; ".join(erros[:5]))
    destino = saida / f"painel_{f}.png"
    grade(imgs, destino, colunas=3 if f == "h" else 4, larg=480 if f == "h" else 270)
    print(f"OK: {destino} ({len(imgs)} quadros compostos; individuais em capturas\\{f}_*.png)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("enquadrar")
    e.add_argument("video")
    e.add_argument("--pasta", help="pasta insercoes (padrão: <pasta do vídeo>\\insercoes)")
    s = sub.add_parser("sincronizar")
    s.add_argument("pasta")
    p = sub.add_parser("painel")
    p.add_argument("pasta")
    p.add_argument("--formato", choices=["h", "v"], required=True)
    p.add_argument("--zonas", action="store_true", help="(v) mostra a interface do Instagram e a faixa da legenda")
    r = sub.add_parser("renderizar")
    r.add_argument("pasta")
    r.add_argument("--formato", choices=["h", "v"], required=True)
    r.add_argument("--processos", type=int, default=3)
    r.add_argument("--qualidade", type=int, default=95)
    r.add_argument("--finalizar", action="store_true")
    r.add_argument("--queimar", action="store_true", help="(h) queima a legenda")
    r.add_argument("--capitulos")
    r.add_argument("--correcoes")
    r.add_argument("--manter-paineis", action="store_true", help="não apaga os clipes _paineis_<f>")
    r.add_argument("--fps-original", action="store_true", help="mantém 60 fps (padrão: no máximo 30, metade do tempo)")
    a = ap.parse_args()
    {"enquadrar": cmd_enquadrar, "sincronizar": cmd_sincronizar, "painel": cmd_painel,
     "renderizar": cmd_renderizar}[a.cmd](a)


if __name__ == "__main__":
    main()
