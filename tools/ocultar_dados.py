"""Oculta dados pessoais (nome, e-mail, CPF, usuário…) que aparecem na tela de uma gravação, com tarja sólida.

Fluxo:
  1. Quadros a 2 fps, ampliados (texto pequeno):
       ffmpeg -i VIDEO -vf "fps=2,scale=2496:1404:flags=lanczos" -q:v 3 <pasta>\\q_%05d.jpg
  2. OCR do Windows (embutido, sem instalar nada):
       powershell -NoProfile -ExecutionPolicy Bypass -File tools\\ocr_windows.ps1 -Pasta <pasta> -Saida ocr.jsonl
  3. Este script:
       python tools\\ocultar_dados.py varrer VIDEO --ocr ocr.jsonl --regras regras.json
           -> lista o que achou (intervalos + textos) e grava <video>.tarjas.json (amostras do OCR)
       python tools\\ocultar_dados.py conferir VIDEO [--mais 12.5,80]  -> conferencia\\tarjas_XX.png
       python tools\\ocultar_dados.py aplicar VIDEO [--fps 30/1] [--faixa 0]  -> <nome>_OCULTO.mp4 (áudio intacto)
       python tools\\ocultar_dados.py verificar VIDEO --regras regras.json  -> OCR do vídeo tarjado (tem de dar 0)

regras.json: {"palavras": ["fulano", "^maria", "^[0-9]{6,}"],      (regex por PALAVRA do OCR, sem acento/caixa)
              "ignorar_linhas": ["ava[.]escola", "campus"],            (linhas de URL/menus que não são dado pessoal)
              "extras": [{"ini": 12.0, "fim": 15.5, "x": 100, "y": 200, "w": 300, "h": 40}]}  (tarjas manuais, px do vídeo)

Por que tarja sólida: desfoque/pixelização de texto pode ser revertido; tarja não.
Como a tarja segue a tela (ver Tarjador): entre duas amostras do OCR que viram o mesmo dado, a posição é interpolada
(rolagem); na margem antes/depois (digitação), a tarja só fica se o contorno do campo continua igual — se a cena
mudou (câmera, outra página), ela não "vaza".
"""
from __future__ import annotations

import argparse
import bisect
import difflib
import json
import re
import subprocess
import sys
import time
import unicodedata
from fractions import Fraction
from pathlib import Path

from comum import FFMPEG, args_video, ler_json, salvar_json, sondar

ANTES, DEPOIS = 1.2, 0.7     # margem para cobrir a digitação (antes) e o fim da exibição (depois), em s
MEMORIA = 3.0                # o campo segue tarjado até 3 s sem o OCR ler o texto, enquanto o rastreamento o achar
PAD_X, PAD_Y = 8, 5
ANEL = 40                    # largura (px) do contorno comparado em volta de cada campo


