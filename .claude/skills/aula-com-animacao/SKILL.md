---
name: aula-com-animacao
description: Edita uma aula gravada (OBS com webcam, câmera ou tela) para o EaD inserindo animações ao lado do rosto do professor nos momentos-chave, sincronizadas com o que ele fala e com o conteúdo dos slides/roteiro. Pergunta antes se o vídeo sai na horizontal (16:9) ou na vertical (9:16). Faz o pipeline completo — corte, mapa de momentos aprovado pelo professor, animações HTML renderizadas quadro a quadro, composição rosto + painel, legenda, exportação e material de publicação. Use quando o professor mandar a pasta/vídeo de uma aula gravada com slides, tema ou roteiro e pedir para "colocar animações", "inserir animação ao lado do meu rosto", "editar a aula com animações" ou "aula EaD animada".
---

# Aula com animação (vídeo gravado + painéis animados ao lado do rosto)

Entrada típica: `/aula-com-animacao <pasta ou vídeo bruto> [slides .pptx/.pdf | tema] [resumo ou roteiro]`

Ferramentas (a partir de `<pasta do estúdio>`, sempre com `.venv\Scripts\python.exe`):
`tools\compor_animacao.py` (`enquadrar`, `sincronizar`, `painel`, `renderizar`) + as do `/jump-cutter`,
`legendas.py`, `finalizar.py` e `extrair_slides.py`.
Motor: `referencia\motor-paineis.html`. Modelo de pedido: `modelo-pedido.md`. Guia de design: `.claude\skills\producao-de-conteudo\guia-design.md`. Exemplo completo de teste:
`projetos\_testes\aula-com-animacao\` (trecho de "Descomplicando a Placa-mãe", 2 momentos).

O molde é o mesmo das outras skills animadas: **pedido com prioridades, restrições e "pronto quando"**, e
**duas passadas de validação** (crítico visual que só vê capturas + crítico de conteúdo), no máximo 2 rodadas cada.

## Layouts
- **Horizontal (16:9, 1920×1080):** fora dos momentos, o vídeo original intacto. No momento-chave, a tela vira
  lado a lado: rosto à esquerda (768 px) + painel à direita (1152×1080), com transição de 0,4 s.
- **Vertical (9:16, 1080×1920):** painel em cima (1080×1160; fora dos momentos, mostra o slide), legenda dinâmica
  na emenda e rosto embaixo.
- **Rosto:** câmera cheia → recorte que segue o rosto. Webcam pequena do OBS (círculo/retângulo) → cartão
  ampliado no máximo 1,7x sobre fundo desfocado (acima disso fica borrado). Gravação sem rosto → painel sobre a
  tela desfocada (só horizontal).

## 0. Perguntar o formato (sempre, antes de editar)
Use AskUserQuestion: **horizontal (16:9)**, **vertical (9:16)** ou **os dois**. Os dois formatos usam o mesmo
mapa de momentos e as mesmas animações: só a renderização e a composição se repetem.

## 1. Preparar
- Pasta da aula: `projetos\<disciplina>\aula-NN-<tema>\` (se o vídeo veio de outro lugar, **copie**, nunca mova).
  Leia o `aula.md`, se existir. Crie `insercoes\` e `insercoes\img\`.
- Slides: `extrair_slides.py` → `fonte\slides.md` (texto + notas) e `estilo.json` (cores). Sem slides, use o
  tema + resumo/roteiro que o professor mandou.
- Preencha `insercoes\pedido.md` a partir do `modelo-pedido.md` (objetivo, público, cores, restrições).

## 1b. Dados pessoais na tela (antes de cortar)
Se a gravação mostra cadastro, login, e-mail, lista de alunos, notas etc., oculte primeiro (no vídeo bruto copiado):
```
ffmpeg -i <bruto> -vf "fps=2,scale=2496:1404:flags=lanczos" -q:v 3 <scratch>\ocr\q_%05d.jpg
powershell -NoProfile -ExecutionPolicy Bypass -File tools\ocr_windows.ps1 -Pasta <scratch>\ocr -Saida <pasta>\ocr.jsonl
.venv\Scripts\python.exe tools\ocultar_dados.py varrer <bruto> --ocr <pasta>\ocr.jsonl --regras <pasta>\regras.json --quadros <scratch>\ocr
.venv\Scripts\python.exe tools\ocultar_dados.py conferir <bruto>      (abra todas as conferencia\tarjas_XX.png)
.venv\Scripts\python.exe tools\ocultar_dados.py aplicar <bruto>
.venv\Scripts\python.exe tools\ocultar_dados.py verificar <bruto> --regras <pasta>\regras.json --fase 0.05   (e 0.17, 0.28)
```
`regras.json`: `palavras` (regex por palavra), `aproximadas` (erros do OCR: "MARLA" ≈ "maria"), `ignorar_linhas` (URLs,
menus). Procure também o que não é óbvio: barra do navegador, abas, notificações, nome no canto do sistema.
**Só siga com `verificar` = 0 nas 3 fases.** Depois corte o `_OCULTO.mp4`.
Gravação que alterna câmera cheia e tela + webcam: o `enquadrar` detecta o tipo `misto` — confira o retângulo da
webcam num quadro de TELA (o detector por movimento às vezes o aumenta) e mantenha cada momento dentro de uma cena só.

## 2. Cortar (jump-cutter completo)
Siga a skill `jump-cutter` por inteiro (modo `tela`/`slides`; `fala` se for só câmera), com revisão semântica e
folhas de corte. Resultado: `<nome>_EDITADO.mp4` + `.palavras.json` + `.srt`. Todos os tempos daqui em diante
são do vídeo **EDITADO**.

## 3. Enquadrar
```
.venv\Scripts\python.exe tools\compor_animacao.py enquadrar <pasta>\<nome>_EDITADO.mp4
```
Abra `insercoes\capturas\enquadramento.png`: à esquerda, a detecção (círculo/retângulo amarelo na webcam ou os
rostos na câmera); depois, os dois layouts com um painel cinza de exemplo. Se a webcam saiu errada (`metodo`
diz "confira!"), corrija `x, y, w, h` (e `cx, cy, r` do círculo) à mão no `enquadramento.json` e rode de novo.

## 4. Mapa de momentos (mostrar ao professor ANTES de animar)
Leia o `_EDITADO.srt` inteiro, cruze com `slides.md`/roteiro e escolha os momentos:
- **Quando vale animar:** processo, estrutura, comparação, causa → efeito, números, algo invisível (dentro do chip,
  fluxo de dados). Nada de animar uma frase solta ou repetir o slide.
- **Quando NÃO cobrir a tela:** o professor aponta algo do slide ("esse aqui", "nessa foto"), usa o cursor,
  mostra código/terminal/demonstração ou lê uma lista que o aluno precisa ver. Confira **quadros** do trecho
  (ffmpeg) antes de decidir. Se a animação puder mostrar a mesma coisa que ele aponta (ex.: destacar o touchpad),
  tudo bem.
- **Duração e ritmo:** 10 a 40 s por momento, no máximo **1 a cada ~1,5 min** (aula de 10 min ≈ 4 a 7 momentos),
  pelo menos 20 s de vídeo original entre dois momentos.
- **Bordas:** comece na 1ª palavra da ideia e termine logo depois da última (o `sincronizar` mostra a frase de
  início/fim de cada um; ajuste pelo tempo das palavras no `.palavras.json`).
- **Correção técnica:** confira o que ele fala contra os slides e fontes confiáveis. A animação nunca contradiz a
  fala; se a fala tiver um erro, **avise o professor** (não dá para mudar a voz) e sugira regravar o trecho ou
  deixar sem animação.

Escreva `insercoes\momentos.json`:
```json
{"video": "../<nome>_EDITADO.mp4",
 "momentos": [{"id": "m01", "ini": 44.15, "fim": 80.95, "titulo": "Botão power: junto ou separado?",
               "ideia": "o que o painel mostra, em uma frase"}]}
