# Guia de design das animações didáticas

## 1. Princípios

- Ensine uma ideia por cena, momento ou etapa. Divida um processo quando mudar a pergunta que o aluno está tentando responder.
- Dê ao olhar um alvo por vez. Tamanho, posição, contraste e movimento devem apontar para o mesmo alvo.
- Use movimento para mostrar direção, causa, mudança de estado, sequência ou mudança de escala.
- Mostre o contexto antes da ação e mantenha o resultado visível tempo suficiente para o aluno conferir.
- Escreva o termo, o número ou a relação que o aluno precisa ver. Deixe a explicação completa para a fala.
- Mantenha a posição, a forma e a cor de um conceito enquanto ele continuar sendo o mesmo objeto.

## 2. Tipografia em vídeo

| Formato | Título | Corpo e rótulos | Quebra de linha |
| --- | --- | --- | --- |
| Reels 1080×1920 | 66–120 px | 44–56 px, mínimo de 44 px | Até ~14 caracteres por linha a 100 px. Use até 2 linhas para o título. |
| Painel 1080×900 | 54–64 px | 40–46 px, mínimo de 40 px | Até ~32 caracteres por linha a 58 px. Prefira 1 linha no cabeçalho. |
| Aula por etapas | Comece em 1,4× o corpo | Use `LAY.fs` para o corpo. Mínimos de `0,6 × fs` em paisagem e `0,55 × fs` em retrato. | Até ~36 caracteres por linha no corpo como ponto de partida. Confira a captura de cada palco. |

- Busque um título de 1,5–2× o corpo no Reels e de 1,3–1,6× no painel, dentro das faixas da tabela. Exemplo de pares em px dentro das faixas — 88/48 e 58/42.
- Use uma família principal de boa leitura. Nos motores de vídeo, `b9` (900) cabe no gancho curto, `b7` (700) no título ou destaque e `b6` (600) no corpo. Reserve a monoespaçada para código, bits e endereços.
- Em `texto()`, quebre por unidade de sentido com `\n`. Use `lh` de 1,10–1,18 no título e 1,18–1,30 no corpo. Confira a largura real dos glifos no quadro renderizado.
- Prefira maiúsculas e minúsculas de frase. Use CAIXA ALTA em siglas e rótulos de 1–2 palavras. Para esses rótulos, experimente `ls` de 0,5–1,5 px. Preserve a grafia de código e siglas.
- Para contadores e colunas, use `font-variant-numeric: tabular-nums` com uma fonte que ofereça o recurso ou use monoespaçada. Fixe âncora à direita, precisão e unidade para manter os dígitos alinhados.

## 3. Cor

- Defina a paleta em `:root`. Cada conceito conserva a cor em blocos, setas, dados e texto. Exemplo — CPU em turquesa, memória em âmbar e controle em violeta.
- Parta de fundo, texto e neutro de apoio. Use 1–2 cores de destaque por instante. Use uma terceira quando a distinção técnica exigir e mantenha o maior contraste no foco atual.
- Mire ≥ 4,5:1 para texto essencial e ≥ 3:1 para títulos grandes, setas e marcas essenciais. Confirme sobre o trecho mais desfavorável do fundo. Combine cor com rótulo, forma ou traço para diferenciar conceitos.
- Fundo escuro favorece sinais e trajetos luminosos. Fundo claro favorece tabelas, código e esquemas densos quando o texto escuro ganha leitura. Preserve um fundo opaco sob o conteúdo durante as trocas.
- Evite texto em degradê, pares saturados de brilho parecido e fundos que disputem atenção. Se houver textura ou degradê de fundo, mantenha a variação discreta atrás dos rótulos.

## 4. Layout e espaço

- Use uma grade de 8 px como referência. Separe rótulo e objeto por 16–24 px, grupos por 32–48 px e título e figura por 32–56 px. Ajuste as folgas pela borda visível dos glifos e símbolos.
- Alinhe títulos, listas e código pelo mesmo eixo esquerdo (`anchor: "start"` em `texto()`). Centralize o gancho isolado, uma fórmula curta ou um diagrama cuja simetria tenha significado.
- **Reels.** Conteúdo em y=290–1230. Topo y=0–270 e base y=1440–1920 livres para a interface. Reserve y=1250–1400 para a legenda. Comece com 64 px de margem lateral. Use uma figura principal com até 3 elementos rotulados por momento. Gancho visível no quadro 0 e pergunta inteira legível antes de 1 s.
- **Painel.** No palco lógico, cabeçalho em y=0–160, conteúdo em y=190–880 e margens laterais ≥ 40 px. Mostre até 3–5 blocos relacionados e destaque um por vez. Título visível no primeiro quadro. Se o primeiro gatilho demorar ~2 s ou mais, antecipe a estrutura em opacidade ~0,3 e acenda os itens com a fala. Confira a composição com rosto e legenda, em especial no encaixe vertical de ~0,92×.
- **Aula por etapas.** Para novas artes, use os palcos da skill, 1600×760 em paisagem e 900×1270–1300 em retrato. Mantenha um mapa de 3–6 blocos como ponto de partida e revele uma relação por etapa. Conserve as âncoras espaciais e deixe o estado final da etapa legível.
- Teste a ocupação do começo ao fim do movimento. Pontas de setas, ascendentes, descendentes e sombras da arte também precisam caber. Se faltar espaço, reduza a quantidade de conteúdo antes de reduzir a fonte.

