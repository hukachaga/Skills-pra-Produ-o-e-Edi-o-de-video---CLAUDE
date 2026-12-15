"""Baixa o GSAP 3.15.1 (grátis, licença "Standard No Charge" da GreenSock/Webflow) e monta tools/web/gsap-estudio.min.js
(gsap + DrawSVG + MotionPath + CustomEase num arquivo só), que os motores de animação usam. Copia também para as pastas
referencia/ das skills reels-animado e aula-com-animacao. Rode uma vez depois de clonar:
  .venv\\Scripts\\python.exe tools\\baixar_gsap.py
"""
from pathlib import Path
from urllib.request import urlopen

RAIZ = Path(__file__).resolve().parent.parent
BASE = "https://cdn.jsdelivr.net/npm/gsap@3.15.1/dist/"
ARQS = ["gsap.min.js", "DrawSVGPlugin.min.js", "MotionPathPlugin.min.js", "CustomEase.min.js"]


def main():
    partes = []
    for a in ARQS:
        with urlopen(BASE + a, timeout=60) as r:
            partes.append(r.read().decode("utf-8"))
        print("baixado:", a)
    junto = "\n;\n".join(partes)
    destinos = [RAIZ / "tools" / "web" / "gsap-estudio.min.js",
                RAIZ / ".claude" / "skills" / "reels-animado" / "referencia" / "gsap-estudio.min.js",
                RAIZ / ".claude" / "skills" / "aula-com-animacao" / "referencia" / "gsap-estudio.min.js"]
    for d in destinos:
        d.parent.mkdir(parents=True, exist_ok=True)
        d.write_text(junto, encoding="utf-8")
        print("OK:", d.relative_to(RAIZ))


if __name__ == "__main__":
    main()