def sem_acento(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def tc(x: float) -> str:
    return f"{int(x // 60)}:{x % 60:04.1f}"


def ler_quadro(video: Path, t: float, w: int, h: int):
    """Quadro exato no instante t (o seek do OpenCV em MP4 pode cair em quadros vizinhos)."""
    import numpy as np

    r = subprocess.run([FFMPEG, "-v", "error", "-ss", f"{max(0.0, t):.3f}", "-i", str(video), "-frames:v", "1",
                        "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True)
    if r.returncode != 0 or len(r.stdout) < w * h * 3:
        return None
    return np.frombuffer(r.stdout[: w * h * 3], np.uint8).reshape(h, w, 3).copy()


# ----------------------------------------------------------------------------- varrer
def cmd_varrer(a) -> None:
    video = Path(a.video).resolve()
    info = sondar(video)
    regras = ler_json(a.regras)
    pal = [re.compile(p, re.I) for p in regras["palavras"]]
    aprox = [sem_acento(x) for x in regras.get("aproximadas", [])]   # comparação por semelhança (erros do OCR)

    def pessoal(palavra: str) -> bool:
        s = sem_acento(palavra)
        if any(r.search(s) for r in pal):
            return True
        s = re.sub(r"[^a-z0-9@.]", "", s)
        return len(s) >= 4 and any(difflib.SequenceMatcher(None, s, a).ratio() >= 0.7 or (len(a) >= 6 and a[:5] in s)
                                   for a in aprox)
    ign = [re.compile(p, re.I) for p in regras.get("ignorar_linhas", [])]
    escala = a.largura_ocr / info["largura"]
    amostras = []
    for ln in open(a.ocr, encoding="utf-8-sig"):
        d = json.loads(ln)
        # o filtro fps do FFmpeg entrega o ÚLTIMO quadro de cada intervalo: a imagem k é de k/f + 1/(2f) - 1/fps_video
        # (medido: +0,233 s com f=2 e vídeo a 60 fps). Sem isso, as tarjas chegam 0,23 s adiantadas nas trocas de cena.
        t = (int(re.search(r"(\d+)", d["arquivo"]).group(1)) - 1) / a.fps_ocr + 0.5 / a.fps_ocr - 1 / info["fps"]
        caixas, textos = [], []
        for l in d["linhas"]:
            if any(r.search(sem_acento(l["texto"])) for r in ign):
                continue
            sel = [w for w in l["palavras"] if pessoal(w[0])]
            if not sel:
                continue
            x0 = min(w[1] for w in sel); y0 = min(w[2] for w in sel)
            x1 = max(w[1] + w[3] for w in sel); y1 = max(w[2] + w[4] for w in sel)
            caixas.append([round(x0 / escala) - PAD_X, round(y0 / escala) - PAD_Y,
                           round((x1 - x0) / escala) + 2 * PAD_X, round((y1 - y0) / escala) + 2 * PAD_Y])
            textos.append(" ".join(w[0] for w in sel))
        if caixas:
            amostras.append({"t": t, "caixas": caixas, "textos": textos, "arquivo": d["arquivo"]})
    recortes = {}
    if a.quadros:          # recorte (cinza) de cada campo, da mesma imagem que o OCR leu: é a referência do Tarjador
        import cv2
        import numpy as np

        W, H = info["largura"], info["altura"]
        for k, s in enumerate(amostras):
            im = cv2.imdecode(np.fromfile(str(Path(a.quadros) / s["arquivo"]), np.uint8), cv2.IMREAD_GRAYSCALE)
            im = cv2.GaussianBlur(cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA), (3, 3), 0)
            for j, (x, y, w, h) in enumerate(s["caixas"]):
                x0, y0 = max(0, x - ANEL), max(0, y - ANEL)
                recortes[f"{k}_{j}"] = im[y0:min(H, y + h + ANEL), x0:min(W, x + w + ANEL)]
        np.savez_compressed(video.with_suffix(".tarjas.npz"), **recortes)
    else:
        print("Aviso: sem --quadros, a tarja não confere se a tela mudou (fica só nos quadros das amostras).")
    destino = video.with_suffix(".tarjas.json")
    salvar_json(destino, {"video": video.name, "fps_ocr": a.fps_ocr, "amostras": amostras,
                          "extras": regras.get("extras", [])})
    grupos: dict[str, list] = {}
    for s in amostras:
        for tx in s["textos"]:
            grupos.setdefault(sem_acento(tx), []).append(s["t"])
    print(f"{len(amostras)} amostras com dado pessoal -> {destino.name}\n")
    for tx, ts in sorted(grupos.items(), key=lambda g: g[1][0]):
        print(f"  {tc(min(ts))}–{tc(max(ts))}  ({len(ts):3d}x)  {tx[:70]}")


# ----------------------------------------------------------------------------- tarjas por quadro
class Tarjador:
    def __init__(self, video: Path):
        import cv2

        d = ler_json(video.with_suffix(".tarjas.json"))
        self.am = sorted(d["amostras"], key=lambda s: s["t"])
        self.ts = [s["t"] for s in self.am]
        self.passo = 1 / d.get("fps_ocr", 2.0)
        self.extras = d.get("extras", [])
        self.video = video
        info = sondar(video)
        self.W, self.H = info["largura"], info["altura"]
        npz = video.with_suffix(".tarjas.npz")
        self.recortes = dict(__import__("numpy").load(npz)) if npz.exists() else {}

    def limites(self) -> tuple[float, float]:
        ts = self.ts + [e["ini"] for e in self.extras] + [e["fim"] for e in self.extras]
        return (min(ts) - ANTES - 0.1, max(ts) + DEPOIS + 0.6) if ts else (0.0, -1.0)

    def parecido(self, cinza, k: int, j: int, exigir_texto: bool = False) -> float:
        """Quanto do campo j da amostra k ainda está na tela (0 = nada, 1 = inteiro)?
        1 se o contorno (anel) é igual ao da imagem do OCR — cobre a digitação, que muda o miolo. Senão, mede o
        texto que sobrou no miolo: numa fusão de cena o quadro é a·texto + (1−a)·outra cena, e a = cov/var
        estima a opacidade do texto (só vale se a correlação for clara). Troca seca de página/cena: 0."""
        import numpy as np

        rec = self.recortes.get(f"{k}_{j}")
        if rec is None:
            return 0.0
        x, y, w, h = (int(v) for v in self.am[k]["caixas"][j])
        x0, y0 = max(0, x - ANEL), max(0, y - ANEL)
        cur = cinza[y0:y0 + rec.shape[0], x0:x0 + rec.shape[1]]
        if cur.shape != rec.shape:
            return 0.0
        a, b = cur.astype(np.float32), rec.astype(np.float32)
        m = np.ones(a.shape, bool)
        m[max(0, y - y0):max(0, y + h - y0), max(0, x - x0):max(0, x + w - x0)] = False
        anel = float(np.abs(a - b)[m].mean()) if m.any() else 999.0
        ai, bi = a[~m], b[~m]
        if ai.size < 20 or bi.std() < 8:
            return 1.0 if anel < 10.0 and not exigir_texto else 0.0
        da, db = ai - ai.mean(), bi - bi.mean()
        ncc = float((da * db).mean() / (ai.std() * bi.std() + 1e-6))
        # contorno igual basta quando o dado está APARECENDO (digitação: o miolo ainda está incompleto);
        # quando está SUMINDO, o texto também tem de continuar lá (páginas diferentes podem ter o mesmo fundo branco)
        if anel < 10.0 and (not exigir_texto or ncc >= 0.5):
            return 1.0
        # campo sendo editado (apagar/redigitar): o miolo muda, mas o contorno — com rótulo, borda e mensagens —
        # continua idêntico. Só vale com contorno bem marcado (fundo branco liso não conta: páginas diferentes).
        if exigir_texto and anel < 6.0 and float(b[m].std()) > 15.0:
            return 1.0
        alfa = float((da * db).mean() / (db * db).mean())
        # calibrado no vídeo do AVA: fusões reais têm alfa 0,39–0,69, correlação 0,19–0,56 e anel 50–94;
        # troca seca de página (banner do MOOC) dá alfa 0,17–0,27 e anel 109–120. Alfa < 0,3 = texto ilegível.
        if alfa < 0.3 or ncc < 0.15 or anel >= 105:
            return 0.0
        return float(min(1.0, alfa))

    def buscar(self, cinza, k: int, j: int):
        """Procura o campo j da amostra k no quadro atual (rastreamento por imagem).
        O modelo é o recorte que o OCR viu — o campo + 40 px de contorno, com o rótulo ('Confirmar endereço de
        e-mail'), o que distingue dois campos com o mesmo texto. Busca na mesma coluna, ±900 px na vertical:
        acompanha rolagem e recarga de página (layout que salta) sem supor como a página se moveu.
        Devolve ([x, y, w, h], semelhança) ou (None, 0)."""
        import cv2

        rec = self.recortes.get(f"{k}_{j}")
        if rec is None or rec.std() < 6:
            return None, 0.0
        x, y, w, h = (int(v) for v in self.am[k]["caixas"][j])
        x0, y0 = max(0, x - ANEL), max(0, y - ANEL)
        th, tw = rec.shape
        H, W = cinza.shape
        sx0, sx1 = max(0, x0 - 30), min(W, x0 + tw + 30)
        sy0, sy1 = max(0, y0 - 900), min(H, y0 + th + 900)
        reg = cinza[sy0:sy1, sx0:sx1]
        if reg.shape[0] < th or reg.shape[1] < tw:
            return None, 0.0
        r = cv2.matchTemplate(reg, rec, cv2.TM_CCOEFF_NORMED)
        _, mx, _, loc = cv2.minMaxLoc(r)
        melhor = ([sx0 + loc[0] + (x - x0), sy0 + loc[1] + (y - y0), w, h], float(mx))
        if mx >= 0.75:
            return melhor
        # campo cortado pela borda da página (rolagem): tenta só a metade de baixo ou a de cima do modelo,
        # com exigência maior (meio modelo se parece com mais coisas)
        meio = (y - y0) + h // 2
        for a, b in ((meio - h // 2, th), (0, meio + h // 2)):
            parte = rec[a:b]
            if parte.shape[0] < 24 or parte.std() < 6:
                continue
            r = cv2.matchTemplate(reg, parte, cv2.TM_CCOEFF_NORMED)
            _, m2, _, l2 = cv2.minMaxLoc(r)
            if m2 >= 0.85 and m2 - 0.1 > melhor[1]:
                melhor = ([sx0 + l2[0] + (x - x0), sy0 + l2[1] - a + (y - y0), w, h], float(m2) - 0.1)
        return melhor if melhor[1] >= 0.75 else (melhor[0], melhor[1])

    def caixas(self, t: float, frame) -> list[list[float]]:
        """Tarjas do quadro: [x, y, w, h, opacidade].
        Candidatos: todos os campos vistos pelo OCR de MEMORIA s antes até ANTES s depois (não só as amostras
        vizinhas: o OCR às vezes falha alguns quadros seguidos). Para cada um:
          1. rastreamento por imagem (semelhança ≥ 0,75) -> tarja onde o campo está agora;
          2. senão, no mesmo lugar, se ainda está na tela: aparecendo (digitação/fusão) ou sumindo
             (texto ainda lá, fusão, ou campo em edição com contorno idêntico)."""
        import cv2

        res = [[e["x"], e["y"], e["w"], e["h"], 1.0] for e in self.extras if e["ini"] <= t <= e["fim"]]
        if not self.am:
            return res
        lo = bisect.bisect_left(self.ts, t - MEMORIA)
        hi = bisect.bisect_right(self.ts, t + ANTES)
        # um candidato por (posição, texto): o da amostra mais próxima no tempo
        cand: dict = {}
        for k in range(lo, hi):
            for j, (cx, tx) in enumerate(zip(self.am[k]["caixas"], self.am[k]["textos"])):
                chave = (round(cx[0] / 16), round(cx[1] / 16), sem_acento(tx))
                if chave not in cand or abs(self.ts[k] - t) < abs(self.ts[cand[chave][0]] - t):
                    cand[chave] = (k, j)
        cinza = None
        for k, j in cand.values():
            dt = t - self.ts[k]
            if abs(dt) < 0.5 / 30:                                         # quadro da própria amostra
                res.append(list(self.am[k]["caixas"][j]) + [1.0])
                continue
            if cinza is None:
                cinza = cv2.GaussianBlur(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (3, 3), 0)
            cx, sim = self.buscar(cinza, k, j)
            if cx is not None and sim >= 0.75:
                res.append(cx + [1.0])
                continue
            op = self.parecido(cinza, k, j, exigir_texto=dt > 0)
            if dt > DEPOIS and op < 1.0:                                   # longe da amostra: só com certeza
                op = 0.0
            if op > 0:
                res.append(list(self.am[k]["caixas"][j]) + [op])
        return res


def unir(caixas: list[list[float]]) -> list[list[float]]:
    """Junta tarjas que se sobrepõem (evita rótulos 'oculto' empilhados); fica a maior opacidade."""
    res: list[list[float]] = []
    for c in sorted(([int(v) for v in c[:4]] + [float(c[4]) if len(c) > 4 else 1.0] for c in caixas),
                    key=lambda c: (c[1], c[0])):
        for r in res:
            if not (c[0] > r[0] + r[2] or c[0] + c[2] < r[0] or c[1] > r[1] + r[3] or c[1] + c[3] < r[1]):
                x0, y0 = min(r[0], c[0]), min(r[1], c[1])
                x1, y1 = max(r[0] + r[2], c[0] + c[2]), max(r[1] + r[3], c[1] + c[3])
                r[:] = [x0, y0, x1 - x0, y1 - y0, max(r[4], c[4])]
                break
        else:
            res.append(c)
    return res


def desenhar(frame, caixas: list[list[float]]):
    """Tarja cinza com 'oculto'. Opacidade < 1 (fusão de cena): a tarja some junto com a cena, mas sempre um
    pouco mais opaca que o texto (2a + 0,25), para o texto nunca ficar legível."""
    import cv2

    H, W = frame.shape[:2]
    cor = (205, 200, 196)                       # cinza claro (BGR)
    for c in caixas:
        x, y, w, h = (int(v) for v in c[:4])
        op = c[4] if len(c) > 4 else 1.0
        x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
        if x1 <= x0 or y1 <= y0:
            continue
        sub = frame[y0:y1, x0:x1]
        d = sub.copy()
        ww, hh = x1 - x0, y1 - y0
        r = max(1, min(8, hh // 2))
        cv2.rectangle(d, (r, 0), (ww - r, hh), cor, -1)
        cv2.rectangle(d, (0, r), (ww, hh - r), cor, -1)
        for cx, cy in ((r, r), (ww - r, r), (r, hh - r), (ww - r, hh - r)):
            cv2.circle(d, (cx, cy), r, cor, -1, cv2.LINE_AA)
        if ww >= 90 and hh >= 18:
            esc = min(0.55, hh / 40)
            (tw, th), _ = cv2.getTextSize("oculto", cv2.FONT_HERSHEY_SIMPLEX, esc, 1)
            cv2.putText(d, "oculto", ((ww - tw) // 2, (hh + th) // 2), cv2.FONT_HERSHEY_SIMPLEX, esc,
                        (120, 115, 110), 1, cv2.LINE_AA)
        a = 1.0 if op >= 0.999 else min(1.0, 2 * op + 0.25)
        frame[y0:y1, x0:x1] = d if a >= 1 else cv2.addWeighted(d, a, sub, 1 - a, 0)
    return frame


# ----------------------------------------------------------------------------- leitura sequencial
def processar(video: Path, tarj: Tarjador, fps: str, ao_quadro) -> int:
    """Lê o vídeo em sequência (sem busca), guarda as referências das amostras e chama
    ao_quadro(i, t, buf, quadro|None, caixas) com ~1,3 s de antecipação (a margem ANTES precisa do futuro)."""
    import collections
    import math

    import numpy as np

    W, H = tarj.W, tarj.H
    fpsf = float(Fraction(fps))
    tol = 0.5 / fpsf
    t_min, t_max = tarj.limites()
    L = math.ceil((ANTES + 0.15) * fpsf)
    dec = subprocess.Popen([FFMPEG, "-v", "error", "-hwaccel", "auto", "-i", str(video), "-vf", f"fps={fps}",
                            "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    fila: collections.deque = collections.deque()
    tam, i = W * H * 3, 0

    def emitir(j, t, buf):
        q, cs = None, []
        if t_min <= t <= t_max:
            q = np.frombuffer(buf, np.uint8).reshape(H, W, 3).copy()
            cs = tarj.caixas(t, q)
        ao_quadro(j, t, buf, q, cs)

    while True:
        buf = dec.stdout.read(tam)
        if len(buf) < tam:
            break
        t = i / fpsf
        fila.append((i, t, buf))
        if len(fila) > L:
            emitir(*fila.popleft())
        i += 1
    while fila:
        emitir(*fila.popleft())
    dec.wait()
    return i


# ----------------------------------------------------------------------------- conferir / aplicar
def cmd_conferir(a) -> None:
    import cv2
    import numpy as np

    video = Path(a.video).resolve()
    tarj = Tarjador(video)
    trechos: list[list[float]] = []
    for t in tarj.ts:
        if trechos and t <= trechos[-1][1] + 1.0:
            trechos[-1][1] = t
        else:
            trechos.append([t, t])
    inst = []
    for i0, f0 in trechos:          # bordas (onde a tarja pode vazar ou faltar) + o miolo
        d = f0 - i0
        inst += [i0 - 0.9, i0 - 0.3] + ([i0 + d * k for k in (0.25, 0.5, 0.75)] if d > 4 else [i0 + d / 2]) \
            + [f0 + 0.3, f0 + 0.6]
    if a.mais:
        inst += [float(x) for x in a.mais.split(",")]
    fps = "30/1"            # mesma linha do tempo do aplicar
    alvo = {round(t * 30): t for t in inst if t >= 0}
    imgs: dict[int, object] = {}

    def ao_quadro(j, t, buf, q, cs):
        if j in alvo:
            if q is None:
                q = np.frombuffer(buf, np.uint8).reshape(tarj.H, tarj.W, 3).copy()
            q = desenhar(q, unir(cs))
            p = cv2.resize(q, (960, 540), interpolation=cv2.INTER_AREA)
            cv2.rectangle(p, (0, 0), (120, 32), (0, 0, 0), -1)
            cv2.putText(p, tc(t), (6, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 255, 255), 2)
            imgs[j] = p

    processar(video, tarj, fps, ao_quadro)
    lista = [imgs[k] for k in sorted(imgs)]
    pasta = video.parent / "conferencia"
    pasta.mkdir(exist_ok=True)
    for f in pasta.glob("tarjas_*.png"):
        f.unlink()
    for k in range(0, len(lista), 8):
        bloco = lista[k:k + 8]
        while len(bloco) % 2:
            bloco.append(np.zeros_like(lista[0]))
        folha = np.vstack([np.hstack(bloco[i:i + 2]) for i in range(0, len(bloco), 2)])
        cv2.imwrite(str(pasta / f"tarjas_{k // 8 + 1:02d}.png"), folha)
    print(f"OK: {len(lista)} quadros em {pasta / 'tarjas_XX.png'} ({len(trechos)} trechos com dado pessoal)")


def cmd_aplicar(a) -> None:
    video = Path(a.video).resolve()
    tarj = Tarjador(video)
    W, H = tarj.W, tarj.H
    saida = video.with_name(f"{video.stem}_OCULTO.mp4")
    enc = subprocess.Popen([FFMPEG, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                            "-framerate", a.fps, "-i", "-", "-i", str(video), "-map", "0:v", "-map", f"1:a:{a.faixa}",
                            "-c:a", "aac", "-b:a", "192k", *args_video("intermediario"), "-movflags", "+faststart",
                            str(saida)], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    cont = {"tarja": 0}
    t0 = time.time()

    def ao_quadro(j, t, buf, q, cs):
        if cs:
            enc.stdin.write(desenhar(q, unir(cs)).tobytes())
            cont["tarja"] += 1
        else:
            enc.stdin.write(buf)

    n = processar(video, tarj, a.fps, ao_quadro)
    enc.stdin.close()
    if enc.wait() != 0:
        sys.exit("ERRO na codificação: " + enc.stderr.read().decode("utf-8", "replace")[-1500:])
    for ext in (".palavras.json", ".srt", ".txt"):
        o = video.with_suffix(ext)
        if o.exists():
            saida.with_suffix(ext).write_text(o.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"OK: {saida.name}  {n} quadros ({cont['tarja']} com tarja) em {(time.time() - t0) / 60:.1f} min")


def cmd_verificar(a) -> None:
    """Refaz o OCR no <nome>_OCULTO.mp4 (3 quadros/s, defasados das amostras) e procura os dados pessoais."""
    import tempfile

    video = Path(a.video).resolve()
    oculto = video.with_name(f"{video.stem}_OCULTO.mp4")
    regras = ler_json(a.regras)
    pal = re.compile("|".join(f"(?:{p.lstrip('^')})" for p in regras["palavras"]), re.I)
    aprox = [sem_acento(x) for x in regras.get("aproximadas", [])]
    ign = [re.compile(p, re.I) for p in regras.get("ignorar_linhas", [])]
    tarj = Tarjador(video)
    t0, t1 = tarj.limites()
    t0, t1 = max(0.0, t0 - 2), t1 + 2
    with tempfile.TemporaryDirectory() as tmp:
        pasta = Path(tmp) / "q"
        pasta.mkdir()
        from comum import rodar
        rodar([FFMPEG, "-v", "error", "-ss", f"{t0 + a.fase:.2f}", "-i", str(oculto), "-t", f"{t1 - t0:.2f}", "-vf",
               "fps=3,scale=2496:1404:flags=lanczos", "-q:v", "3", str(pasta / "q_%05d.jpg")])
        saida = Path(tmp) / "verif.jsonl"
        rodar(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
               str(Path(__file__).with_name("ocr_windows.ps1")), "-Pasta", str(pasta), "-Saida", str(saida)])
        achados = []
        for ln in open(saida, encoding="utf-8-sig"):
            d = json.loads(ln)
            t = t0 + a.fase + (int(re.search(r"(\d+)", d["arquivo"]).group(1)) - 1) / 3 + 1 / 6
            for l in d["linhas"]:
                tx = sem_acento(l["texto"])
                if any(r.search(tx) for r in ign):
                    continue
                if any(pal.search(sem_acento(w[0])) or (len(re.sub(r"[^a-z0-9@.]", "", sem_acento(w[0]))) >= 4 and any(
                        difflib.SequenceMatcher(None, re.sub(r"[^a-z0-9@.]", "", sem_acento(w[0])), x).ratio() >= 0.75
                        for x in aprox)) for w in l["palavras"]):
                    achados.append((t, l["texto"]))
    rel = video.with_suffix(".verificacao.txt")
    rel.write_text("\n".join(f"{tc(t)}  {x}" for t, x in achados) or "nenhum dado pessoal encontrado", encoding="utf-8")
    print(f"Verificados {tc(t0)}–{tc(t1)} a 3 quadros/s: {len(achados)} ocorrência(s) -> {rel.name}")
    for t, x in achados[:40]:
        print(f"  {tc(t)}  {x}")
    if achados:
        sys.exit(1)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("varrer")
    v.add_argument("video")
    v.add_argument("--ocr", required=True)
    v.add_argument("--regras", required=True)
    v.add_argument("--fps-ocr", type=float, default=2.0)
    v.add_argument("--largura-ocr", type=int, default=2496, help="largura das imagens passadas ao OCR")
    v.add_argument("--quadros", help="pasta das imagens passadas ao OCR (recortes de referência)")
    c = sub.add_parser("conferir")
    c.add_argument("video")
    c.add_argument("--mais", help="instantes extras (s), separados por vírgula")
    p = sub.add_parser("aplicar")
    p.add_argument("video")
    p.add_argument("--fps", default="30/1")
    p.add_argument("--faixa", type=int, default=0, help="faixa de áudio (o OBS grava 2)")
    w = sub.add_parser("verificar")
    w.add_argument("video", help="o vídeo ORIGINAL (o script abre o <nome>_OCULTO.mp4)")
    w.add_argument("--regras", required=True)
    w.add_argument("--fase", type=float, default=0.17, help="defasagem (s) dos quadros verificados; rode 2 ou 3 fases")
    a = ap.parse_args()
    {"varrer": cmd_varrer, "conferir": cmd_conferir, "aplicar": cmd_aplicar, "verificar": cmd_verificar}[a.cmd](a)


if __name__ == "__main__":
    main()
