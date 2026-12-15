---
name: reels-animado
description: Cria um Reels vertical 1080x1920 (Instagram/TikTok/Shorts) 100% animado, sem gravação, só a partir de um tema e do que o professor quer abordar (tecnologia, computação, IA, jogos). Faz roteiro com gancho e checagem de fatos, animação HTML baseada em tempo renderizada quadro a quadro, narração com a voz clonada do professor, legenda dinâmica, MP4 a −14 LUFS, capa e texto do post. Use quando o professor pedir "Reels animado", "faz um Reels sobre X", "vídeo curto explicando Y" sem mandar gravação. Se ele mandar um vídeo gravado, use a skill reels-9x16.
---

# Reels animado (tema → MP4 vertical com a voz do professor)

Entrada típica: `/reels-animado <tema> — <o que quer abordar> [disciplina/glossário]`

Ferramentas (a partir de `<pasta do estúdio>`):
- `.venv-qwen3tts\Scripts\python.exe tools\narrar.py` para a voz (Qwen3-TTS + `projetos\_voz\referencia.wav`, fala
  espontânea; vencedor do teste às cegas de 14/12/2026. O comando antigo pelo `.venv-chatterbox` também funciona: reabre
  sozinho no ambiente certo).
- `.venv\Scripts\python.exe tools\renderizar_animacao.py` com os subcomandos `sincronizar`, `painel`, `renderizar` e `capa`.
- `legendas.py` e `finalizar.py`, chamados pelo `renderizar --finalizar`.