## 5. Movimento

### Curvas e tempos a 30 fps

| Ação | Duração e deslocamento | Curva |
| --- | --- | --- |
| Entrada de texto ou bloco | 0,20–0,33 s (6–10 quadros), 16–32 px no eixo da leitura ou do fluxo | `E.out` ou GSAP `power2.out` (cúbica). Para texto, comece com `esc: 1`. |
| Saída de apoio | 0,13–0,20 s (4–6 quadros), 12–24 px quando houver direção | Aceleração cúbica `k => k ** 3` em `K`, ou `power2.in`. `E.lin` serve para dissolução curta. |
| Ênfase no item ativo | 0,20–0,33 s no total (6–10 quadros), cor de estado, borda ou escala 1 → 1,03 → 1 | `E.out` na subida e `E.inout` no retorno, ou `power2.out` e `power2.inOut`. `E.back` só para encaixe ou impacto que faça sentido. |
| Reposicionamento ou reenquadramento | 0,33–0,60 s (10–18 quadros) | `E.inout` ou `power2.inOut` para sair e parar suavemente. |
| Dado em trânsito ou progresso uniforme | 0,40–0,80 s por trecho (12–24 quadros), ajuste à distância e à fala | `E.lin` ou `none` no GSAP para velocidade constante. |

- Use escalonamento de 0,07–0,13 s (2–4 quadros) entre itens irmãos, com até 0,30 s entre a primeira e a última partida. Sobreponha entradas. Nas relações causais, faça o resultado reagir no quadro em que o sinal chega.
- Coreografe na ordem **referência → ação → resultado**. Mostre os blocos de origem e destino antes do trajeto. Revele o valor ou o novo estado ao completar a ação. Se houver uma descoberta, experimente 0,30–0,50 s de pausa antes dela.
- Marque o começo da palavra com `M("prefixo", padrao, n)` nos motores de vídeo. Se o elemento precisar se aproximar ou aparecer gradualmente, comece ~0,10–0,20 s antes (3–6 quadros), com limite em `t=0`. Faça o termo já estar reconhecível ou o destaque acender quando ele for dito. Reconfira após mudar a narração.
- Para leitura, experimente manter uma frase curta estável por `0,5 + 0,3 × número de palavras` segundos, ou mais para código e fórmulas. Conte a partir da legibilidade plena. Reserve o quadro estável para leitura, comparação e conclusão.
- Durante a explicação, mantenha vida no elemento que representa a ação. Exemplos — marcador contínuo no fluxo, progresso discreto ou trilha de sinal de 3–6 px percorrendo um trecho em 0,6–1,2 s. Use apenas um movimento secundário por vez, com começo e fim definidos. Mantenha texto e eixos imóveis.

### Transições entre cenas ou estados

| Transição | Quando usar | No motor do Reels (`entrada` da cena que chega) |
| --- | --- | --- |
| Corte seco | Nova pergunta, salto de etapa, contraste imediato, ritmo | `entrada: "corte"` (0 s). Enquadre a nova informação já com um ponto de referência. |
| Cruzamento | Continuidade, mesma ideia avançando (padrão) | `"funde"` (0,28 s, sobe 40 px). Troque título e valores por corte dentro da cena para cada quadro ter uma leitura só. |
| Subida | Nova ideia que "chega", próximo item de uma lista | `"sobe"` (0,32 s, 90 px; a anterior sobe e some). |
| Empurrão | Sequência no mesmo eixo: passo 1 → passo 2, avanço de um fluxo | `"empurra"` (0,42 s, a nova empurra a anterior para a esquerda, `E.inout5`). |
| Zoom | Do sistema ao componente ("dentro do chip…") | `"zoom"` (0,36 s; a nova vem de 1,16× e a anterior recua para 0,86×). Ancore no mesmo objeto. |
| Varredura | Virada, contraste, antes/depois, "mas…" | `"varre"` (0,42 s; a nova cobre de baixo para cima e a anterior escurece). |

