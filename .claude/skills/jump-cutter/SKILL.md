---
name: jump-cutter
description: Corta um vídeo bruto (gravação contínua) em um vídeo limpo — remove silêncios, hesitações e tentativas repetidas de frase, mantendo a última tentativa, com cortes precisos conferidos na forma de onda e nos quadros. Use quando o professor pedir para cortar, limpar, "jump cut", tirar silêncios/erros de uma gravação, ou como primeira etapa das skills aula-16x9 e reels-9x16. Funciona para vídeo falando para a câmera, tela + webcam (OBS) e slides com voz.
---

# Jump Cutter

Transforma a gravação bruta em fala contínua e limpa. A **precisão do corte** é a prioridade:
nunca cortar sílaba, nunca deixar meia palavra da tentativa errada, nunca acelerar/alterar a voz.

Ferramentas (sempre com o Python do ambiente do projeto):
`.venv\Scripts\python.exe tools\<script>.py` — rode a partir da pasta `<pasta do estúdio>`.

## Entrada esperada
`/jump-cutter <caminho do vídeo> [modo] [disciplina/tema] [termos extras]`

## 1. Preparar o projeto
- Organização (uma pasta por vídeo, agrupada por disciplina):
  - Aulas: `projetos\<disciplina>\aula-NN-<tema-curto>\` (ex.: `projetos\arquitetura-de-computadores\aula-01-introducao\`)
  - Reels: `projetos\reels\AAAA-MM-DD-<tema-curto>\`
- Se o vídeo já está na pasta certa (gravado direto nela pelo OBS), trabalhe ali mesmo.
  Se não, crie a pasta e **copie** o vídeo para lá (nunca mova nem apague o original sem o professor pedir).
- Se existir `aula.md` na pasta, leia antes: tem a apresentação, os objetivos e o roteiro da aula.
- Descubra o **modo** (se não foi dito, extraia um quadro com ffmpeg e olhe):
  - `fala` — professor falando para a câmera (corte enxuto, estilo jump cut).
  - `tela` — IDE/terminal/slides + webcam no canto (OBS). Silêncio com a tela mudando
    (digitando, compilando, rolando código) é conteúdo: **acelera 3x** em vez de cortar.
  - `slides` — slides/tela só com voz (intermediário).
- Escolha o glossário: `glossario\geral.txt` + o da disciplina
  (`programacao`, `arquitetura`, `sistemas-operacionais`, `ia-aplicada`, `jogos`).
  Termos novos que aparecerem no vídeo → acrescente ao arquivo da disciplina.
  O Whisper só aproveita ~650 caracteres de termos: passe em `--termos` os 10–20 termos mais
  importantes **deste** vídeo (do `aula.md`/slides). Eles têm prioridade sobre os glossários.

## 2. Transcrever (GPU)
```
.venv\Scripts\python.exe tools\transcrever.py <video> --glossario glossario\geral.txt glossario\<disciplina>.txt [--termos "x, y"]
```
Gera `<nome>.palavras.json`, `.srt`, `.txt`. Leia o `.txt` inteiro.
Termos que o Whisper errou → anote em `<pasta>\correcoes.txt` no formato `errado => certo`.

## 3. Propor cortes
```
.venv\Scripts\python.exe tools\propor_cortes.py <video> --modo fala|tela|slides
```
Leia `<nome>.cortes.md`. O script já marca retomadas óbvias e hesitações isoladas.
**Sua revisão semântica é obrigatória** — edite `<nome>.cortes.json` (campo `manter`, e `motivo`):
- Retomadas que o script não pegou: frase recomeçada com outras palavras, frase abandonada no meio,
  "não, pera", "deixa eu falar de novo", "corta", "vou repetir". Mantenha **só a última tentativa**.
- O Whisper às vezes "limpa" repetições na transcrição. Se um trecho parece longo demais para o
  texto que tem, desconfie de uma tentativa escondida — confira na folha de cortes/áudio.
- Comentários fora da aula ("tá gravando?", "ok, vamos lá", ajeitar microfone) → remover.
- Para ajustar uma borda, edite `inicio`/`fim` do trecho (segundos). Não apague a chave `palavras`.
- Modo `tela`: confira os trechos `velocidade: 3` — se for algo que o aluno precisa ver com calma
  (ex.: saída do programa), mude para `1`; se for espera inútil (instalando, carregando), pode remover.

## 4. Renderizar e conferir
```
.venv\Scripts\python.exe tools\renderizar_cortes.py <video>
.venv\Scripts\python.exe tools\folha_cortes.py <video>
```
Abra **todas** as páginas `<nome>.folha_XX.png` (Read). Em cada junção:
- Forma de onda: a linha vermelha deve cair em silêncio/vale — nunca no meio de um bloco de voz.
- Quadros (modo fala): evite olho fechado, boca aberta, gesto cortado. Se precisar, mova a borda
  alguns centésimos (até ~0,15 s) para um quadro melhor sem invadir a fala.
- Para áudio duvidoso, extraia o trecho e verifique com `ffmpeg -ss … -t 2` + `silencedetect`/`astats`.
Corrija o `cortes.json` e renderize de novo até ficar limpo.

## 5. Entregar
- Saída: `<nome>_EDITADO.mp4` + `<nome>_EDITADO.srt` + `<nome>_EDITADO.palavras.json` (base das legendas).
- Relate: duração original → editada, quantos cortes, o que foi removido (lista curta) e qualquer ponto
  que o professor deve ouvir pessoalmente.
- **Nunca** apague o bruto ou arquivos intermediários sem confirmação explícita.

## Meu estilo de gravação (personalize)
<!-- O professor vai ajustando esta seção com o tempo. Exemplos: -->
- Quando erro, paro, respiro e repito a frase inteira desde o começo.
- Às vezes olho para baixo (roteiro/teclado) antes de falar: nesses casos o corte pode ser bem seco.
- Palavra-código para "corta isso": (definir — ex.: "corta").