```
Mostre ao professor a **tabela** (id, tempo, o que ele fala, o que a animação mostra e em que palavras cada parte
entra) e espere o OK. Depois:
```
.venv\Scripts\python.exe tools\compor_animacao.py sincronizar <pasta>\insercoes
```
O comando confere sobreposição, duração e distância entre momentos, e grava os TEMPOS (com as palavras faladas)
no `index.html`.

## 5. Animar (motor de painéis, baseado em tempo)
- **Quem escreve o código é o Codex** (`codex_tarefa.py --tarefa <pedido> --pasta <pasta>\insercoes --ferramentas`,
  modelo de pedido "Animação" em `divisao-claude-codex.md`): ele edita o CONTEÚDO, roda o `painel` e se corrige.
  O Claude passa o `momentos.json` aprovado + o que cada painel mostra, e lê só o resumo e a grade final.
- Copie `referencia\motor-paineis.html` para `insercoes\index.html` (antes do `sincronizar`, ou rode-o de novo
  depois; o `gsap-estudio.min.js` é copiado sozinho pelos scripts). **Mantenha o motor** (blocos MOTOR e INICIALIZAÇÃO). Reescreva só o CONTEÚDO: cores em `:root`
  (com significado fixo por conceito), `TAG` (disciplina), `FUNDO` (se quiser) e `MOMENTOS`.
- Cada momento: `{id, titulo, dur, montar(g) → refs, quadro(r, t, d, M)}`, com o mesmo `id` do `momentos.json`.
  - `montar` chama `cabecalho(g, this.titulo)` e cria os elementos uma vez (`texto`, `caixa`, `seta`/`desenhar`,
    `pulso`/`mover`, `barra`/`encher`, `imagem`, `el`, `grupo`).
  - `quadro` define tudo em função do tempo local `t`, de forma determinística: nada de `Math.random`,
    `setTimeout` ou transição/animação CSS.
  - **Sincronia com a fala do professor:** `M("palavra", padrao, n)` devolve quando ele diz a n-ésima palavra
    que começa com aquilo. Cada elemento entra **quando ele fala dele**.
  - **Biblioteca de efeitos** (em `quadro`): `contar`, `digitar`, `frase` + `revelar`/`revelarFala`, `tracar`,
    `marcaTexto`/`marcar`, `enfase`, `respirar`, `camera` e `codigo`/`focar` (código com a linha ativa).
  - **GSAP (opcional):** `linha(tl, r, d, M)` com posições em segundos locais; o motor faz o `seek`. Um controlador
    por propriedade (GSAP **ou** `quadro`), sem `repeat: -1`.
  - Siga o guia de design (um foco por instante, referência → ação → resultado, curvas e tempos da seção 5).
  - O título fica visível desde o 1º quadro. Nada de painel vazio por mais de ~2 s: se o 1º gatilho demora, mostre
    os elementos apagados (opacidade ~0,3) e acenda quando forem citados.
- **Palco da arte: 1080×900** (o motor encaixa nos dois formatos: escala 1,0 no horizontal e ~0,92 no vertical).
  Cabeçalho em y 0–160; conteúdo entre y 190 e 880; margem lateral ≥ 40 px.
  **Texto mínimo de 40 px**; títulos de 54 a 64 px; até ~32 caracteres por linha a 58 px.
- Imagens: `/codex-imagem` com fundo transparente, salvas em `insercoes\img\` (`img/x.png`). Uma ou duas por
  momento, no máximo. Logos oficiais nunca são gerados.
- Prévia com o som da aula: servidor `animacoes` do `.claude\launch.json` →
  `http://localhost:8765/<disciplina>/aula-NN-<tema>/insercoes/` (escolha o momento, espaço = tocar/pausar,
  seletor horizontal/vertical).