- Use **1–2 tipos por Reels**, com intenção: o padrão `funde` + um tipo de ênfase para as viradas. Trocar de tipo a cada cena é anti-padrão.
- Quando um objeto atravessar a troca, alinhe posição, tamanho e sentido nos quadros do corte. Confira `corte ± 1 quadro` e `corte ± 0,10 s` para detectar salto, inversão de direção, texto duplicado ou clarão.
- No painel ao lado do rosto, a entrada/saída de 0,4 s é da composição (`compor_animacao.py`); dentro de um momento, troque de estado com `camera()`, cortes e entradas escalonadas.

### Implementação determinística

- No Reels e no painel, crie texto e grupos uma vez em `montar`. Em `quadro`, escreva o estado completo a partir do tempo local. Exemplo de entrada — `surge(item, K(t, a, a + 0.24, E.out), { dy: 24, esc: 1 })`.
- **GSAP** (opcional, já no motor): escreva `linha(tl, r, d, M)` na cena/momento, com posições em segundos locais (ex.: `tl.from(r.cpu, { opacity: 0, y: 32, duration: .3, ease: "power2.out" }, M("cpu", 1) - .15)`). O motor cria a timeline pausada uma vez e faz `tl.seek(t)` a cada quadro. Dê a cada propriedade um único controlador (GSAP **ou** `quadro`), prefira `fromTo` quando o mesmo elemento tiver várias animações e nada de `repeat: -1`. Plugins: `drawSVG` (traço), `motionPath` (dado percorrendo um caminho), `CustomEase`.
- **Biblioteca de efeitos** (no motor, use em `quadro`): `contar` (contador com ponto de milhar), `digitar` (terminal/código, não para frases), `frase` + `revelar`/`revelarFala` (palavra a palavra, sincronizada com a fala), `tracar` (contorno à mão), `marcaTexto`/`marcar`, `enfase` (pulso 1 → 1,03–1,08 → 1, soma com `surge`), `respirar` (vida sutil, 4–8 px), `camera` (aproximar/afastar um grupo) e `codigo`/`focar` (bloco de código com a linha ativa).
- Para aula interativa, siga `ETAPAS`, `T()` e as utilidades pausáveis que o motor expõe, como `c.surge`, `c.texto` e `c.espera`. Mantenha o estado inicial e final de cada etapa. Ao trocar de cena, oculte a anterior com `apaga()` e `display:none` conforme a skill.
- No conteúdo, dispense `Math.random`, `setTimeout`, relógio próprio, transições e animações CSS. No vídeo, renderize o mesmo instante isolado, depois de avançar e depois de voltar. A imagem deve ser idêntica.

## 6. Diagramas e conceitos técnicos

- Comece pelo caso concreto. Para leitura de memória, mostre **CPU → endereço → memória → dado de volta**. Use o valor real como ficha em movimento e destaque o bloco que muda ao recebê-lo.
- Defina uma direção de leitura. Ponha as pontas nas portas de destino, evite cruzamentos e reserve as pontas duplas para troca nos dois sentidos. Diferencie dados e controle também por traço ou rótulo, como linha contínua e tracejada.
- Mantenha blocos de mesma função com forma e altura consistentes. Separe rotas paralelas por 24 px quando couber. Comece com traços de 4–6 px e pontas de 20–28 px no palco de 1080 px. Use `seta`/`desenhar` e `pulso`/`mover` no painel, ou `voar` nas etapas.
- Para código, use 3–6 linhas essenciais por momento, monoespaçada, recuo consistente e tamanho acima do mínimo do formato. Destaque a linha ativa com faixa de fundo ou marcador lateral. Mostre entrada e saída perto da linha que as relaciona. Preserve sintaxe e indentação.
- Para números, fixe unidade e casas decimais. Mostre a variação somente quando ela explicar o processo, e deixe o valor final estável. Para gráficos, tenha título com a relação em estudo, escala, unidade e rótulo direto. Use a mesma escala na comparação, base zero nas barras e um destaque por leitura.

## 7. Anti-padrões que dão “cara de IA”

- Gradiente roxo genérico, texto iridescente e neon sem função no conteúdo.
- Cartões todos iguais, cápsulas para qualquer rótulo e contornos que dão o mesmo peso a tudo.
- Emojis usados como ícones técnicos, pictogramas decorativos e conectores sem origem ou destino.
- Tudo centralizado, inclusive listas, código e comparações que precisam de bordas comuns.
- Toda entrada com fade idêntico, cascatas sem relação com a fala e texto revelado letra por letra sem finalidade didática.
- Brilho em todas as peças, sombras empilhadas, fundo com textura forte e objetos que flutuam em repouso.
- Tela que transcreve a fala, rótulos redundantes e títulos genéricos como “O poder da tecnologia”.
- Gráficos com números de enfeite, escala que muda entre quadros ou cor que muda de significado sem motivo.

