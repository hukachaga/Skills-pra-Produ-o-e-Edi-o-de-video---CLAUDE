# Ferramentas do estúdio

Rode os exemplos no PowerShell, a partir de `<pasta do estúdio>`. Os nomes de vídeos, roteiros e pastas são exemplos. Veja a [instalação dos ambientes](../README.md#requisitos-e-instalação).

## `baixar_gsap.py`

Baixa o GSAP 3.15.1 com DrawSVG, MotionPath e CustomEase, monta `tools/web/gsap-estudio.min.js` e copia o conjunto para as referências dos dois motores de vídeo. Rode uma vez depois de clonar. Ambiente `.venv`.

```powershell
.\.venv\Scripts\python.exe tools\baixar_gsap.py
```

## `capturar_animacao.py`

Captura o estado final de cada etapa do HTML em desktop e celular. O `index.html` precisa aceitar `?etapa=N&captura=1`. Gera PNGs individuais, grades e `capturas/console.txt`. Ambiente `.venv`, com Chromium instalado.

```powershell
.\.venv\Scripts\python.exe tools\capturar_animacao.py projetos\programacao\aula-01-filas\animacoes\fila --so 1,3
```

## `codex_imagem.py`

Pede ao Codex Desktop um PNG e confere se o arquivo tem canal com transparência efetiva quando solicitada. Usa `estilo-visual.md` se estiver presente, salvo com `--sem-estilo`. Ambiente `.venv`, com o app instalado e autenticado.

```powershell
.\.venv\Scripts\python.exe tools\codex_imagem.py --descricao "Três blocos em fila entrando numa CPU" --saida projetos\programacao\aula-01-filas\img\fila.png --fundo transparente --proporcao quadrada
```

## `codex_tarefa.py`

Delega um pedido em Markdown ou em texto ao Codex Desktop. `--pasta` indica a pasta de trabalho e `--saida` grava a resposta final. Use `--somente-leitura` para revisão e `--imagem` para capturas sem dados pessoais. Ambiente `.venv`, com o app instalado e autenticado.

```powershell
.\.venv\Scripts\python.exe tools\codex_tarefa.py --pasta projetos\programacao\aula-01-filas --texto "Revise o roteiro.md e aponte afirmações que precisam de fonte." --somente-leitura
```

## `compor_animacao.py`

Insere painéis no vídeo editado com a voz gravada. `enquadrar` detecta o rosto ou a webcam e gera uma prévia. `sincronizar` lê `momentos.json` e os tempos por palavra. `painel` gera quadros da composição para conferência. `renderizar` gera o MP4. Com `--finalizar`, também aplica legenda e exporta no formato escolhido. Ambiente `.venv`.

```powershell
.\.venv\Scripts\python.exe tools\compor_animacao.py enquadrar projetos\programacao\aula-01-filas\filas_EDITADO.mp4
.\.venv\Scripts\python.exe tools\compor_animacao.py sincronizar projetos\programacao\aula-01-filas\insercoes
.\.venv\Scripts\python.exe tools\compor_animacao.py painel projetos\programacao\aula-01-filas\insercoes --formato h
.\.venv\Scripts\python.exe tools\compor_animacao.py renderizar projetos\programacao\aula-01-filas\insercoes --formato h --finalizar
```

## `comum.py`

Módulo compartilhado de FFmpeg, GPU, áudio e tempos. É importado pelos scripts do ambiente `.venv`. Exemplo de uso em um script da pasta `tools/`:

```python
from comum import FFMPEG, rodar

rodar([FFMPEG, "-version"], silencioso=False)
```

## `conferir_fala.py`

Transcreve as falas sintetizadas com Whisper. Lê um JSON com `id`, `arquivo`, `texto` e `siglas` por trecho e devolve um JSON com a nota de semelhança, as siglas que falharam e o texto ouvido. `narrar.py` chama a conferência automaticamente. Ambiente `.venv`.

```powershell
.\.venv\Scripts\python.exe tools\conferir_fala.py pedido.json resultado.json
```

## `embutir_narracao.py`

Lê o roteiro e os WAVs da animação, converte as falas para MP3 mono com volume padronizado e grava o áudio dentro do `index.html`. O HTML continua sendo um arquivo único. Ambiente `.venv`.

```powershell
.\.venv\Scripts\python.exe tools\embutir_narracao.py projetos\programacao\aula-01-filas\animacoes\fila
```

## `extrair_slides.py`

Extrai texto de PPTX ou PDF. Grava `slides.md` e `estilo.json`, além de notas e imagens embutidas no caso do PPTX ou PNGs das páginas no caso do PDF. Ambiente `.venv`. Para PDF, instale `PyMuPDF`.

```powershell
.\.venv\Scripts\python.exe tools\extrair_slides.py aula.pptx --saida projetos\programacao\aula-01-filas\fonte
```

## `finalizar.py`

Enquadra e exporta o vídeo, com volume padronizado. O preset `aula` gera `_FINAL.mp4` em 1920×1080 a −16 LUFS, com SRT separado por padrão e capítulos quando fornecidos. O preset `reels` gera `_REELS.mp4` em 1080×1920 a 30 fps e −14 LUFS, com a legenda dinâmica queimada por padrão. Ambiente `.venv`.

```powershell
.\.venv\Scripts\python.exe tools\finalizar.py aula_EDITADO.mp4 --preset aula --capitulos capitulos.txt
.\.venv\Scripts\python.exe tools\finalizar.py gravacao_EDITADO.mp4 --preset reels
```

## `folha_cortes.py`

Lê `.cortes.json` e gera folhas PNG com os quadros antes e depois de cada junção e a forma de onda ao redor do ponto de corte. Use as folhas para encontrar sílabas, palavras ou gestos cortados. Ambiente `.venv`.

```powershell
.\.venv\Scripts\python.exe tools\folha_cortes.py bruto.mp4 --por-pagina 6
```

## `legendas.py`

Lê `.palavras.json`. No estilo `aula`, gera SRT e ASS para queima opcional. No estilo `reels`, gera ASS com uma a três palavras por vez e destaque na palavra falada. O arquivo de correções tem uma regra `errado => certo` por linha. Ambiente `.venv`.

```powershell
.\.venv\Scripts\python.exe tools\legendas.py aula_EDITADO.mp4 --estilo aula --correcoes correcoes.txt
.\.venv\Scripts\python.exe tools\legendas.py gravacao_EDITADO.mp4 --estilo reels --cor-destaque FFD400
```

## `montar_animacao.py`

Monta `index.html` para uma aula interativa a partir do motor de referência, de `conteudo.js`, `meta.json` e `extra.css`. Insere utilidades e imagens referenciadas como `__IMG:arquivo.webp__`. Depois de remontar, rode `embutir_narracao.py` para repor a voz. Ambiente `.venv`.

```powershell
.\.venv\Scripts\python.exe tools\montar_animacao.py projetos\programacao\aula-01-filas\animacoes\fila
```

## `narrar.py`

Gera WAVs de 24 kHz a partir de um roteiro JSON com `id` e `texto`. Aplica o glossário de pronúncia, verifica as falas e guarda a tentativa escolhida, as demais tentativas e os metadados. Roda em `.venv-qwen3tts` com o motor padrão. Para o motor antigo, use `.venv-chatterbox` com `--motor chatterbox`.

```powershell
.\.venv-qwen3tts\Scripts\python.exe tools\narrar.py projetos\reels\AAAA-MM-DD-filas\narracao.json --saida projetos\reels\AAAA-MM-DD-filas\narracao_audio
```

## `ocultar_dados.py`

Propõe tarjas sólidas a partir do OCR e de regras locais. `varrer` gera `.tarjas.json`, `conferir` produz folhas de inspeção e `aplicar` cria `_OCULTO.mp4`. `verificar` recebe o nome do original e faz OCR na versão tarjada. Confira visualmente e repita a verificação em fases diferentes. Ambiente `.venv` para o Python e PowerShell do Windows para o OCR.

Com a pasta `quadros` criada e `regras.json` preparado com os padrões e as tarjas manuais da gravação:

```powershell
ffmpeg -i bruto.mp4 -vf "fps=2,scale=2496:1404:flags=lanczos" -q:v 3 quadros\q_%05d.jpg
powershell -NoProfile -ExecutionPolicy Bypass -File tools\ocr_windows.ps1 -Pasta quadros -Saida ocr.jsonl
.\.venv\Scripts\python.exe tools\ocultar_dados.py varrer bruto.mp4 --ocr ocr.jsonl --regras regras.json --quadros quadros
.\.venv\Scripts\python.exe tools\ocultar_dados.py conferir bruto.mp4
.\.venv\Scripts\python.exe tools\ocultar_dados.py aplicar bruto.mp4
.\.venv\Scripts\python.exe tools\ocultar_dados.py verificar bruto.mp4 --regras regras.json --fase 0.17
```

## `ocr_windows.ps1`

Lê PNGs e JPEGs de uma pasta com o OCR do Windows. Grava uma linha JSON por imagem, com o texto e as coordenadas de cada palavra. Ambiente Windows PowerShell, com o idioma de OCR `pt-BR` instalado para usar o padrão.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\ocr_windows.ps1 -Pasta quadros -Saida ocr.jsonl
```

## `propor_cortes.py`

Lê os tempos por palavra e gera `.cortes.json` e `.cortes.md` para revisão. Ajusta as bordas pela energia do áudio. Use `fala` para câmera, `tela` para preservar ações na tela durante silêncios e `slides` para apresentação com voz. Ambiente `.venv`.

```powershell
.\.venv\Scripts\python.exe tools\propor_cortes.py bruto.mp4 --modo tela
```

## `renderizar_animacao.py`

Produz o Reels animado. `sincronizar` junta as falas, confere e alinha o roteiro pelo Whisper e grava os tempos no HTML. `painel` gera uma grade de conferência. `renderizar` captura a animação com Playwright, codifica com NVENC e junta a narração. `capa` exporta a imagem de capa. Ambiente `.venv`.

```powershell
.\.venv\Scripts\python.exe tools\renderizar_animacao.py sincronizar projetos\reels\AAAA-MM-DD-filas --glossario glossario\programacao.txt
.\.venv\Scripts\python.exe tools\renderizar_animacao.py painel projetos\reels\AAAA-MM-DD-filas --zonas
.\.venv\Scripts\python.exe tools\renderizar_animacao.py renderizar projetos\reels\AAAA-MM-DD-filas --finalizar
```

## `renderizar_cortes.py`

Aplica a lista revisada de cortes e gera `_EDITADO.mp4`, `_EDITADO.palavras.json` e `_EDITADO.srt` com os tempos ajustados à edição. Ambiente `.venv`.

```powershell
.\.venv\Scripts\python.exe tools\renderizar_cortes.py bruto.mp4
```

## `sobrepor_animacao.py`

Compõe um HTML transparente sobre um vídeo vertical. O HTML fica em `animacao/index.html` e expõe `window.__pronto`, `window.__render(t)` e `window.__info.cenas`. O subcomando `painel` usa `bruto.mp4` na pasta do projeto para gerar uma grade. `renderizar` recebe o vídeo e a trilha por argumento. Os caminhos relativos desses arquivos e da saída partem da pasta do projeto. Ambiente `.venv`.

```powershell
.\.venv\Scripts\python.exe tools\sobrepor_animacao.py painel projetos\reels\AAAA-MM-DD-filas --zonas
.\.venv\Scripts\python.exe tools\sobrepor_animacao.py renderizar projetos\reels\AAAA-MM-DD-filas --video bruto.mp4 --trilha trilha.wav --saida sobreposto.mp4
```

## `testar_navegacao.py`

Testa a animação interativa com voz no Chromium. Verifica reprodução, pausa, retomada, navegação, som desligado, redimensionamento no celular e erros de JavaScript. Retorna código 1 se algum teste falhar. Ambiente `.venv`.

```powershell
.\.venv\Scripts\python.exe tools\testar_navegacao.py projetos\programacao\aula-01-filas\animacoes\fila
```

## `topicos.py`

Gera cartões numerados transparentes a partir de `topicos.json`, com tempos do vídeo editado. Com `--video`, gera também uma folha de conferência. Passe o mesmo JSON a `finalizar.py --preset reels --topicos` para colocar os cartões abaixo da legenda dinâmica. Ambiente `.venv`.

```powershell
.\.venv\Scripts\python.exe tools\topicos.py gerar topicos.json --video gravacao_EDITADO.mp4
```

## `transcrever.py`

Transcreve com faster-whisper, usando GPU por padrão. Pode receber glossários por tema. Gera `.palavras.json` com tempos por palavra, `.srt` e `.txt`. Ambiente `.venv`.

```powershell
.\.venv\Scripts\python.exe tools\transcrever.py bruto.mp4 --glossario glossario\geral.txt glossario\programacao.txt
```

## `video_animacao.py`

Exporta em 16:9 as animações interativas com a voz embutida, capturando quadro a quadro com o relógio da página controlado. Gera clipes por animação, vídeo editado combinado, capítulos e vídeo final na pasta `video/` da aula. Ambiente `.venv`.

```powershell
.\.venv\Scripts\python.exe tools\video_animacao.py projetos\programacao\aula-01-filas --animacoes fila,pilha --nome estruturas
```

## `voz_estudo_avaliar.py`

Mede o erro de palavras (WER) com Whisper, depois calcula semelhança com a voz real (ECAPA) e qualidade do áudio (DNSMOS). Lê os MP3s processados por `voz_estudo_pagina.py` em `final/`, com uma subpasta por configuração. Gera `metricas.json` e uma tabela. Ambientes `.venv` para `whisper` e `.venv-qwen3tts` para `voz`.

```powershell
.\.venv\Scripts\python.exe tools\voz_estudo_avaliar.py whisper projetos\_voz\estudo\final
.\.venv-qwen3tts\Scripts\python.exe tools\voz_estudo_avaliar.py voz projetos\_voz\estudo\final
```

## `voz_estudo_gerar.py`

Gera as frases de teste com Chatterbox, aplicando o glossário de pronúncia. Aceita uma configuração por chamada ou uma lista em `--lote`. O modo `mtl` usa o pacote de `requisitos/chatterbox.txt`. O modo `ptbr` requer o módulo adicional `chatterbox_ptbr`. Ambiente `.venv-chatterbox`.

```powershell
.\.venv-chatterbox\Scripts\python.exe tools\voz_estudo_gerar.py --motor mtl --ref projetos\_voz\amostra.wav --saida projetos\_voz\estudo\bruto\A_atual --exp 0.35 --cfg 0.3
```

## `voz_estudo_mix.py`

Junta uma referência espontânea a perguntas e siglas de uma aula. Usa tempos e transcrição por palavra, grava WAVs de 24 kHz e seus textos e monta `refs/mix.json`. Ajuste `PERG`, `SIGLA` e `MIXES` às suas gravações antes de usar. Ambiente `.venv`, com `soundfile` instalado.

```powershell
.\.venv\Scripts\python.exe tools\voz_estudo_mix.py projetos\_voz\estudo
```

## `voz_estudo_pagina.py`

Pós-processa as versões da primeira rodada conforme as receitas do script, ajusta o volume e monta `escuta/index.html`. A página offline embaralha as versões de cada frase, recebe notas de 1 a 5 e exibe o ranking. Ambiente `.venv`.

```powershell
.\.venv\Scripts\python.exe tools\voz_estudo_pagina.py projetos\_voz\estudo
```

## `voz_estudo_pagina2.py`

Monta `escuta_r2/index.html` para a segunda rodada, lendo `frases_r2.json` e uma ou mais configurações `NOME=pasta`. As pastas relativas começam na pasta do estudo. Ambiente `.venv`.

```powershell
.\.venv\Scripts\python.exe tools\voz_estudo_pagina2.py projetos\_voz\estudo A=r2\r04__fund__t0.9\s1 B=r2\m1_perg__esp__t0.7\s1
```

## `voz_estudo_qwen.py`

Gera as frases de teste com Qwen3-TTS 1.7B Base, usando uma referência WAV e o texto correspondente em `refs.json` ao lado do WAV. Ambiente `.venv-qwen3tts`.

```powershell
.\.venv-qwen3tts\Scripts\python.exe tools\voz_estudo_qwen.py --ref projetos\_voz\estudo\refs\r04.wav --saida projetos\_voz\estudo\bruto\E_qwen_r04
```

## `voz_estudo_r2.py`

Gera em lote as frases da segunda rodada, variando referência, grafia das siglas, temperatura e semente. Guarda WAVs por semente e `textos.json` por configuração. Ambiente `.venv-qwen3tts`.

```powershell
.\.venv-qwen3tts\Scripts\python.exe tools\voz_estudo_r2.py projetos\_voz\estudo --refs r04,m1_perg --grafias fund,hif,cru,esp --temps 0.7,0.9 --sementes 1,2
```

## `voz_estudo_r2_avaliar.py`

Mede reconhecimento de siglas sem dicas ao Whisper e probabilidade de português. A segunda etapa mede ECAPA, DNSMOS e a subida do tom no fim das perguntas, reunindo os resultados em `metricas.json`. Ambientes `.venv` para `whisper` e `.venv-qwen3tts` para `voz`.

```powershell
.\.venv\Scripts\python.exe tools\voz_estudo_r2_avaliar.py whisper projetos\_voz\estudo\r2
.\.venv-qwen3tts\Scripts\python.exe tools\voz_estudo_r2_avaliar.py voz projetos\_voz\estudo\r2
```

## `voz_estudo_refs.py`

Escolhe trechos de fala espontânea, contínua e fluente, de cerca de 10,5 s. Lê WAVs e `.palavras.json` em `fontes/` e gera `refs/rNN.wav` e `refs/refs.json`. Reserva trechos em `reais/` para medir semelhança com a voz gravada. Ambiente `.venv`.

```powershell
.\.venv\Scripts\python.exe tools\voz_estudo_refs.py projetos\_voz\estudo --n 8
```
