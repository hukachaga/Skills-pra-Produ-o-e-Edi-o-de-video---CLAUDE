"""Propõe uma lista de cortes (EDL) a partir da transcrição com tempo por palavra.

Uso:
  python tools/propor_cortes.py VIDEO --modo fala|tela|slides

Modos:
  fala   -> falando para a câmera: corte enxuto (jump cut), remove pausas e retomadas.
  tela   -> tela + webcam (IDE, terminal): só remove pausas longas; se a tela está mudando
            durante o silêncio (digitando, compilando, rolando), ACELERA em vez de cortar.
  slides -> slides/tela só com voz: intermediário.

Lê  <nome>.palavras.json  (gerado por transcrever.py)
Gera <nome>.cortes.json (editável) e <nome>.cortes.md (para revisão).
Cada trecho tem "manter": true/false e "motivo". Retomadas (você começou a frase, errou e
recomeçou) são marcadas com manter=false automaticamente, mantendo a ÚLTIMA tentativa.

Os tempos por palavra do Whisper erram em palavras curtas perto de pausas; por isso cada
borda de corte é "encaixada" na energia real do áudio (início/fim verdadeiro da voz).
"""
from __future__ import annotations

import argparse
import re
import unicodedata
from pathlib import Path

import numpy as np

from comum import carregar_audio, envelope_db, ler_json, salvar_json, sondar, tc_curto

PARAMS = {
    # pausa_max: silêncio que separa frases | folga_in/out: respiro antes/depois da voz
    # busca: quanto procurar a borda real da voz | juntar: une trechos se a pausa for menor
    "fala":   dict(pausa_max=0.35, folga_in=0.05, folga_out=0.10, busca=0.35, juntar=0.20),
    "slides": dict(pausa_max=0.60, folga_in=0.12, folga_out=0.22, busca=0.40, juntar=0.35),
    "tela":   dict(pausa_max=1.50, folga_in=0.30, folga_out=0.45, busca=0.50, juntar=0.80),
}
HESITACOES = {"é", "e", "ãh", "ah", "hã", "hum", "hmm", "eh", "ã", "ahn", "éé", "ééé", "uh", "um", "hm", "tipo", "né"}


def normalizar(p: str) -> str:
    p = unicodedata.normalize("NFKD", p.lower())
    p = "".join(c for c in p if not unicodedata.combining(c))
    return re.sub(r"[^\w]", "", p)


def atividade_visual(cap, ini: float, fim: float) -> float:
    """Maior diferença média entre quadros (0-255) no intervalo; > ~1.5 = tela mudando."""
    import cv2

    t, ant, difs = ini, None, []
    while t < fim:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, q = cap.read()
        if not ok:
            break
        q = cv2.cvtColor(cv2.resize(q, (320, 180)), cv2.COLOR_BGR2GRAY)
        if ant is not None:
            difs.append(float(np.mean(cv2.absdiff(q, ant))))
        ant, t = q, t + 0.5
    return max(difs) if difs else 0.0