## 8. Checklist de acabamento para o crítico visual

Julgue o texto nos quadros individuais em tamanho integral. Use a grade para comparar cenas. Informe cena/etapa, tempo, elemento, gravidade e correção. Confira início, foco estável, resultado e quadros vizinhos à troca quando fornecidos. A legenda dinâmica do Reels mostra 1–3 palavras por vez de propósito. Use a captura composta para avaliar rosto e legenda e a captura com guias para avaliar as zonas.

| Verifique na captura | GRAVE | MÉDIO | MENOR |
| --- | --- | --- | --- |
| 1. Zonas seguras | Conteúdo essencial sob interface, legenda ou rosto | Apoio útil invade faixa reservada, ainda legível | Enfeite encosta na guia |
| 2. Recortes e colisões | Glifo, ponta de seta ou valor essencial cortado/coberto | Apoio parcialmente coberto ou dois rótulos apertados | Folga irregular sem contato |
| 3. Escala tipográfica | Texto essencial abaixo do mínimo ou ilegível no quadro final | Texto de apoio abaixo do mínimo, mas legível | Tamanho válido com peso visual ligeiramente fora do conjunto |
| 4. Contraste local | Texto, dado ou seta essenciais abaixo da meta e difíceis de distinguir | Contraste abaixo da meta em apoio ainda identificável | Contraste conforme, com fundo ligeiramente ruidoso |
| 5. Ponto focal | Dois elementos concorrentes impedem identificar a ação | Apoio compete com o foco, mas a ação é identificável | Pequena redução de contraste melhoraria a hierarquia |
| 6. Alinhamento e respiro | Ordem visual leva à leitura errada | Bordas desalinhadas ou grupos próximos confundem a associação | Desvio óptico isolado de até 4 px |
| 7. Quebras e redação | Quebra altera sentido, valor, unidade ou sintaxe | Frase quebrada em ponto ruim ou texto redundante ocupa espaço | Última linha curta com sentido preservado |
| 8. Semântica de cor e forma | Troca de cor ou símbolo inverte conceitos | Distinção depende só de cor, mas o contexto ajuda | Tom de apoio varia sem ambiguidade |
| 9. Conexões do diagrama | Ponta invertida, rota errada ou dado chega ao bloco errado | Cruzamento de setas gera dúvida momentânea | Distância desigual entre rótulo e seta claramente associada |
| 10. Código, números e gráficos | Código, unidade, valor ou escala contradiz a explicação | Linha ativa pouco evidente ou dígitos desalinhados | Espaçamento visual dos números pode melhorar |
| 11. Estado didático e abertura | Resultado obrigatório ausente no quadro final ou gancho do Reels ausente no quadro 0 | Título do painel ausente no primeiro quadro ou apoio entra sem contexto | Estado correto com indicação de foco um pouco discreta |
| 12. Quadros da transição | Clarão involuntário, quadro vazio ou dois textos essenciais sobrepostos | Objeto de referência salta entre quadros vizinhos, ainda reconhecível | Borda ou fundo varia levemente sem afetar a leitura |

## 9. Bloco para o pedido de animação

```text
Use o motor do formato e preserve suas interfaces. Edite só o conteúdo previsto pela skill.
Faça cada cena, momento ou etapa ensinar uma ideia, com um foco visual por instante.
Use a grade de 8 px como referência e confira arte, rosto e legenda na composição final.
Reels 1080×1920 com arte em y=290–1230, legenda em y=1250–1400 e interface livre em y=0–270 e y=1440–1920.
Reels com texto ≥ 44 px e gancho no quadro 0. Painel 1080×900 com texto ≥ 40 px, título no quadro 0 e margens laterais ≥ 40 px.
Nas etapas interativas, siga os dois palcos e a escala de LAY.fs da skill. Preserve as posições entre etapas relacionadas.
Dê uma cor fixa por conceito e use 1–2 destaques por instante. Rotule dados, direções e unidades.
Use texto(), surge/K/E e a biblioteca de efeitos do motor (contar, frase/revelarFala, tracar, marcar, enfase, camera, codigo/focar). Mostre origem, ação e resultado nessa ordem.
Sincronize pelo M, com antecipação de 0,10–0,20 s quando houver entrada. Use 0,20–0,33 s e E.out como ponto de partida.
Se usar GSAP, escreva linha(tl, r, d, M) (o motor faz o seek); um controlador por propriedade. No Reels, escolha a entrada de cada cena (funde padrão + 1 tipo de ênfase). Sem Math.random, setTimeout ou animação/transição CSS.
Confira quadros de abertura, foco, resultado e troca. Teste o mesmo tempo após avançar e voltar e corrija problemas GRAVES e MÉDIOS.
```
