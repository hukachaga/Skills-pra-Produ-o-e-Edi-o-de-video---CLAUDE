---
name: aula-animada
description: Transforma uma apresentação de aula (PPTX ou PDF) em animações didáticas interativas em HTML puro (arquivo único, offline, funciona no celular), com o conteúdo revisado e corrigido, e narração com a voz clonada do professor. Use quando o professor mandar slides e pedir animação, aula animada, explicação animada, HTML interativo para alunos, ou "transforma esse slide/essa aula em animação".
---

# Aula animada (PPTX/PDF → HTML interativo com a voz do professor)

Entrada típica: `/aula-animada <caminho .pptx|.pdf> [disciplina] [aula NN] [quais slides]`

Ferramentas: `.venv\Scripts\python.exe tools\…` (vídeo, captura) e `.venv-chatterbox\Scripts\python.exe tools\narrar.py` (voz).
Referência de qualidade e **motor** da animação: `referencia/von-neumann.html` (nesta pasta da skill).
Modelo de pedido: `modelo-pedido.md` (nesta pasta). Guia de design (tipografia, cor, layout, movimento, anti-padrões e
checklist do crítico): `.claude\skills\producao-de-conteudo\guia-design.md`. O método segue o molde do repositório *uno-com-escada*:
pedido com prioridades e restrições, crítico visual que só vê as capturas, e critério de "pronto quando".

