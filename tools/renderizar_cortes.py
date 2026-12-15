"""Aplica a lista de cortes (EDL) e gera o vídeo editado + transcrição/legenda já re-sincronizadas.

Uso:
  python tools/renderizar_cortes.py VIDEO [--saida NOME_EDITADO.mp4] [--fade-ms 8]

Lê  <nome>.cortes.json e <nome>.palavras.json
Gera <nome>_EDITADO.mp4, <nome>_EDITADO.palavras.json, <nome>_EDITADO.srt
"""
from __future__ import annotations

import argparse
import tempfile
import time
from pathlib import Path

from comum import FFMPEG, args_video, ler_json, rodar, salvar_json, sondar, tc_curto
from legendas import gerar_srt


def remapear(trans: dict, mantidos: list[dict], removidos: list[dict] = ()) -> dict:
    """Leva os tempos das palavras para a linha do tempo editada."""
    mapa, off = [], 0.0
    for t in mantidos:
        mapa.append((t["inicio"], t["fim"], off, t["velocidade"]))
        off += (t["fim"] - t["inicio"]) / t["velocidade"]

    def conv(x: float) -> float | None:
        for ini, fim, o, v in mapa:
            if ini - 1e-3 <= x <= fim + 1e-3:
                return round(o + (min(max(x, ini), fim) - ini) / v, 3)
        return None

    todas = [w for s in trans["segmentos"] for w in s["palavras"]]
    # palavra -> trecho: pelo índice gravado em propor_cortes (robusto a erros de tempo do Whisper);
    # trechos criados à mão (sem índice) usam o tempo do meio da palavra.
    dono: dict[int, dict] = {}
    for t in mantidos:
        if "palavras" in t:
            for k in range(t["palavras"][0], t["palavras"][1] + 1):
                dono[k] = t
    removidas = {k for t in removidos if "palavras" in t for k in range(t["palavras"][0], t["palavras"][1] + 1)}
    for k, w in enumerate(todas):
        if k not in dono and k not in removidas:
            meio = (w["inicio"] + w["fim"]) / 2
            t = next((t for t in mantidos if "palavras" not in t and t["inicio"] <= meio <= t["fim"]), None)
            if t:
                dono[k] = t

    pals = []
    for k, w in enumerate(todas):
        t = dono.get(k)
        if t is None:
            continue  # palavra caiu num trecho removido
        ini = conv(min(max(w["inicio"], t["inicio"]), t["fim"]))
        fim = conv(min(max(w["fim"], t["inicio"]), t["fim"]))
        pals.append({**w, "inicio": ini, "fim": max(fim, ini + 0.05)})
    if pals and pals[0]["inicio"] < 0:
        pals[0]["inicio"] = 0.0
    pals.sort(key=lambda w: w["inicio"])  # trechos podem ter sido reordenados ("ordem")
    segs, atual = [], []
    for w in pals:  # re-segmenta por pausas/frases para leitura
        if atual and (w["inicio"] - atual[-1]["fim"] > 0.8 or (atual[-1]["palavra"][-1:] in ".?!" and len(atual) > 6)):
            segs.append(atual)
            atual = []
        atual.append(w)
    if atual:
        segs.append(atual)
    segs = [{"inicio": s[0]["inicio"], "fim": s[-1]["fim"], "texto": " ".join(p["palavra"] for p in s), "palavras": s}
            for s in segs]
    return {**trans, "segmentos": segs, "duracao": round(off, 3)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--saida")
    ap.add_argument("--fade-ms", type=float, default=8, help="micro-fade de áudio em cada junção (evita estalos)")
    a = ap.parse_args()

    video = Path(a.video).resolve()
    base = video.with_suffix("")
    edl = ler_json(f"{base}.cortes.json")
    info = sondar(video)
    # "ordem" (opcional) permite reordenar trechos, ex.: trazer o gancho do Reels para o início
    mantidos = sorted((t for t in edl["trechos"] if t["manter"]), key=lambda t: (t.get("ordem", 10**6), t["inicio"]))
    if not mantidos:
        raise SystemExit("Nenhum trecho marcado para manter.")
    saida = Path(a.saida) if a.saida else video.with_name(f"{video.stem}_EDITADO.mp4")

    f = a.fade_ms / 1000
    partes, rot = [], []
    for k, t in enumerate(mantidos):
        ini, fim, v = t["inicio"], t["fim"], float(t.get("velocidade", 1.0))
        d = (fim - ini) / v
        vf = f"[0:v]trim=start={ini:.3f}:end={fim:.3f},setpts=(PTS-STARTPTS)/{v:g}[v{k}]"
        partes.append(vf)
        rot.append(f"[v{k}]")
        if info["tem_audio"]:
            af = f"[0:a]atrim=start={ini:.3f}:end={fim:.3f},asetpts=PTS-STARTPTS"
            if v != 1.0:
                af += f",atempo={v:g},volume=0.4"  # trechos acelerados: áudio mais baixo
            if d > 4 * f:
                af += f",afade=t=in:d={f:.3f},afade=t=out:st={d - f:.3f}:d={f:.3f}"
            partes.append(af + f"[a{k}]")
            rot.append(f"[a{k}]")
    n = len(mantidos)
    partes.append("".join(rot) + f"concat=n={n}:v=1:a={1 if info['tem_audio'] else 0}[vout]" +
                  ("[aout]" if info["tem_audio"] else ""))
    grafo = ";\n".join(partes)

    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tmp:
        tmp.write(grafo)
    cmd = [FFMPEG, "-y", "-v", "error", "-stats", "-i", str(video), "-/filter_complex", tmp.name,
           "-map", "[vout]"]
    if info["tem_audio"]:
        cmd += ["-map", "[aout]", "-c:a", "aac", "-b:a", "256k", "-ar", "48000"]
    cmd += args_video("intermediario") + ["-fps_mode", "cfr", "-r", f"{info['fps']:.3f}",
                                         "-movflags", "+faststart", str(saida)]
    t0 = time.time()
    rodar(cmd)
    Path(tmp.name).unlink(missing_ok=True)

    # transcrição e legenda re-sincronizadas
    pal = Path(f"{base}.palavras.json")
    if pal.exists():
        novo = remapear(ler_json(pal), mantidos, [t for t in edl["trechos"] if not t["manter"]])
        salvar_json(saida.with_suffix("").as_posix() + ".palavras.json", novo)
        gerar_srt(novo, saida.with_suffix(".srt"))
        with open(saida.with_suffix(".txt"), "w", encoding="utf-8") as ftxt:
            for s in novo["segmentos"]:
                ftxt.write(f"[{tc_curto(s['inicio'])}] {s['texto']}\n")

    nova = sondar(saida)
    print(f"OK: {saida.name}  {tc_curto(info['duracao'])} → {tc_curto(nova['duracao'])} "
          f"({n} trechos, {time.time() - t0:.0f}s de render)")


if __name__ == "__main__":
    main()