def marcar_retomadas(pal: list[dict]) -> None:
    """Acha recomeços: palavras[p:q] é uma tentativa abandonada se palavras[q:] repete o começo dela."""
    norm = [normalizar(w["palavra"]) for w in pal]
    n = len(pal)
    p = 0
    while p < n:
        achou = False
        for g in range(1, 16):  # tamanho da tentativa abandonada
            q = p + g
            if q >= n:
                break
            m = 0
            while q + m < n and p + m < q and norm[p + m] and norm[p + m] == norm[q + m]:
                m += 1
            pausa = pal[q]["inicio"] - pal[q - 1]["fim"]
            completa = m >= g and m >= 2          # repetiu a tentativa inteira
            parcial = m >= 2 and m >= 0.5 * g and pausa > 0.25  # repetiu o começo após pausa
            if completa or parcial:
                for k in range(p, q):
                    pal[k]["_rem"] = f"retomada (repetida em {pal[q]['inicio']:.1f}s)"
                p, achou = q, True
                break
        if not achou:
            p += 1


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--modo", choices=PARAMS, default="fala")
    ap.add_argument("--sem-retomadas", action="store_true", help="não marcar retomadas automaticamente")
    ap.add_argument("--acelerar", type=float, default=3.0, help="(modo tela) velocidade dos silêncios com ação na tela")
    a = ap.parse_args()
    P = PARAMS[a.modo]

    video = Path(a.video).resolve()
    base = video.with_suffix("")
    trans = ler_json(f"{base}.palavras.json")
    info = sondar(video)
    dur = info["duracao"]

    pal = [dict(w) for s in trans["segmentos"] for w in s["palavras"]]
    if not pal:
        raise SystemExit("Transcrição sem palavras.")

    if not a.sem_retomadas:
        marcar_retomadas(pal)
    # hesitação isolada por pausas dos dois lados
    for i, w in enumerate(pal):
        antes = w["inicio"] - pal[i - 1]["fim"] if i else 9
        depois = pal[i + 1]["inicio"] - w["fim"] if i + 1 < len(pal) else 9
        if normalizar(w["palavra"]) in HESITACOES and antes > 0.25 and depois > 0.25 and "_rem" not in w:
            w["_rem"] = "hesitação"

    # 1) grupos: ilhas de fala mantidas e blocos removidos (para revisão)
    grupos: list[dict] = []
    for i, w in enumerate(pal):
        rem = w.get("_rem")
        g = grupos[-1] if grupos else None
        novo = (g is None or bool(g["rem"]) != bool(rem) or (rem and g["rem"] != rem)
                or (not rem and w["inicio"] - pal[i - 1]["fim"] > P["pausa_max"]))
        if novo:
            grupos.append({"rem": rem, "idx": [i]})
        else:
            g["idx"].append(i)

    # 2) encaixa bordas na energia do áudio
    audio, taxa = carregar_audio(video, 16000)
    env, passo = envelope_db(audio, taxa)
    limiar = max(float(np.percentile(env, 10)) + 10.0, -55.0)
    N = len(env)

    def ix(t: float) -> int:
        return int(np.clip(round(t / passo), 0, N - 1))

    def borda_inicio(i0: int) -> float:
        w = pal[i0]
        i = ix(w["inicio"])
        if env[i] <= limiar:  # Whisper pôs o início no silêncio: avança até a voz
            prox = pal[i0 + 1]["inicio"] if i0 + 1 < len(pal) else w["fim"]
            lim = ix(max(w["fim"], prox) + P["busca"])
            while i < lim and env[i] <= limiar:
                i += 1
        else:  # recua até onde a voz realmente começa
            piso = w["inicio"] - P["busca"]
            if i0 > 0:
                piso = max(piso, (pal[i0 - 1]["inicio"] + pal[i0 - 1]["fim"]) / 2)
            lim = ix(piso)
            while i > lim and env[i - 1] > limiar:
                i -= 1
        return i * passo

    def borda_fim(i1: int) -> float:
        w = pal[i1]
        j = ix(w["fim"])
        if env[j] <= limiar:  # fim caiu no silêncio: recua até a voz
            ant = pal[i1 - 1]["fim"] if i1 > 0 else w["inicio"]
            lim = ix(min(w["inicio"], ant) - P["busca"])
            while j > lim and env[j] <= limiar:
                j -= 1
        else:  # avança até a voz acabar (não cortar a última sílaba)
            teto = w["fim"] + P["busca"]
            if i1 + 1 < len(pal):
                teto = min(teto, (pal[i1 + 1]["inicio"] + pal[i1 + 1]["fim"]) / 2)
            lim = ix(teto)
            while j < lim and env[j + 1] > limiar:
                j += 1
        return (j + 1) * passo

    trechos = []
    for g in grupos:
        i0, i1 = g["idx"][0], g["idx"][-1]
        ini, fim = borda_inicio(i0), borda_fim(i1)
        if not g["rem"]:
            ini, fim = max(0.0, ini - P["folga_in"]), min(dur, fim + P["folga_out"])
        trechos.append({"inicio": round(ini, 3), "fim": round(max(fim, ini + 0.05), 3),
                        "texto": " ".join(pal[k]["palavra"] for k in g["idx"]),
                        "manter": not g["rem"], "velocidade": 1.0, "motivo": g["rem"] or "",
                        "palavras": [i0, i1]})

    # 3) junta trechos mantidos separados por pausa curta (pausa natural)
    final: list[dict] = []
    for t in trechos:
        ult = next((x for x in reversed(final) if x["manter"]), None)
        if t["manter"] and ult is not None and final[-1] is ult and t["inicio"] - ult["fim"] < P["juntar"]:
            ult["fim"] = max(ult["fim"], t["fim"])
            ult["texto"] += " " + t["texto"]
            ult["palavras"][1] = t["palavras"][1]
        else:
            if t["manter"] and ult is not None and t["inicio"] < ult["fim"]:
                meio = (ult["fim"] + t["inicio"]) / 2  # folgas sobrepostas
                ult["fim"], t["inicio"] = round(meio, 3), round(meio, 3)
            final.append(t)
    trechos = final

    # 4) modo tela: silêncios com ação na tela viram trechos acelerados
    if a.modo == "tela":
        import cv2

        cap = cv2.VideoCapture(str(video))
        todos = sorted(trechos, key=lambda t: t["inicio"])  # inclui removidos: nunca acelerar por cima deles
        for k in range(len(todos) - 1):
            ini, fim = todos[k]["fim"], todos[k + 1]["inicio"]
            if fim - ini > 1.0 and atividade_visual(cap, ini, fim) > 1.5:
                trechos.append({"inicio": round(ini, 3), "fim": round(fim, 3), "texto": "(silêncio com ação na tela)",
                                "manter": True, "velocidade": a.acelerar, "motivo": "tela mudando: acelerado"})
        cap.release()
        trechos.sort(key=lambda t: t["inicio"])

    for n, t in enumerate(trechos, 1):
        t["id"] = n

    mantido = sum((t["fim"] - t["inicio"]) / t["velocidade"] for t in trechos if t["manter"])
    salvar_json(f"{base}.cortes.json", {
        "video": video.name, "modo": a.modo, "fps": info["fps"], "duracao_original": dur,
        "duracao_estimada": round(mantido, 2), "trechos": trechos})

    linhas = [f"# Cortes propostos — {video.name} (modo {a.modo})", "",
              f"Original: {tc_curto(dur)} → Editado (estimado): {tc_curto(mantido)} "
              f"({100 * (1 - mantido / dur):.0f}% removido)", "",
              "| # | início | fim | manter | vel | texto | motivo |", "|---|---|---|---|---|---|---|"]
    for t in trechos:
        linhas.append(f"| {t['id']} | {t['inicio']:.2f} | {t['fim']:.2f} | {'✅' if t['manter'] else '❌'} | "
                      f"{t['velocidade']:g}x | {t['texto'][:120]} | {t['motivo']} |")
    Path(f"{base}.cortes.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")

    rem = [t for t in trechos if not t["manter"]]
    print(f"OK: {len(trechos)} trechos, {len(rem)} removidos. {tc_curto(dur)} → ~{tc_curto(mantido)}.")
    for t in rem:
        print(f"  ❌ #{t['id']} [{t['inicio']:.2f}-{t['fim']:.2f}] {t['texto'][:70]}  ({t['motivo']})")
    print(f"Revise: {base.name}.cortes.md  (mude 'manter' em {base.name}.cortes.json se precisar)")


if __name__ == "__main__":
    main()
