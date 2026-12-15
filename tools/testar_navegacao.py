"""Testa os botões de uma animação com voz, no Chromium (Playwright), como um aluno usaria.

Uso (depois do embutir_narracao.py; leva ~30 s):
  .venv\\Scripts\\python.exe tools\\testar_navegacao.py <pasta-da-animacao | index.html>

Confere: Assistir toca · Pausar congela voz e animação · Continuar retoma do mesmo ponto ·
▶▶ durante a reprodução continua tocando · "resize" da barra do celular não reinicia a etapa ·
desligar o som não trava o avanço · ◀ com a animação pausada · espaço alterna uma vez só · sem erros de JS.
Sai com código 1 se algo falhar.
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

alvo = Path(sys.argv[1]).resolve()
url = (alvo / "index.html" if alvo.is_dir() else alvo).as_uri()
INIT = "window.__au=[];const _A=window.Audio;window.Audio=function(...a){const x=new _A(...a);window.__au.push(x);return x;};"


def estado(pg):
    return pg.evaluate("""() => { const a = window.__au[0]; return {
      etapa: document.getElementById('cont').textContent, botao: document.getElementById('btnPlay').textContent,
      audioPausado: a ? a.paused : null, t: a ? +a.currentTime.toFixed(2) : null } }""")


ok = True


def checa(nome, cond, e=""):
    global ok
    ok &= bool(cond)
    print("OK   " if cond else "FALHA", nome, "" if cond else e)


with sync_playwright() as p:
    b = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    pg = b.new_page(viewport={"width": 1280, "height": 720})
    erros = []
    pg.on("pageerror", lambda e: erros.append(str(e)))
    pg.add_init_script(INIT)
    pg.goto(url)
    pg.wait_for_selector("body[data-pronto='1']")
    if pg.evaluate("window.__au.length") == 0 or not pg.is_visible("#btnSom"):
        print("Aviso: animação sem narração embutida; os testes de voz não valem.")

    pg.click("#btnAssistir"); pg.wait_for_timeout(1500)
    e = estado(pg); checa("Assistir começa a tocar", e["botao"].endswith("Pausar") and e["audioPausado"] is False, e)

    pg.click("#btnPlay"); pg.wait_for_timeout(300); e1 = estado(pg); pg.wait_for_timeout(1500); e2 = estado(pg)
    checa("Pausar congela a voz e a etapa", e1["audioPausado"] and e1["t"] == e2["t"] and e1["etapa"] == e2["etapa"]
          and "Continuar" in e2["botao"], (e1, e2))

    pg.click("#btnPlay"); pg.wait_for_timeout(600); e3 = estado(pg)
    checa("Continuar retoma do mesmo ponto", e3["audioPausado"] is False and e3["t"] > e2["t"] and e3["etapa"] == e2["etapa"], e3)

    pg.click("#btnProx"); pg.wait_for_timeout(600); e4 = estado(pg)
    checa("▶▶ durante a reprodução continua tocando", e4["etapa"].startswith("2 ") and e4["botao"].endswith("Pausar")
          and e4["audioPausado"] is False, e4)

    t0 = estado(pg)["t"]; pg.set_viewport_size({"width": 1280, "height": 660}); pg.wait_for_timeout(700); e5 = estado(pg)
    checa("resize sem trocar de orientação não reinicia a etapa", e5["t"] > t0 and e5["etapa"] == e4["etapa"], (t0, e5))

    # sem som, cada etapa espera o tempo de leitura da legenda (até ~12 s nas longas): avançar em até 20 s = não travou
    pg.click("#btnSom")
    for _ in range(40):
        pg.wait_for_timeout(500); e6 = estado(pg)
        if e6["etapa"] != e5["etapa"]:
            break
    checa("desligar o som não trava o avanço automático", e6["etapa"] != e5["etapa"], e6)
    pg.click("#btnSom")

    pg.click("#btnPlay"); pg.wait_for_timeout(300); pg.click("#btnAnt"); pg.wait_for_timeout(700); e7 = estado(pg)
    checa("◀ com a animação pausada mostra a etapa (sem ficar 'Continuar')", not e7["botao"].endswith("Continuar"), e7)

    pg.evaluate("document.activeElement && document.activeElement.blur()")
    antes = estado(pg)["botao"]; pg.keyboard.press("Space"); pg.wait_for_timeout(300); depois = estado(pg)["botao"]
    checa("espaço alterna Pausar/Continuar uma vez só", antes != depois and (antes.endswith("Pausar") == depois.endswith("Continuar")), (antes, depois))

    checa("sem erros de JS", not erros, erros)
    b.close()

print("RESULTADO:", "tudo OK" if ok else "há falhas")
sys.exit(0 if ok else 1)
