"""Gera legendas a partir de <nome>.palavras.json.

Uso:
  python tools/legendas.py VIDEO_EDITADO.mp4 --estilo aula   [--correcoes correcoes.txt]
  python tools/legendas.py VIDEO_EDITADO.mp4 --estilo reels  [--sem-caixa-alta] [--cor-destaque FFD400]

aula  -> <nome>.srt (padrão YouTube/Moodle: até 2 linhas de 42 caracteres) + <nome>.aula.ass (para queimar)
reels -> <nome>.reels.ass: legenda grande, 1-3 palavras por vez, palavra falada em destaque,
         posicionada na área segura do Instagram (fora do topo e da faixa de botões/descrição).

correcoes.txt: uma por linha, "errado => certo" (ex.: "cash => cache", "escalonado => escalonador").
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

from comum import ler_json, sondar, tc

FIM_FRASE = re.compile(r"[.!?…]$")


def carregar_correcoes(arq: str | None) -> dict[str, str]:
    mapa: dict[str, str] = {}
    if arq and Path(arq).exists():
        for linha in Path(arq).read_text(encoding="utf-8-sig").splitlines():
            if "=>" in linha and not linha.strip().startswith("#"):
                e, c = linha.split("=>", 1)
                mapa[e.strip().lower()] = c.strip()
    return mapa


def palavras(trans: dict, correcoes: dict[str, str] | None = None) -> list[dict]:
    out = []
    for n, s in enumerate(trans["segmentos"]):
        for w in s["palavras"]:
            txt = w["palavra"]
            if correcoes:
                m = re.match(r"^(\W*)(.*?)(\W*)$", txt)
                pre, nucleo, pos = m.groups() if m else ("", txt, "")
                if nucleo.lower() in correcoes:
                    txt = pre + correcoes[nucleo.lower()] + pos
            out.append({"t": txt, "i": w["inicio"], "f": w["fim"], "s": n})
    return out


def agrupar(pal: list[dict], max_chars: int, max_dur: float, pausa: float, max_palavras: int = 99,
            por_segmento: bool = False) -> list[list[dict]]:
    """por_segmento: nunca junta palavras de segmentos diferentes (cenas do Reels animado)."""
    grupos, atual = [], []
    for w in pal:
        if atual:
            texto = " ".join(x["t"] for x in atual + [w])
            quebra = ((por_segmento and w["s"] != atual[-1]["s"]) or len(texto) > max_chars or w["f"] - atual[0]["i"] > max_dur
                      or w["i"] - atual[-1]["f"] > pausa or len(atual) >= max_palavras
                      or (FIM_FRASE.search(atual[-1]["t"]) and len(" ".join(x["t"] for x in atual)) > max_chars * 0.35))
            if quebra:
                # se estourou o tamanho, prefere quebrar na última vírgula/ponto da segunda metade
                resto: list[dict] = []
                pausa_ou_ponto = w["i"] - atual[-1]["f"] > pausa or FIM_FRASE.search(atual[-1]["t"])
                if max_palavras == 99 and not pausa_ou_ponto:
                    for k in range(len(atual) - 1, len(atual) // 2 - 1, -1):
                        if re.search(r"[,.;:!?…]$", atual[k]["t"]) and k < len(atual) - 1:
                            atual, resto = atual[: k + 1], atual[k + 1:]
                            break
                grupos.append(atual)
                atual = resto
        atual.append(w)
    if atual:
        grupos.append(atual)
    return grupos


def duas_linhas(texto: str, max_chars: int) -> str:
    if len(texto) <= max_chars:
        return texto
    pal = texto.split()
    melhor, corte = 10**9, 1
    for k in range(1, len(pal)):
        a, b = " ".join(pal[:k]), " ".join(pal[k:])
        custo = abs(len(a) - len(b)) + (0 if len(a) <= max_chars and len(b) <= max_chars else 1000)
        if custo < melhor:
            melhor, corte = custo, k
    return " ".join(pal[:corte]) + "\n" + " ".join(pal[corte:])


def gerar_srt(trans: dict, destino: str | Path, correcoes=None, max_chars: int = 42) -> int:
    grupos = agrupar(palavras(trans, correcoes), max_chars * 2, 6.0, 0.7)
    with open(destino, "w", encoding="utf-8") as f:
        for n, g in enumerate(grupos, 1):
            ini = g[0]["i"]
            fim = g[-1]["f"] + 0.25
            if n < len(grupos):
                fim = min(fim, grupos[n][0]["i"] - 0.02)
            fim = max(fim, ini + 0.8)
            f.write(f"{n}\n{tc(ini)} --> {tc(fim)}\n{duas_linhas(' '.join(w['t'] for w in g), max_chars)}\n\n")
    return len(grupos)


def ass_tc(s: float) -> str:
    cs = int(round(max(0, s) * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    seg, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{seg:02d}.{cs:02d}"


def esc(t: str) -> str:
    return t.replace("\\", "\\\\").replace("{", "(").replace("}", ")")


def cor_ass(hexrgb: str) -> str:
    r, g, b = hexrgb[0:2], hexrgb[2:4], hexrgb[4:6]
    return f"&H00{b}{g}{r}".upper()


def cabecalho(w: int, h: int, estilo: str) -> str:
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{estilo}

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def gerar_ass_aula(trans: dict, destino, w: int, h: int, correcoes=None, fonte: str = "Arial") -> None:
    tam = round(h * 0.05)
    estilo = (f"Style: Aula,{fonte},{tam},&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,1,0,0,0,100,100,0,0,"
              f"3,{max(2, tam // 6)},0,2,{w // 10},{w // 10},{round(h * 0.05)},1")
    grupos = agrupar(palavras(trans, correcoes), 84, 6.0, 0.7)
    linhas = []
    for n, g in enumerate(grupos):
        ini, fim = g[0]["i"], g[-1]["f"] + 0.25
        if n + 1 < len(grupos):
            fim = min(fim, grupos[n + 1][0]["i"] - 0.02)
        txt = esc(duas_linhas(" ".join(x["t"] for x in g), 42)).replace("\n", "\\N")
        linhas.append(f"Dialogue: 0,{ass_tc(ini)},{ass_tc(max(fim, ini + 0.8))},Aula,,0,0,0,,{txt}")
    Path(destino).write_text(cabecalho(w, h, estilo) + "\n".join(linhas) + "\n", encoding="utf-8")


def gerar_ass_reels(trans: dict, destino, correcoes=None, caixa_alta: bool = True,
                    destaque: str = "FFD400", fonte: str = "Arial Black", altura_pct: float = 0.68) -> None:
    W, H = 1080, 1920
    # área segura do Reels: evitar ~14% do topo e ~25% de baixo (descrição, botões)
    margem_v = round(H * (1 - altura_pct))
    estilo = (f"Style: Reels,{fonte},84,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,"
              f"1,7,3,2,90,90,{margem_v},1")
    cor = cor_ass(destaque)
    grupos = agrupar(palavras(trans, correcoes), 18, 2.2, 0.35, max_palavras=3,
                     por_segmento=bool(trans.get("quebrar_segmentos")))
    linhas = []
    for n, g in enumerate(grupos):
        fim_grupo = g[-1]["f"] + 0.15
        if n + 1 < len(grupos):
            fim_grupo = min(fim_grupo, grupos[n + 1][0]["i"])
        for k, w in enumerate(g):
            ini = w["i"] if k else g[0]["i"]
            fim = g[k + 1]["i"] if k + 1 < len(g) else fim_grupo
            if fim <= ini:
                continue
            partes = []
            for j, x in enumerate(g):
                t = esc(x["t"].upper() if caixa_alta else x["t"])
                t = re.sub(r"[,;:]$", "", t)
                partes.append(f"{{\\c{cor}\\fscx112\\fscy112}}{t}{{\\r}}" if j == k else t)
            pop = "{\\fad(40,0)}" if k == 0 else ""
            linhas.append(f"Dialogue: 0,{ass_tc(ini)},{ass_tc(fim)},Reels,,0,0,0,,{pop}{' '.join(partes)}")
    Path(destino).write_text(cabecalho(W, H, estilo) + "\n".join(linhas) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--estilo", choices=["aula", "reels"], required=True)
    ap.add_argument("--correcoes")
    ap.add_argument("--sem-caixa-alta", action="store_true")
    ap.add_argument("--cor-destaque", default="FFD400", help="cor RGB hex da palavra falada (reels)")
    ap.add_argument("--fonte")
    ap.add_argument("--altura", type=float, default=0.68, help="(reels) posição vertical da legenda, 0=topo 1=base")
    a = ap.parse_args()

    video = Path(a.video).resolve()
    base = video.with_suffix("")
    trans = ler_json(f"{base}.palavras.json")
    cor = carregar_correcoes(a.correcoes)
    if a.estilo == "aula":
        info = sondar(video)
        n = gerar_srt(trans, f"{base}.srt", cor)
        gerar_ass_aula(trans, f"{base}.aula.ass", info["largura"], info["altura"], cor, a.fonte or "Arial")
        print(f"OK: {base.name}.srt ({n} legendas) e {base.name}.aula.ass")
    else:
        gerar_ass_reels(trans, f"{base}.reels.ass", cor, not a.sem_caixa_alta, a.cor_destaque,
                        a.fonte or "Arial Black", a.altura)
        print(f"OK: {base.name}.reels.ass")


if __name__ == "__main__":
    main()
