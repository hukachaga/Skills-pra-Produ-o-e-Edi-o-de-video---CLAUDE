# Motores de animação

Os dois motores de vídeo usam HTML, SVG e JavaScript. Preserve os blocos `MOTOR` e `INICIALIZAÇÃO` e edite o `CONTEÚDO` da cópia no seu projeto. A aula HTML interativa por etapas tem um [motor próprio](../.claude/skills/aula-animada/SKILL.md).

| Motor | Conteúdo que você escreve | De onde vêm os tempos |
| --- | --- | --- |
| [`motor-reels.html`](../.claude/skills/reels-animado/referencia/motor-reels.html) | As `CENAS` e a `CAPA` em `animacao/index.html`. O palco é vertical, 1080×1920. | `renderizar_animacao.py sincronizar` alinha o roteiro à narração sintetizada e escreve os tempos por cena e palavra. |
| [`motor-paineis.html`](../.claude/skills/aula-com-animacao/referencia/motor-paineis.html) | Os `MOMENTOS` em `insercoes/index.html`, com os mesmos IDs de `momentos.json`. O palco lógico é 1080×900. | `compor_animacao.py sincronizar` usa `momentos.json` e a transcrição com tempos por palavra do vídeo editado. |

## Tempo e renderização

`window.__render(t)` desenha o estado visual para um instante em segundos. No Reels, `t` é o tempo do vídeo animado. Nos painéis, é o tempo absoluto da aula editada. Cada cena ou momento recebe seu tempo local em `quadro(r, t, d, M)`, com referências visuais `r` e duração `d`. `montar(g)` cria grupos e elementos uma vez. Em `quadro`, calcule o estado completo a partir do tempo local. Assim, o mesmo instante desenha o mesmo quadro ao avançar, voltar ou abrir a página diretamente.

Os scripts escrevem os dados nos marcadores `/*TEMPOS*/` e `/*FIM-TEMPOS*/`. Em `quadro`, `M("prefixo", padrao, n)` dá o instante local da n-ésima ocorrência da palavra que começa pelo prefixo. Use o valor padrão para prévias antes de sincronizar. Faça o destaque acender quando o termo for falado.

O Playwright abre o HTML em modo de renderização (`?render=1`), aguarda `window.__pronto` e captura a imagem de cada instante. A 30 fps, são 30 posições de tempo por segundo. O FFmpeg codifica a sequência e agrega a narração no Reels. Na aula gravada, compõe os painéis com o rosto ou a tela e mantém a fala gravada. Para que o quadro seja reproduzível, escreva o conteúdo sem relógio próprio, `Math.random`, `setTimeout` ou animações e transições CSS.

## Efeitos e transições

| Efeito | Para que usar |
| --- | --- |
| `K`, `E` e `surge` | Calcular o progresso, usar curvas de movimento e introduzir um elemento. |
| `contar` e `digitar` | Mostrar a evolução de um valor ou preencher um terminal. |
| `frase`, `revelar` e `revelarFala` | Revelar palavras aos poucos, com opção de acompanhar a fala. |
| `tracar`, `marcaTexto` e `marcar` | Desenhar um contorno ou destacar uma área. |
| `enfase`, `respirar` e `camera` | Pulsar um destaque, dar movimento sutil ou aproximar um grupo. |
| `codigo` e `focar` | Mostrar código e acompanhar a linha ativa. |

No Reels, `entrada` na cena que chega define a transição. Use `funde` (padrão) para continuidade, `sobe` para a chegada de um item, `empurra` para uma sequência, `zoom` para entrar em um componente, `varre` para uma virada ou `corte` para uma troca imediata. Um ou dois tipos por vídeo costumam bastar. No painel, as mudanças dentro de um momento podem usar cortes, aproximação e entradas escalonadas. A entrada e a saída do painel no vídeo horizontal têm transição de 0,4 s na composição.

### GSAP opcional

`baixar_gsap.py` prepara a cópia local com DrawSVG, MotionPath e CustomEase. Para usar GSAP, declare `linha(tl, r, d, M)` na cena ou no momento, com posições em segundos locais. O motor cria a timeline pausada e usa `seek` no tempo de cada quadro. Faça cada propriedade ter um único controlador, GSAP ou `quadro`, e use movimentos de duração definida.

## Design didático

- **Uma ideia por cena ou etapa.** Dê ao aluno um foco por vez. Mostre os elementos de referência, depois a ação e por fim o resultado. Mantenha o estado final visível para leitura.
- **Texto e espaço.** Use rótulos curtos e deixe a explicação completa para a fala. Alinhe listas e código à esquerda. Mantenha margens e folgas entre grupos. No Reels, use texto de pelo menos 44 px, conteúdo em y=290–1230 e legenda em y=1250–1400. Deixe y=0–270 e y=1440–1920 livres para a interface. O gancho começa no quadro zero.
- **Painéis.** Use texto de pelo menos 40 px no palco lógico, cabeçalho em y=0–160, conteúdo em y=190–880 e margens laterais de pelo menos 40 px. Mostre o título no primeiro quadro e confira como o painel fica junto do rosto e da legenda.
- **Cor e movimento.** Mantenha uma cor por conceito, combine cor com rótulos ou formas e mire contraste de 4,5:1 no texto essencial. Use movimento para explicar direção, sequência, causa ou mudança de estado. Entradas de 0,20–0,33 s são um ponto de partida. Evite brilho, tremores e entradas em cascata sem função didática.
- **Diagramas, código e números.** Mostre origem e destino das setas, preserve a sintaxe, destaque a linha ativa e rotule escala e unidade. Mantenha uma escala comum nas comparações.
- **Conferência visual e de conteúdo.** Use a grade para comparar as cenas e abra quadros em tamanho integral para avaliar legibilidade. Inspecione abertura, resultado, zonas seguras e os quadros vizinhos à troca. Renderize o mesmo instante antes e depois de avançar e voltar. Confira se a animação ensina o que o roteiro diz e deixe `console.txt` vazio.

[Guia de design completo](../.claude/skills/producao-de-conteudo/guia-design.md)