## 6. Passada 1: crítico visual (no máximo 2 rodadas)
```
.venv\Scripts\python.exe tools\compor_animacao.py painel <pasta>\insercoes --formato h
.venv\Scripts\python.exe tools\compor_animacao.py painel <pasta>\insercoes --formato v --zonas
```
Gera os **quadros finais compostos** (vídeo + rosto + painel), 3 por momento, em `capturas\painel_h.png` /
`painel_v.png` + os individuais, e `capturas\console.txt` (precisa estar vazio).
- Peça ao **Codex** a cada rodada (`tools\codex_tarefa.py --somente-leitura --imagem <grade> <3–6 quadros>`,
  pedido com os avisos abaixo; ver `divisao-claude-codex.md`). Subagente Sonnet só se o Codex falhar duas vezes. Nunca passe o código.
- Avise o crítico que: (a) as grades são reduzidas e o tamanho do texto se julga pelos quadros individuais;
  (b) no quadro "ini" é normal haver poucos elementos; (c) a legenda ainda não está nas capturas; (d) no vertical,
  as faixas vermelhas/amarela são marcações de conferência (interface do Instagram/legenda); (e) o vertical "fora"
  mostra a webcam original desfocada de propósito.
- Peça os defeitos classificados em GRAVE, MÉDIO ou MENOR **pelo checklist de acabamento** (seção 8 do guia de
  design) e os anti-padrões "cara de IA" (seção 7). Confira você mesmo 1 ou 2 quadros individuais antes de
  corrigir: o crítico erra às vezes. Corrija e repita até não sobrar nada acima de MENOR.

