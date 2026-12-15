"""Gera narração com a voz do professor (clonada localmente na GPU) a partir de um roteiro.

  .venv-chatterbox\\Scripts\\python.exe tools\\narrar.py ROTEIRO.json [--saida pasta] [--so 3,5] [--tentativas 3]
        [--motor qwen|chatterbox] [--amostra X.wav] [--sem-conferir]

MOTOR (teste às cegas do professor em 14/12/2026: Qwen3-TTS nota 4,83 contra 2,67 do Chatterbox antigo):
  qwen (padrão)  Qwen3-TTS 1.7B Base, clonando um trecho de FALA ESPONTÂNEA de aula (projetos\\_voz\\referencia.wav +
                 referencia.txt com a transcrição exata). Gera em lote (mais rápido que o tempo real) e já sai no ritmo
                 natural do professor; o sincronizar/embutir aplica só 1,08x (atempo leve, pedido em 14/12/2026;
                 o rubberband piorou a qualidade). Temperatura 0,7; referência com perguntas reais.
                 Roda no .venv-qwen3tts; se for chamado por outro Python, o script se reabre lá sozinho.
  chatterbox     o motor antigo (Chatterbox Multilingual + amostra lida, expressividade 0.35 / guia 0.3, pedia 1,15x).

ROTEIRO.json: [{"id": "e01", "texto": "Memória principal: guarda os programas..."}, ...]
Gera, na pasta de saída (padrão: <roteiro>_audio/):
  e01.wav, e02.wav ...   (24 kHz, um por trecho: a MELHOR tentativa)
  tentativas/            todas as tentativas (e01_t1.wav, e01_t2.wav ...)
  narracao.json          (id, texto falado, arquivo, duração, conferência)

Pronúncia: glossario/pronuncia.txt, aplicada antes da síntese. Uma regra pode ter alternativas separadas por "|":
  CPU => cepeú | cê-pê-u      (1ª = padrão; as outras entram se a conferência reprovar a 1ª)

SIGLAS — no Chatterbox, grafia FUNDIDA ("cepeú", teste de 2026-11-20). No Qwen (14/12/2026), grafia MISTA: fundida
quando todas as letras têm nome simples (CPU, GPU, IA) e letras separadas quando alguma tem nome longo (RTX ->
"érre tê xis", SSD -> "ésse ésse dê"); a fundida saía "RTXIS" / "SE CD". Toda fala é CONFERIDA:
  1. o Whisper (tools/conferir_fala.py, no .venv) transcreve cada fala e confere a frase e cada sigla
     ("RTXIS" no lugar de "RTX" reprova);
  2. o fim de cada fala é medido: terminar com a voz ainda soando = FIM CORTADO, reprova;
  3. reprovada -> refaz com outra semente; reprovada de novo -> usa a grafia alternativa (hífen);
  4. fica a melhor tentativa; o que não se resolver sai como [VER] no relatório.
Siglas sem regra (2 a 6 maiúsculas, ex.: SSD, PS5, FP32, GPUs) são soletradas sozinhas e o script avisa quais
foram; siglas lidas como palavra (RAM, ULA, NASA) precisam de regra própria.
A amostra fica SÓ neste PC; nada é enviado para fora.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PY_WHISPER = RAIZ / ".venv" / "Scripts" / "python.exe"
PY_QWEN = RAIZ / ".venv-qwen3tts" / "Scripts" / "python.exe"
QWEN_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-Base"
REFERENCIA = RAIZ / "projetos" / "_voz" / "referencia.wav"     # fala espontânea (+ referencia.txt)
AMOSTRA_ANTIGA = RAIZ / "projetos" / "_voz" / "amostra.wav"     # texto lido (motor chatterbox)
CAUDA = 4                # quadros de silêncio (0,08 s cada) somados ao fim de cada fala do Qwen antes de decodificar
LOTE = 6                                                          # falas por lote no Qwen (~8 GB de VRAM)
VELOCIDADE = {"qwen": 1.08, "chatterbox": 1.15}   # aceleração depois (sincronizar/embutir). Qwen: 1,08 pedido em 14/12/2026 (atempo; rubberband piorou)
TEMPERATURA = 0.7        # sorteio do Qwen (modelo: 0.9). 0.7 venceu o teste às cegas 2 (14/12/2026): menos sotaque solto
# Como soletrar siglas (estudos de 14/12/2026):
#  - Chatterbox: sempre a FUNDIDA do glossário ("cepeú"); espaço entre as letras arrasta a voz.
#  - Qwen ("mista"): a fundida soou melhor ao professor em CPU/GPU (letras de nome simples: cê, gê, pê, u), mas
#    falhou quando a sigla tem letra de nome "longo" (érre, ésse, xis…): RTX virou "RTXIS", SSD virou "SE CD".
#    Nessas, letras SEPARADAS ("érre tê xis") acertaram 18/18 no Whisper. Alternativa sempre: a hifenizada.
SOLETRAR = {"qwen": "mista", "chatterbox": "fundida"}
SIMPLES = set("ABCDEGIKOPQTUVZ")   # letras cujo nome é uma sílaba simples: fundem bem (cepeú, gepeú, iá)
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def eh_sigla(chave: str) -> bool:
    """Regra que deve ser conferida como sigla (CPU, PS2, RTX 3060, SPEs); não E/S nem termos minúsculos."""
    return "/" not in chave and bool(re.search(r"[A-Z]{2}|[A-Z]\d|\d[A-Z]", chave))


def carregar_pronuncia() -> list[dict]:
    arq = RAIZ / "glossario" / "pronuncia.txt"
    regras = []
    if arq.exists():
        for linha in arq.read_text(encoding="utf-8-sig").splitlines():
            if "=>" in linha and not linha.strip().startswith("#"):
                e, c = (x.strip() for x in linha.split("=>", 1))
                regras.append({"rx": re.compile(rf"(?<![\w]){re.escape(e)}(?![\w])"), "chave": e,
                               "opcoes": [o.strip() for o in c.split("|") if o.strip()],
                               # conferida = sigla SOLETRADA (tem alternativa "|"); RAM => ram, KB => quilobáites não
                               "sigla": eh_sigla(e) and "|" in c})
    return regras


UNI = "zero um dois três quatro cinco seis sete oito nove dez onze doze treze quatorze quinze dezesseis dezessete dezoito dezenove".split()
DEZ = ["", "", "vinte", "trinta", "quarenta", "cinquenta", "sessenta", "setenta", "oitenta", "noventa"]
CEN = ["", "cento", "duzentos", "trezentos", "quatrocentos", "quinhentos", "seiscentos", "setecentos", "oitocentos", "novecentos"]


def por_extenso(n: int) -> str:
    """Números de 0 a 9999 por extenso (o suficiente para anos, endereços e contas de aula)."""
    if n < 20:
        return UNI[n]
    if n < 100:
        d, u = divmod(n, 10)
        return DEZ[d] + (f" e {UNI[u]}" if u else "")
    if n == 100:
        return "cem"
    if n < 1000:
        c, r = divmod(n, 100)
        return CEN[c] + (f" e {por_extenso(r)}" if r else "")
    m, r = divmod(n, 1000)
    base = "mil" if m == 1 else f"{por_extenso(m)} mil"
    if not r:
        return base
    return base + (" e " if r < 100 or r % 100 == 0 else " ") + por_extenso(r)


LETRA = dict(A="á", B="bê", C="cê", D="dê", E="é", F="éfe", G="gê", H="agá", I="í", J="jóta", K="cá", L="éle", M="ême",
             N="êne", O="ó", P="pê", Q="quê", R="érre", S="ésse", T="tê", U="ú", V="vê", W="dáblio", X="xis", Y="ípsilon", Z="zê")
SIGLA = re.compile(r"(?<![\w-])([A-Z]{2,6})(s?)(\d*)(?![\w])")


def sem_acento(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def fundir(letras: str) -> str:
    """CPU -> cepeú · SSD -> esseessedê: uma palavra só, acento só na última letra (tônica no fim)."""
    nomes = [LETRA[c] for c in letras]
    return "".join(sem_acento(n) for n in nomes[:-1]) + nomes[-1]


def soletrar_opcoes(m: re.Match) -> list[str]:
    """GPUs -> [gepeús, gê-pê-ús] · PS5 -> [peésse 5, pê-ésse 5] (o número vira extenso depois)."""
    resto = m.group(2) + (" " + m.group(3) if m.group(3) else "")
    return [fundir(m.group(1)) + resto, "-".join(LETRA[c] for c in m.group(1)) + resto]


def espacar(opcoes: list[str]) -> list[str]:
    """Grafias de sigla para o Qwen: letras separadas ("cê pê u") e, de alternativa, a hifenizada ("cê-pê-u")."""
    hif = [o for o in opcoes if "-" in o]
    return [hif[0].replace("-", " "), hif[0]] if hif else opcoes


def preparar_texto(t: str, regras: list[dict], escolha: dict | None = None, soletrar: str = "fundida") -> tuple[str, dict]:
    """Devolve (texto falado, siglas usadas {sigla escrita: nº de grafias}). escolha = {sigla: índice da grafia}.
    soletrar = "fundida" (cepeú | cê-pê-u), "espacada" (cê pê u | cê-pê-u) ou "mista" (Qwen: fundida se todas as
    letras da sigla têm nome simples, senão espaçada)."""
    def espaca(sigla: str) -> bool:
        return soletrar == "espacada" or (soletrar == "mista" and not set(re.findall(r"[A-Z]", sigla)) <= SIMPLES)
    escolha = escolha or {}
    usadas: dict[str, int] = {}
    auto: list[str] = []

    for r in regras:
        def troca(m, r=r):
            ops = espacar(r["opcoes"]) if r["sigla"] and espaca(r["chave"]) else r["opcoes"]
            if r["sigla"]:
                usadas[r["chave"]] = len(ops)
            return ops[min(escolha.get(r["chave"], 0), len(ops) - 1)]
        t = r["rx"].sub(troca, t)

    def troca_auto(m):
        ops = soletrar_opcoes(m)
        if espaca(m.group(1)):
            ops = espacar(ops)
        usadas[m.group(0)] = len(ops)
        auto.append(m.group(0))
        return ops[min(escolha.get(m.group(0), 0), len(ops) - 1)]
    t = SIGLA.sub(troca_auto, t)                 # siglas sem regra no glossário
    t = re.sub(r"[◀▶⚠▮→←↺❚]", "", t)          # símbolos de interface não são lidos
    t = re.sub(r"\s*—\s*", ", ", t)            # travessão vira pausa curta
    t = re.sub(r"[\"“”]", "", t)
    t = re.sub(r"(\d+)\s*\+\s*(\d+)\s*=\s*(\d+)", r"\1 mais \2 é igual a \3", t)
    t = re.sub(r"\s*=\s*", " igual a ", t)
    t = re.sub(r"\s*\+\s*", " mais ", t)
    t = re.sub(r"\d{1,4}", lambda m: por_extenso(int(m.group())), t)  # números por extenso
    preparar_texto.auto = auto
    return re.sub(r"\s+", " ", t).strip(), usadas


def conferir(cands: list[dict], pasta: Path) -> dict | None:
    """Roda o Whisper (no .venv) sobre as tentativas. Devolve {id: {nota, falhas, ouvido}} ou None se falhar."""
    ped, res = pasta / "_conferir_pedido.json", pasta / "_conferir_resultado.json"
    ped.write_text(json.dumps([{"id": c["id"], "arquivo": str(c["arq"]), "texto": c["texto"], "siglas": c["siglas"]}
                               for c in cands], ensure_ascii=False), encoding="utf-8")
    r = subprocess.run([str(PY_WHISPER), str(RAIZ / "tools" / "conferir_fala.py"), str(ped), str(res)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0 or not res.exists():
        print("ERRO na conferência com o Whisper (as falas ficam SEM conferência):\n" + (r.stderr or r.stdout)[-1500:])
        return None
    out = json.loads(res.read_text(encoding="utf-8"))
    ped.unlink(missing_ok=True)
    res.unlink(missing_ok=True)
    return out


def limite_tokens(textos: list[str]) -> int:
    """Teto de duração do lote (o Qwen fala ~12 códigos/s). Às vezes uma fala não "termina" e o lote inteiro gera
    sem parar até encher a memória da GPU (aconteceu no estudo de 14/12/2026): fala real ≈ 14 caracteres/s, então
    caracteres/7 + 4 s sobra com folga e corta a fala desandada, que a conferência do Whisper reprova e refaz."""
    return int(12 * (max(len(t) for t in textos) / 7 + 4))


class MotorQwen:
    def __init__(self, ref: Path):
        import torch
        from qwen_tts import Qwen3TTSModel
        txt = ref.with_suffix(".txt")
        if not txt.exists():
            sys.exit(f"ERRO: falta {txt.name} (transcrição exata de {ref.name}), exigida pelo Qwen3-TTS.")
        self.torch = torch
        self.m = Qwen3TTSModel.from_pretrained(QWEN_ID, device_map="cuda:0", dtype=torch.bfloat16, attn_implementation="sdpa")
        p = self.m.create_voice_clone_prompt(ref_audio=str(ref), ref_text=txt.read_text(encoding="utf-8").strip())
        self.p = p[0] if isinstance(p, list) else p
        # CORTE NO FIM (achado em 14/12/2026): o Qwen para de gerar códigos logo na última sílaba e o decodificador
        # não tem "o depois" para terminar o som: a fala acabava com a voz ainda soando (fim de palavra comido).
        # Acrescentar alguns quadros de SILÊNCIO aos códigos antes de decodificar deixa o som decair naturalmente.
        import numpy as np
        sil = self.m.model.speech_tokenizer.encode(np.zeros(24000, dtype=np.float32), sr=24000).audio_codes[0]
        gerar_codigos = self.m.model.generate
        def com_cauda(*a, **k):
            cs, x = gerar_codigos(*a, **k)
            return [torch.cat([c, sil[:CAUDA].to(c.device, c.dtype)], 0) for c in cs], x
        self.m.model.generate = com_cauda

    def gerar(self, textos: list[str], semente: int):
        """Lista de (áudio numpy float32, taxa), em lotes."""
        self.torch.manual_seed(semente)
        out = []
        for i in range(0, len(textos), LOTE):
            parte = textos[i:i + LOTE]
            ws, sr = self.m.generate_voice_clone(text=parte, language=["Portuguese"] * len(parte),
                                                 voice_clone_prompt=[self.p] * len(parte),
                                                 temperature=TEMPERATURA, subtalker_temperature=TEMPERATURA,
                                                 max_new_tokens=limite_tokens(parte))
            out += [(w, sr) for w in ws]
        return out


class MotorChatterbox:
    def __init__(self, ref: Path, expressividade: float, ritmo: float):
        import torch
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        self.torch, self.ref, self.exp, self.cfg = torch, ref, expressividade, ritmo
        self.m = ChatterboxMultilingualTTS.from_pretrained(device="cuda" if torch.cuda.is_available() else "cpu")

    def gerar(self, textos: list[str], semente: int):
        out = []
        for t in textos:
            self.torch.manual_seed(semente)
            w = self.m.generate(t, language_id="pt", audio_prompt_path=str(self.ref), exaggeration=self.exp, cfg_weight=self.cfg)
            out.append((w.squeeze(0).cpu().numpy(), self.m.sr))
        return out


def fim_cortado(w, sr: int) -> bool:
    """A fala termina com a voz ainda soando? (últimos 30 ms a menos de 30 dB do pico = som cortado no meio)"""
    import numpy as np
    w = np.asarray(w, dtype=np.float32)
    n = max(1, int(0.03 * sr))
    pico = float(np.abs(w).max()) + 1e-9
    fim = float(np.sqrt(np.mean(w[-n:] ** 2))) + 1e-9
    return bool(20 * np.log10(fim / pico) > -30)


def nota_cand(c: dict) -> tuple:
    conf = c.get("conf") or {"falhas": c["siglas"], "nota": 0}
    return (not c.get("cortado"), -len(conf["falhas"]), conf["nota"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("roteiro")
    ap.add_argument("--motor", choices=["qwen", "chatterbox"], default="qwen")
    ap.add_argument("--amostra", help="referência da voz (padrão: _voz\\referencia.wav no qwen, _voz\\amostra.wav no chatterbox). "
                                      "No qwen precisa de um .txt com a transcrição exata ao lado; sem ele, usa a referência padrão")
    ap.add_argument("--saida")
    ap.add_argument("--so", default="", help="gera só estes ids/índices (ex.: e03,e05)")
    # Padrão escolhido pelo professor (opção C): menos sotaque, entonação natural.
    ap.add_argument("--expressividade", type=float, default=0.35, help="0.25 contido … 0.8 animado")
    ap.add_argument("--ritmo", type=float, default=0.3, help="cfg/guia: menor = segue mais a amostra (menos sotaque), fala mais lenta")
    ap.add_argument("--semente", type=int, default=42)
    ap.add_argument("--tentativas", type=int, default=3, help="máximo de tentativas por fala reprovada na conferência")
    ap.add_argument("--limiar", type=float, default=0.7, help="semelhança mínima roteiro x Whisper (por fala)")
    ap.add_argument("--sem-conferir", action="store_true", help="não confere com o Whisper (mais rápido, sem garantia)")
    a = ap.parse_args()

    roteiro = json.loads(Path(a.roteiro).read_text(encoding="utf-8-sig"))
    saida = Path(a.saida) if a.saida else Path(a.roteiro).with_suffix("").parent / (Path(a.roteiro).stem + "_audio")
    (saida / "tentativas").mkdir(parents=True, exist_ok=True)
    so = {x.strip() for x in a.so.split(",") if x.strip()}
    regras = carregar_pronuncia()
    alvo = [it for i, it in enumerate(roteiro, 1) if not so or it["id"] in so or str(i) in so]

    if a.motor == "qwen":
        try:
            import qwen_tts  # noqa: F401
        except ImportError:                       # chamado pelo .venv-chatterbox (comandos antigos): reabre no .venv-qwen3tts
            if not PY_QWEN.exists():
                sys.exit("ERRO: falta o ambiente .venv-qwen3tts (Qwen3-TTS). Use --motor chatterbox ou recrie o ambiente.")
            sys.exit(subprocess.run([str(PY_QWEN), str(Path(__file__).resolve()), *sys.argv[1:]]).returncode)
        ref = Path(a.amostra).resolve() if a.amostra else REFERENCIA
        if ref == AMOSTRA_ANTIGA.resolve() or not ref.with_suffix(".txt").exists():
            if a.amostra:   # comandos antigos passam a amostra LIDA: no qwen vale a referência de fala espontânea
                print(f"Aviso: no motor qwen, {ref.name} (lida ou sem transcrição .txt) é trocada pela referência espontânea {REFERENCIA.name}.")
            ref = REFERENCIA
    else:
        ref = Path(a.amostra) if a.amostra else AMOSTRA_ANTIGA

    import numpy as np
    import soundfile as sf
    import torch

    if not torch.cuda.is_available():
        print("Aviso: GPU não disponível, vai ser bem mais lento (CPU).")
    t0 = time.time()
    motor = MotorQwen(ref) if a.motor == "qwen" else MotorChatterbox(ref, a.expressividade, a.ritmo)
    print(f"Motor {a.motor} carregado em {time.time() - t0:.0f}s (referência: {ref.name}).")

    def gerar(pedidos: list[tuple[dict, dict]], k: int) -> list[dict]:
        """pedidos = [(item, escolha de grafias)] -> candidatos da tentativa k (gerados juntos, em lote no qwen)."""
        prep = []
        for item, escolha in pedidos:
            falado, usadas = preparar_texto(item["texto"], regras, escolha, SOLETRAR[a.motor])
            if k == 1 and preparar_texto.auto:
                print(f"  {item['id']}: siglas sem regra no glossário (soletradas sozinhas): {', '.join(sorted(set(preparar_texto.auto)))}")
            prep.append((item, escolha, falado, usadas))
        t1 = time.time()
        audios = motor.gerar([p[2] for p in prep], a.semente + 1000 * (k - 1))
        total = sum(len(w) / sr for w, sr in audios)
        print(f"  tentativa {k}: {len(prep)} fala(s), {total:.1f}s de áudio em {time.time() - t1:.1f}s")
        res = []
        for (item, escolha, falado, usadas), (w, sr) in zip(prep, audios):
            arq = saida / "tentativas" / f"{item['id']}_t{k}.wav"
            sf.write(str(arq), np.asarray(w, dtype=np.float32), sr)
            res.append({"id": item["id"], "texto": item["texto"], "falado": falado, "arq": arq, "dur": round(len(w) / sr, 2),
                        "siglas": list(usadas), "grafias": usadas, "escolha": dict(escolha), "k": k,
                        "cortado": fim_cortado(w, sr)})
        return res

    cands = {c["id"]: [c] for c in gerar([(it, {}) for it in alvo], 1)}
    conferida = not a.sem_conferir
    pend = list(cands)
    for k in range(1, a.tentativas + 1):
        if not conferida or not pend:
            break
        novos = [cands[i][-1] for i in pend]
        print(f"Conferindo {len(novos)} fala(s) com o Whisper…")
        res = conferir(novos, saida)
        if res is None:
            conferida = False
            break
        for c in novos:
            c["conf"] = res.get(c["id"])
        pend = [c["id"] for c in novos if c["cortado"] or
                (c["conf"] and (c["conf"]["falhas"] or c["conf"]["nota"] < a.limiar))]
        if k == a.tentativas or not pend:
            break
        pedidos = []
        for i in pend:
            ult = cands[i][-1]
            escolha = dict(ult["escolha"])
            # tentativa 2: mesma grafia, outra semente · tentativa 3+: grafia alternativa da sigla reprovada
            for s_ in ult["conf"]["falhas"]:
                escolha[s_] = min(k // 2, ult["grafias"].get(s_, 1) - 1)
            pedidos.append((next(it for it in alvo if it["id"] == i), escolha))
        for c in gerar(pedidos, k + 1):
            cands[c["id"]].append(c)

    meta_arq = saida / "narracao.json"
    meta = {m["id"]: m for m in json.loads(meta_arq.read_text(encoding="utf-8"))} if meta_arq.exists() else {}
    print("\nResultado:" if conferida else "\nResultado (sem conferência):")
    ver = []
    for it in alvo:
        melhor = max(cands[it["id"]], key=nota_cand) if conferida else cands[it["id"]][-1]
        destino = saida / f"{it['id']}.wav"
        shutil.copyfile(melhor["arq"], destino)
        conf = melhor.get("conf")
        meta[it["id"]] = {"id": it["id"], "texto": it["texto"], "falado": melhor["falado"], "arquivo": destino.name,
                          "motor": a.motor, "velocidade": VELOCIDADE[a.motor],
                          "duracao": melhor["dur"], "tentativa": melhor["k"], "tentativas": len(cands[it["id"]]),
                          "fim_cortado": melhor["cortado"],
                          **({"conferencia": conf} if conf else {})}
        if conf:
            ok = not conf["falhas"] and conf["nota"] >= a.limiar and not melhor["cortado"]
            if not ok:
                ver.append(it["id"])
            sig = (" · siglas: " + ", ".join(f"{s}{' ✗' if s in conf['falhas'] else ' ✓'}" for s in melhor["siglas"])
                   if melhor["siglas"] else "")
            print(f"  [{'OK ' if ok else 'VER'}] {it['id']} {conf['nota']:.0%} (tentativa {melhor['k']} de "
                  f"{len(cands[it['id']])}){sig}{' · FIM CORTADO' if melhor['cortado'] else ''}\n        ouvido: {conf['ouvido']}")

    ordem = [m["id"] for m in roteiro]
    meta_arq.write_text(json.dumps([meta[k] for k in ordem if k in meta], ensure_ascii=False, indent=2), encoding="utf-8")
    if ver:
        print(f"\nAtenção: ouça {', '.join(ver)}. Se a sigla saiu errada, ajuste a grafia no glossario\\pronuncia.txt "
              f"(ex.: acrescente uma alternativa com \"|\") e rode de novo com --so {','.join(ver)}.")
    print(f"OK: {saida}")


if __name__ == "__main__":
    main()