Referência de qualidade e **motor**: `referencia/motor-reels.html` (nesta pasta), que é o Reels de teste
"Por que a GPU é melhor que a CPU para treinar IA?" (`projetos\reels\2026-11-20-gpu-vs-cpu-ia\`).
Modelo de pedido: `modelo-pedido.md`. **Guia de design** (tipografia, cor, layout, movimento, transições,
anti-padrões e checklist do crítico): `.claude\skills\producao-de-conteudo\guia-design.md`. O molde é o mesmo da `/aula-animada`: pedido com prioridades e restrições,
crítico visual que só vê as capturas e critério de "pronto quando".

## 1. Preparar
- Pasta: `projetos\reels\AAAA-MM-DD-<tema-curto>\` (data de hoje; tema em minúsculas e com hífens) com `animacao\` e `img\`.
- O nome do arquivo final sai da pasta sem a data: `<tema-curto>_REELS.mp4`.

## 2. Roteiro + checagem de fatos (mostrar ao professor ANTES de narrar)
- Preencha `pedido.md` a partir do `modelo-pedido.md`: objetivo (uma ideia só), cenas com fala e visual, e checagem de fatos.
- **Gancho:** a 1ª fala (c01) é uma pergunta, um contraste ou um dado surpreendente, e o texto do gancho já aparece
  **no 1º quadro**. Nada de "Oi, pessoal".
- **Duração:** 30 a 60 s. A voz clonada fala ~2,3 palavras/s a 1,08x (com as pausas): **~120 palavras no máximo**.
  Cenas de 4 a 9 s, 6 a 9 cenas.
- **CTA curto** na última cena ("Segue pra mais computação sem mistério!"), sem despedida longa.
- **Fatos:** o **Codex** rascunha o roteiro e confere todo número, data e nome com busca na web (fontes no `pedido.md`);
  o Claude confere 2–3 pontos críticos e anote a fonte e as ressalvas no `pedido.md`.
  Ex.: "RTX 3060 = 3.584 núcleos CUDA" (núcleo CUDA não é núcleo completo, por isso diga "núcleos CUDA").
- Espere o OK do professor no roteiro (pode ser só a tabela de cenas).

## 3. Narração (voz clonada)
1. `narracao.json`: `[{"id": "c01", "texto": "<falado>", "legenda": "<opcional: como escrever na legenda>"}, …]`.
   Os números vão em algarismos no `texto` (o narrar.py lê por extenso até 9999) e com ponto de milhar na `legenda`
   (ex.: texto "3584", legenda "3.584"). Ponto de milhar no `texto` faz a voz ler errado.
2. Pronúncia: acrescente em `glossario\pronuncia.txt` os termos em inglês e as siglas especiais. Sigla soletrada usa a
   grafia **fundida** (uma palavra, acento só na última letra) com a **hifenizada como alternativa** depois de `|`:
   `CPU => cepeú | cê-pê-u`, `PS2 => peésse dois | pê-ésse dois`. A fundida soa natural e rápida; espaço ou vírgula entre
   as letras faz a voz arrastar. Sigla sem regra é soletrada sozinha pelo `narrar.py` (fundida, com hífen de alternativa)
   e o script avisa quais foram: só precisa de regra a sigla lida como palavra (`RAM => ram`, `KB => quilobáites`, sem `|`)
   ou com pronúncia própria. Regras com várias palavras vêm antes. No `texto`, escreva a sigla normal, em maiúsculas.
3. Gere (motor `qwen` é o padrão; `--motor chatterbox` só para comparar com o antigo):
   ```
   .venv-qwen3tts\Scripts\python.exe tools\narrar.py projetos\reels\<pasta>\narracao.json --saida projetos\reels\<pasta>\narracao_audio
   ```
   - **Conferência automática das siglas:** cada fala é transcrita pelo Whisper (`tools\conferir_fala.py`). Se uma sigla
     não for reconhecida (ou a frase ficar abaixo de 70 %), a fala é refeita com outra semente; se falhar de novo, usa a
     grafia alternativa. Fica a melhor tentativa (todas ficam em `narracao_audio\tentativas\`). O relatório mostra
     `[OK ]`/`[VER]` com `siglas: PS2 ✓, SPE ✗`. Em `[VER]`, ouça a fala, ajuste a grafia no glossário e rode `--so cNN`.
     `--tentativas N` muda o limite (padrão 3); `--sem-conferir` desliga.
4. Sincronize (corta os silêncios, usa a velocidade gravada pela narração — **1,08x no Qwen** —, junta tudo em
   `narracao.wav`, **confere com o Whisper**,
   alinha as palavras do roteiro ao tempo falado e grava os TEMPOS no `index.html`):
   ```
   .venv\Scripts\python.exe tools\renderizar_animacao.py sincronizar projetos\reels\<pasta> --glossario glossario\<tema>.txt [--pausa 0.22]
   ```
   - Cada cena sai como `[OK ]` ou `[VER]` (semelhança com o roteiro). Em `[VER]` (ou se o "ouvido" mostrar palavra trocada),
     reescreva a frase (ex.: "Pense em" virou "Tem sim" → trocado por "Imagine") e regere só ela com `narrar.py … --so c07`.
     Depois, rode o `sincronizar` de novo.
   - Passou de 60 s? Enxugue as falas ou use `--pausa 0.2`. Não passe de 1,10x (`--velocidade`): acima disso a voz fica robótica.
   - A legenda usa a grafia do roteiro (`narracao.alinhado.json`), e não a do Whisper, então siglas e números saem certos.

## 4. Animação (motor baseado em tempo)
- **Quem escreve o código é o Codex** (`codex_tarefa.py --tarefa <pedido> --pasta <pasta>\animacao --ferramentas`,
  modelo "Animação" em `divisao-claude-codex.md`, com o "Bloco para o pedido de animação" do guia de design).
- Copie `referencia\motor-reels.html` para `animacao\index.html` (o `gsap-estudio.min.js` é copiado sozinho pelos
  scripts; para a prévia antes do `sincronizar`, copie-o também). **Mantenha o motor** (blocos MOTOR e INICIALIZAÇÃO):
  `__render(t)`, `__info`, `__pronto`, os modos `?render=1`, `?t=`, `?zonas=1` e `?capa=1`, a prévia com áudio e o marcador
  `/*TEMPOS*/…/*FIM-TEMPOS*/`.
- Reescreva só o CONTEÚDO: as cores em `:root` (com significado fixo por conceito), `TAG`, `FUNDO` (se quiser), `CENAS` e `CAPA`.
  Cada cena tem `{id, dur, montar(g) → refs, quadro(r, t, d, M)}`:
  - `montar` cria os elementos uma vez (`texto`, `el`, `grupo`, `imagem`, `chip`, `barra`, `pessoa`…).
  - `quadro` define TUDO em função do tempo local `t` (s) e da duração `d`: `surge(el, K(t, a, b, E.back))`, `encher`,
    `definirTexto`. Nada de `Math.random`, `setTimeout`, transições ou animações CSS: o quadro tem que ser determinístico.
  - **Sincronia com a fala:** `M("palavra", padrao)` devolve o instante (local) em que a palavra é dita na cena.
    Ex.: o selo "INDEPENDENTES" aparece em `M("independ")`. O `padrao` vale enquanto ainda não há narração.
  - Texto colorido: `"treina na {gpu|GPU}"` pinta com `var(--gpu)`. Use `"\n"` para quebrar a linha.
  - **Transições:** cada cena escolhe como entra com `entrada`: `funde` (padrão), `sobe`, `empurra` (sequência),
    `zoom` (aprofundar), `varre` (virada/contraste) ou `corte`. A anterior sai de forma coerente, sobreposta.
    Use 1–2 tipos por Reels, com intenção (guia de design, seção 5).
  - **Biblioteca de efeitos** (em `quadro`): `contar` (contador 0 → 3.584), `digitar` (terminal/código),
    `frase` + `revelar`/`revelarFala` (palavra a palavra, no ritmo da fala), `tracar` (contorno à mão),
    `marcaTexto`/`marcar`, `enfase` (pulso, soma com `surge`), `respirar` (vida sutil), `camera` (aproximar um grupo),
    `codigo`/`focar` (bloco de código com a linha ativa).
  - **GSAP (opcional):** `linha(tl, r, d, M)` monta uma timeline com posições em segundos locais
    (`tl.from(r.cpu, {opacity: 0, y: 32, duration: .3, ease: "power2.out"}, M("cpu", 1) - .15)`); o motor faz o `seek`.
    Plugins `drawSVG`, `motionPath`, `CustomEase`. Um controlador por propriedade (GSAP **ou** `quadro`), sem `repeat: -1`.
- **Layout 1080×1920:** conteúdo entre y=290 e 1230. Topo 0–270 e base 1440–1920 livres (interface do Instagram).
  Faixa 1250–1400 livre para a legenda. Texto mínimo de 44 px; títulos de 66 a 120 px; até ~14 caracteres por linha a 100 px.
- Gancho (c01) **já visível no quadro 0** e a pergunta inteira legível em menos de 1 s.
- Última cena: CTA + aviso "Narração: voz do professor sintetizada por IA".
- Imagens: `/codex-imagem` com `--fundo transparente`, salvas em `img\` e referenciadas como `../img/x.png`
  (o Reels não precisa ser arquivo único). Confira o PNG (sem texto nem logotipo). Uma ou duas imagens bastam.
- Prévia com som: servidor `animacoes` do `.claude\launch.json` →
  `http://localhost:8765/reels/<pasta>/animacao/` (espaço = tocar/pausar; marque "zonas" para ver as áreas proibidas).

## 5. Crítico visual (no máximo 2 rodadas)
```
.venv\Scripts\python.exe tools\renderizar_animacao.py painel projetos\reels\<pasta> --zonas
```
Gera `capturas\painel.png` (2 quadros por cena, com as zonas) e `capturas\console.txt` (que precisa estar vazio).
Depois do vídeo pronto (passo 6), faça também o painel do vídeo final, com a legenda:
`painel projetos\reels\<pasta> --video projetos\reels\<pasta>\<tema>_REELS.mp4` → `capturas\painel_video.png`.
- Peça ao **Codex** a cada rodada (`tools\codex_tarefa.py --somente-leitura --imagem <grade> <3–6 quadros>`,
  pedido com os avisos abaixo; ver `divisao-claude-codex.md`). Subagente Sonnet só se o Codex falhar duas vezes.
  Anexe `painel_video.png` (ou `painel.png`), `capa.png` e quadros individuais; cite o `pedido.md`. Nunca passe o código.
- Avise o crítico que: (a) o painel é reduzido a 1/4 e o tamanho do texto se julga pelos quadros individuais;
  (b) a legenda dinâmica mostra 1–3 palavras por vez de propósito. Sem esse aviso, ele aponta falsos defeitos.
- Peça os defeitos classificados em GRAVE, MÉDIO ou MENOR **pelo checklist de acabamento** (seção 8 do guia de design:
  zonas, recortes, escala tipográfica, contraste, ponto focal, alinhamento, cor, diagrama, números, abertura e
  quadros de transição) **e os anti-padrões "cara de IA"** (seção 7). Confira você mesmo 1 ou 2 quadros individuais
  antes de corrigir: o crítico erra às vezes.
- Corrija e renderize de novo até não sobrar nada acima de MENOR, com **no máximo 2 rodadas** (economia de cota).

## 6. Renderizar e finalizar
```
.venv\Scripts\python.exe tools\renderizar_animacao.py renderizar projetos\reels\<pasta> --finalizar
```
- Captura os quadros a 30 fps com Playwright (3 navegadores em paralelo, ~45 quadros/s), codifica com NVENC e mistura a
  `narracao.wav` → `<tema>_EDITADO.mp4` + `.palavras.json`.
- `--finalizar`: `legendas.py --estilo reels --altura 0.72` (legenda palavra a palavra, destaque `FFD400`) →
  `finalizar.py --preset reels` (1080×1920, 30 fps, −14 LUFS, legenda queimada) → `<tema>_REELS.mp4` → `capa.png`.
- Se o tema tiver termos que a legenda precise corrigir, use `--correcoes <arquivo>` (formato do legendas.py).
- Confira: abra 2 ou 3 quadros do `_REELS.mp4` (ou o `painel --video`) e veja o começo (gancho), o meio e o CTA.

## 7. Post e entrega
`post.md` na pasta:
- 1ª linha = gancho (aparece antes do "mais"); 2 a 4 linhas de valor; 1 pergunta para gerar comentário;
  uma linha "🎙️ Narração com a voz do professor sintetizada por IA".
- 5 a 10 hashtags (amplas e de nicho).
- Capa: `capa.png` (título dentro do recorte 1080×1350 do perfil) + texto da capa de até 5 palavras + um tempo alternativo do vídeo.
- Lembrete: ativar o "Rótulo de IA" do Instagram.
Entregue com SendUserFile: `<tema>_REELS.mp4` (e `capa.png`). Relate a duração, as fontes da checagem de fatos e o que conferir ao ouvir.

## Regras
- A amostra de voz (`projetos\_voz\`) **nunca** sai do PC nem é publicada.
- Publicar no Instagram é com o professor. A skill só entrega os arquivos.
- Não apagar `narracao_audio\` nem os intermediários sem confirmação.
- Logos oficiais nunca são gerados por IA. Nenhuma pessoa real além do professor.
- Se uma ferramenta falhar, leia o erro, corrija o script e rode de novo.