## 7. Passada 2: crítico de conteúdo (no máximo 2 rodadas)
O **Codex** (`codex_tarefa.py --somente-leitura`) recebe `momentos.json`, o trecho do `_EDITADO.srt` de cada momento,
`fonte\slides.md` (se houver) e a lista do que cada painel mostra (os textos da tela e a sequência). Ele aponta
o que estiver tecnicamente errado, o que contradiz a fala, termos inconsistentes com os slides, e animações que
não ajudam a entender. Classificação igual (GRAVE/MÉDIO/MENOR). Erro **da fala** vira aviso ao professor.

## 8. Renderizar, compor e finalizar
```
.venv\Scripts\python.exe tools\compor_animacao.py renderizar <pasta>\insercoes --formato h --finalizar --capitulos <pasta>\capitulos.txt [--queimar] [--correcoes <pasta>\correcoes.txt]
.venv\Scripts\python.exe tools\compor_animacao.py renderizar <pasta>\insercoes --formato v --finalizar [--correcoes ...]
```
- Renderiza os painéis com o Playwright (3 navegadores em paralelo), compõe o vídeo inteiro (NVENC; o **áudio
  original é copiado sem alteração**) → `<nome>_ANIMADA_H.mp4` / `_ANIMADA_V.mp4`.
- Gravação a 60 fps sai a **30 fps** (aula com slides não precisa de mais, e o tempo cai pela metade).
  `--fps-original` mantém os 60 fps (ex.: demonstração com muito movimento de tela).
- Rode em segundo plano (`run_in_background`): uma aula de 10–12 min leva alguns minutos por formato.
- `--finalizar`: horizontal → `legendas.py --estilo aula` + `finalizar.py --preset aula` → `<nome>_HORIZONTAL.mp4`
  (−16 LUFS, `.srt` separado ou queimado com `--queimar`, capítulos). Vertical → legenda dinâmica na emenda
  (altura 0,63) + `finalizar.py --preset reels` → `<nome>_VERTICAL.mp4` (−14 LUFS).
- Capítulos: siga a `/aula-16x9` (passo 3). Os títulos dos momentos ajudam.
- Confira: extraia quadros do arquivo final na entrada, no meio e na saída de 2 momentos (transição, rosto,
  legenda) e confirme duração e áudio.

## 9. Publicação e entrega
- `publicacao.md` como na `/aula-16x9` (títulos, descrição com capítulos, resumo, 5 questões com gabarito,
  termos-chave). Para o vertical, acrescente um texto curto de post.
- Entregue com SendUserFile o(s) vídeo(s) final(is). Relate a duração, os momentos (tempo + tema), os avisos de
  conteúdo e o tempo de processamento.

## PRONTO QUANDO
Momentos aprovados pelo professor; crítico visual e crítico de conteúdo sem nada acima de MENOR (no máximo
2 rodadas cada); `console.txt` vazio; vídeo final no(s) formato(s) pedido(s), com áudio padronizado, legenda e
capítulos; quadros de transição conferidos.

## Regras
- Nunca apagar/mover o bruto nem os intermediários sem confirmação (`_paineis_<f>\` some sozinho; use
  `--manter-paineis` para depurar).
- Não alterar a voz (velocidade/tom). O áudio do vídeo composto é o do `_EDITADO`, sem mexer.
- Fora dos momentos, o vídeo horizontal fica idêntico ao editado.
- Nenhuma pessoa real além do professor; nada de dados de alunos na tela.
- Se uma ferramenta falhar, leia o erro, corrija o script e rode de novo.

## Melhorias futuras (anotadas)
- Webcam gravada em arquivo separado (plugin gratuito **Source Record** do OBS) para o rosto sair nítido em
  tamanho grande: exige aplicar a mesma EDL de cortes ao arquivo da câmera.