## 1. Preparar
- Pasta: `projetos\<disciplina>\aula-NN-<tema>\` (crie o `aula.md` se não existir).
- Extrair o conteúdo:
  ```
  .venv\Scripts\python.exe tools\extrair_slides.py <arquivo> --saida projetos\<disc>\aula-NN-<tema>\fonte
  ```
  Leia `fonte\slides.md` (texto + notas) e `fonte\estilo.json` (cores/fontes). PDF: veja `fonte\paginas\*.png`.

## 2. Revisar o conteúdo (antes de animar)
> **Divisão Claude × Codex (economia de cota):** siga `.claude\skills\producao-de-conteudo\divisao-claude-codex.md`.
> Código de animação, críticas, checagem de fatos, imagens e textos longos vão para o Codex
> (`tools\codex_tarefa.py`); o Claude decide, conversa com o professor e faz a conferência final.

- Confira os fatos de cada slide (datas, definições, números). O **Codex** faz o rascunho do
  `revisao.md` com busca na web (`codex_tarefa.py`); o Claude confere os pontos que mudam a aula. Ex. real: o slide dizia "von Neumann propôs em 1952", mas a proposta é de 1945 (EDVAC).
- Escreva `fonte\revisao.md`: o que está correto, o que corrigir (com fonte) e o que vale complementar.
- A animação usa o conteúdo **corrigido**. Liste as correções para o professor ajustar os slides.

## 3. Planejar (mostrar ao professor ANTES de construir)
- Nem todo slide precisa de animação. Escolha os conceitos em que **movimento ensina**: fluxos, ciclos,
  processos passo a passo, comparações, "o que acontece quando…". Normalmente são 1 a 4 por aula.
- Para cada uma, preencha `animacoes\<slug>\pedido.md` a partir do `modelo-pedido.md`, com etapas e legendas.
- Apresente a lista (título, slides de origem, nº de etapas, ideia central) e **espere aprovação**.

## 4. Construir
Não edite o motor à mão: escreva só o **conteúdo** e monte com o motor da referência.
- Em `animacoes\<slug>\` crie três arquivos:
  - `conteudo.js`: parte 1 (`LAY`, `INFO`, `desenhar()` e ajudantes do desenho) + a linha `//@@ETAPAS@@` +
    parte 2 (`const ETAPAS = [{cap, run}, …];`). Modelos prontos: as animações das aulas 1 a 3 de
    `projetos\arquitetura-de-computadores\` (gráfico, chips, bits clicáveis, circuito, etc.).
  - `meta.json`: `{"kicker": "Aula 02 · Arquitetura de Computadores", "titulo", "h2", "p", "aria"}`.
  - `extra.css`: estilos do conteúdo. Inclua `.cap{min-height:calc(2.8em + 26px)}` e
    `@media (max-width:600px){.cap{min-height:calc(5.6em + 22px)}}`, que evitam o desenho "pular" quando a legenda muda de tamanho.
  - Monte: `.venv\Scripts\python.exe tools\montar_animacao.py animacoes\<slug>`. Rode de novo a cada mudança e,
    depois de montar, refaça o `embutir_narracao.py` (o `index.html` volta sem voz).
- Utilidades já disponíveis (de `referencia\comum.js`): `E`, `$`, `comp(id)` (componente com ficha), `grupo(id)`,
  `T(pai, x, y, texto, tamanho, classe)`, `voar(c, rótulo, tipo, pontos)`, `apaga(c, …ids)`, `marca(id, classe)`,
  `pulsa(c, ids)`, `escolheLay()`. Do motor: `c.surge`, `c.texto`, `c.espera` (pausável), `?etapa=N&captura=1`.
- Layout: **paisagem 1600×760** (não 900: a área útil do notebook é mais larga que 16:9 e o 900 encolhe o texto) e
  **retrato 900 × 1270–1300**, que no celular fica limitado pela largura. Texto mínimo: 0,6 do `fs` na paisagem e
  0,55 no retrato. Etapa com cenas diferentes: esconda a anterior com `apaga()` + `display:none`, para o toque não
  abrir ficha de elemento invisível.
- Use **números e legendas corrigidos**. Siglas aparecem escritas certo na tela; a pronúncia é tratada na narração.
- Imagens só se forem essenciais: `/codex-imagem` (fundo transparente), convertidas para **WebP** (~600 px) e
  referenciadas como `'__IMG:nome.webp__'`, que o montador embute.
- O **motor** (navegação, voz, Pausar) mora só em `referencia\von-neumann.html`. Corrigiu o motor? Remonte todas as
  animações com o montador; a von Neumann da Aula 1 é a própria referência (copie e embuta a voz).
  Comportamento esperado dos botões: Pausar congela voz e animação; Continuar retoma do mesmo ponto; ◀ ▶▶ e as
  bolinhas mantêm a reprodução se estava tocando; a barra de endereço do celular não reinicia a etapa; aba escondida pausa.

## 5. Verificar (crítico visual + conteúdo)
```
.venv\Scripts\python.exe tools\capturar_animacao.py projetos\<…>\animacoes\<slug>
```
- `capturas\console.txt` precisa estar vazio.
- Etapa interativa (ex.: bits clicáveis)? Teste o clique com um script Playwright curto antes do crítico.
- **Crítico visual:** peça ao **Codex** a cada rodada (`codex_tarefa.py --somente-leitura --imagem …`), passando os caminhos de
  `capturas\painel_desktop.png`, `capturas\painel_celular.png` (e as individuais, se precisar ampliar) e o
  `pedido.md`, sem o código. Peça os defeitos classificados em grave, médio ou menor (texto cortado, sobreposição,
  ilegível no celular, elemento fora do lugar, etapa que não mostra o que a legenda diz) **pelo checklist de
  acabamento e pelos anti-padrões do guia de design** (seções 7 e 8).
- Corrija e recapture até não sobrar nada acima de "menor" (no máximo 3 rodadas).
- **Crítico de conteúdo:** o **Codex** (`--somente-leitura`) lê `ETAPAS`/`INFO` e o `revisao.md` e aponta erros técnicos.

## 6. Narração com a voz do professor
1. Gere `animacoes\<slug>\narracao.json` com `[{id: "e01", texto: <legenda da etapa 1>}, …]`
   (texto em português corrido, sem símbolos de interface).
2. Pronúncia (`glossario\pronuncia.txt`):
   - **Siglas soletradas:** grafia **fundida** (uma palavra, acento só na última letra) com a **hifenizada como
     alternativa** depois de `|`: `CPU => cepeú | cê-pê-u`, `SSI => esseesseí | ésse-ésse-í`. Com espaço ou vírgula entre
     as letras, a voz pausa a cada letra e fica arrastada. Sigla sem regra é soletrada sozinha pelo `narrar.py` (fundida,
     com hífen de alternativa) e aparece no aviso "siglas sem regra no glossário". Confira esse aviso: sigla lida como
     palavra (RAM, ULA, NASA, KB) ou com pronúncia própria (IEEE = "í-três-é") precisa de regra **sem** `|`.
     No `texto`, escreva a sigla normal, em maiúsculas.
   - Acrescente também os termos em inglês e as **letras soltas** (variáveis A/B/C, soletradas como "á", "bê", "cê").
   - Números saem por extenso, mas **não** escreva "5 000" (com espaço) nem sequências de bits para soletrar
     ("00000101"): a voz lê picado ou erra a contagem. Prefira "cinco mil" e "como mostra a tela".
3. Gere com a voz clonada (motor padrão: **Qwen3-TTS** + trecho de fala espontânea `projetos\_voz\referencia.wav`,
   vencedor do teste às cegas de 14/12/2026; gera em lote, ~1–2 s por segundo de áudio):
   ```
   .venv-qwen3tts\Scripts\python.exe tools\narrar.py <…>\narracao.json --saida <…>\narracao_audio
   ```
4. **Conferência com o Whisper (automática):** o `narrar.py` transcreve cada fala, confere a frase e cada sigla e refaz
   sozinho as reprovadas (outra semente; depois a grafia alternativa), até 3 tentativas. Leia o relatório `[OK ]`/`[VER]`;
   em `[VER]`, ouça, ajuste o texto ou a grafia e refaça só essas com `--so e03,e07`.
5. Embuta (a velocidade sai da narração: **1,08x** no Qwen (atempo leve, pedido do professor); 1,15x só em narrações
   antigas do Chatterbox):
   ```
   .venv\Scripts\python.exe tools\embutir_narracao.py <…>\animacoes\<slug>
   ```
6. **Teste os botões** com a voz já embutida (Pausar/Continuar, ▶▶ tocando, som desligado, celular):
   ```
   .venv\Scripts\python.exe tools\testar_navegacao.py <…>\animacoes\<slug>
   ```
   Precisa terminar em "RESULTADO: tudo OK" antes de publicar.

## 7. Entregar
- Abra para o professor: servidor local `animacoes` do `.claude\launch.json` → `http://localhost:8765/<disc>/aula-NN-<tema>/animacoes/<slug>/`.
- Relate: as animações, as correções de conteúdo feitas, o tamanho do arquivo e o que ele deve conferir ao ouvir.
## 8. Publicar (opcional)
O estúdio original publica as animações num portal estático próprio (script `publicar_portal.py`, não incluído neste
repositório por conter dados do servidor). Qualquer hospedagem de arquivos estáticos serve: a animação é um
`index.html` único e offline. Publique **somente com o OK do professor** e entregue o link **da aula**.

## Regras
- A amostra de voz (`projetos\_voz\`) **nunca** é publicada nem copiada para fora do PC.
- Tela de abertura com o aviso "Narração com voz sintetizada por IA a partir da voz do professor".
- Não colocar nome, foto ou dados de alunos.
- Economia de cota (plano Pro): uma conversa nova por aula; o crítico visual usa os **painéis** (uma imagem
  por viewport), e não 30 capturas soltas.
