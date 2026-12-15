# Voz clonada

O `narrar.py` usa o Qwen3-TTS 1.7B Base para reproduzir localmente o timbre, o ritmo e a entonação do professor. A referência combina um WAV de **fala espontânea de aula** com a transcrição exata do que foi dito. Inclua perguntas reais na referência composta. A maneira como você faz uma pergunta serve de exemplo para o motor.

O Qwen gera as falas em lote, com temperatura **0,7**, e grava um WAV de 24 kHz por trecho. A velocidade **1,08×** fica nos metadados. Ao sincronizar o Reels ou embutir a voz na aula HTML, o FFmpeg aplica `atempo` para acelerar mantendo o tom. Nos testes, o filtro `rubberband` piorou a qualidade. A velocidade de 1,15× pertencia à receita antiga do Chatterbox.

## Preparar sua referência

1. Separe uma gravação própria de aula com fala contínua, clara e espontânea. Procure um trecho em que esteja explicando um conceito com seu ritmo habitual, como numa conversa com a turma. Use esse trecho como base.
2. Para compor a referência, acrescente perguntas que você de fato fez durante as aulas e, se forem relevantes para o conteúdo, trechos com siglas. Corte entre frases ou palavras completas e deixe pausas curtas entre os pedaços. O `voz_estudo_mix.py` usa pausas de 0,35 s.
3. Salve a montagem em `projetos/_voz/referencia.wav` e a transcrição, em UTF-8, em `projetos/_voz/referencia.txt`. Use o Whisper para começar e confira a transcrição ouvindo o WAV inteiro. Preserve as palavras, a ordem e a pontuação das perguntas.
4. No roteiro JSON, escreva um objeto por cena ou etapa, com `id` e `texto`, por exemplo `[{"id": "c01", "texto": "Por que a CPU precisa de cache?"}]`. Rode em `<pasta do estúdio>`:

   ```powershell
   .\.venv-qwen3tts\Scripts\python.exe tools\narrar.py projetos\reels\AAAA-MM-DD-cache\narracao.json --saida projetos\reels\AAAA-MM-DD-cache\narracao_audio
   ```

Para testar outro WAV, passe `--amostra`. O Qwen requer um `.txt` com o mesmo nome ao lado dele. Mantenha referência, transcrição, gravações e páginas de escuta no computador, fora do repositório e do Codex. Inclua no material final o aviso de que a narração foi sintetizada por IA a partir da voz do professor.

## Pronúncia e conferência

Escreva as siglas normalmente no roteiro e na legenda. Para a geração, `glossario/pronuncia.txt` aplica regras `escrito => falado | alternativa`. Coloque regras de várias palavras antes das que casam com uma palavra só.

| Caso | Grafia enviada ao Qwen |
| --- | --- |
| Todas as letras têm nome simples, como CPU. | Fundida, como **cepeú**. A alternativa no glossário é `cê-pê-u`. |
| Há uma letra de nome longo, como em RTX. | Letras separadas, como **érre tê xis**. O script deriva essa forma de `érre-tê-xis` no glossário. |
| A sigla é dita como palavra, como RAM. | Pronúncia direta, como `RAM => ram`. |

`conferir_fala.py` roda no ambiente principal. O Whisper recebe as siglas esperadas como dica e compara a frase ouvida com o roteiro. Uma semelhança abaixo de 70% ou uma sigla esperada que falhou reprova a tentativa. **“RTXIS” reprova para “RTX”**. A checagem de siglas usa as regras com alternativa e as siglas tratadas pelo soletramento automático.

O detector de fim cortado compara a energia dos últimos 30 ms da fala com o pico do trecho. Se a voz ainda estiver soando forte na borda, a fala é reprovada. Para dar tempo de o som decair, o código acrescenta quatro quadros de silêncio aos códigos do Qwen **antes da decodificação**.

Por padrão, há até três tentativas. A segunda usa outra semente. Na terceira, o script também troca a grafia da sigla reprovada quando há alternativa. A melhor tentativa vira o WAV de saída e as demais ficam em `tentativas/`. Ouça os itens marcados `[VER]`, ajuste o texto ou o glossário e repita o comando com `--so c01` para refazer só aquele trecho.

## Resultados da escuta às cegas

As notas foram dadas pelo professor em escala de 1 a 5, com a ordem das amostras embaralhada por frase.

| Rodada | Configuração com maior nota | Comparação |
| --- | --- | --- |
| 1 | Qwen com fala espontânea — **4,83** | Chatterbox com amostra lida — **2,67** |
| 2 | Qwen com referência que inclui perguntas e temperatura 0,7 — **3,43** | Configuração anterior — **2,43** |

A primeira rodada comparou motores e tipos de referência. A segunda concentrou a escuta em siglas e na entonação de perguntas e exclamações.

## Refazer o estudo com sua voz

1. Em `projetos/_voz/estudo/fontes/`, coloque um WAV e o `.palavras.json` correspondente por gravação. Gere a transcrição com `transcrever.py`. Crie `frases.json` como uma lista de objetos com `id` (`f1`, `f2` etc.) e `texto`. Execute `voz_estudo_refs.py` para separar candidatos de referência e trechos reais de comparação.
2. Na primeira rodada, gere os mesmos textos com `voz_estudo_gerar.py` (Chatterbox) e `voz_estudo_qwen.py`. Para usar as receitas existentes de `voz_estudo_pagina.py`, coloque as saídas em `bruto/A_atual/` e `bruto/E_qwen_r04/`. Rode o script da página e abra `escuta/index.html` localmente. As receitas são definidas em `RECEITAS`. A variante que usa `rubberband` exige esse filtro no FFmpeg. A comparação básica usa o modo `mtl` do Chatterbox.
3. Na segunda rodada, ajuste `PERG`, `SIGLA` e `MIXES` de `voz_estudo_mix.py` numa cópia de trabalho para apontar para os nomes e tempos de suas gravações e para a referência espontânea escolhida. Instale `soundfile` em `.venv` para rodar o script. Confira os textos dos WAVs compostos em `refs/`. Crie `frases_r2.json` com `id`, `texto` e `tipo`, incluindo perguntas, exclamações e siglas.
4. Use `voz_estudo_r2.py` para comparar referências, grafias, temperaturas e sementes. Em seguida, passe as pastas de duas ou mais configurações a `voz_estudo_pagina2.py`, como `A=r2\r04__fund__t0.9\s1 B=r2\m1_perg__esp__t0.7\s1`. Ouça em `escuta_r2/index.html` e dê notas antes de conferir o ranking.
5. Para complementar a escuta, rode `voz_estudo_avaliar.py` sobre os MP3s da pasta `final/` na primeira rodada e `voz_estudo_r2_avaliar.py` sobre os WAVs da pasta `r2/` na segunda. Rode primeiro `whisper` em `.venv` e depois `voz` em `.venv-qwen3tts`. A segunda rodada reconhece siglas sem dica e mede a subida final do tom das perguntas. Ajuste no avaliador os IDs esperados em `SIGLAS`, `PERG` e `SOBE` e os nomes das gravações de referência para as perguntas. Para medir a subida, inclua perguntas reais de sim ou não e confira se o Whisper marcou o ponto de interrogação no fim.

[Comandos e ambientes dos scripts do estudo](ferramentas.md#voz_estudo_avaliarpy)
