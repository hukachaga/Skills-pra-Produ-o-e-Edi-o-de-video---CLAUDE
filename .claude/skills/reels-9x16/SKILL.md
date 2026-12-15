---
name: reels-9x16
description: Produz um vídeo vertical 9:16 para Instagram Reels (ou TikTok/Shorts) sobre tecnologia, computação ou jogos a partir de uma gravação própria — corte enxuto, gancho forte nos primeiros segundos, legenda dinâmica palavra a palavra na área segura, áudio alto e padronizado, e texto do post com hashtags. Use quando o professor pedir Reels, vídeo vertical, vídeo para Instagram/TikTok/Shorts.
---

# Reels 9:16

Conteúdo: tecnologia, computação, IA, jogos — levando discussões de aula para as redes.
Tom: professor que explica bem, direto, sem jargão sem explicação. Português do Brasil.

Ferramentas: `.venv\Scripts\python.exe tools\<script>.py` a partir de `<pasta do estúdio>`.

## Entrada esperada
`/reels-9x16 <vídeo> [tema] [termos extras]`

## Etapas
> **Divisão Claude × Codex (economia de cota):** siga `.claude\skills\producao-de-conteudo\divisao-claude-codex.md`.
> Código de animação, críticas, checagem de fatos, imagens e textos longos vão para o Codex
> (`tools\codex_tarefa.py`); o Claude decide, conversa com o professor e faz a conferência final.

1. **Cortes** — siga a skill `jump-cutter` com `--modo fala` (vídeo gravado no celular, na vertical).
   Ritmo de rede social: corte seco, sem respiros longos. Glossário: `geral` + o do tema
   (`jogos`, `ia-aplicada`, etc.).
2. **Gancho (primeiros 3 s)** — leia `<nome>.cortes.md` e avalie a abertura:
   - Começa com "Oi pessoal, hoje eu vou falar…"? Isso perde a audiência. Proponha começar
     pela frase mais forte (pergunta, dado surpreendente, afirmação polêmica).
   - Para reordenar, adicione `"ordem": 1, 2, 3…` nos trechos do `cortes.json` (trechos sem
     `ordem` vão depois, na ordem original). **Mostre a proposta ao professor antes de aplicar.**
   - Corte despedidas longas ("é isso, pessoal, curte e compartilha…") — no máximo uma frase de CTA.
3. **Renderizar e conferir** como no jump-cutter (`renderizar_cortes.py` + `folha_cortes.py`).
4. **Duração** — ideal 30–90 s. Se passar de 90 s, sugira o que cortar (ou dividir em 2 partes).
5. **Legenda dinâmica**:
   ```
   .venv\Scripts\python.exe tools\legendas.py <nome>_EDITADO.mp4 --estilo reels --correcoes <pasta>\correcoes.txt
   ```
   Opções: `--cor-destaque FFD400` (cor da palavra falada), `--altura 0.68` (0 = topo, 1 = base;
   mantenha entre 0.55 e 0.72 para fugir da interface do Instagram), `--sem-caixa-alta`.
   Leia o `.reels.ass` por cima e corrija termos errados direto no arquivo, se precisar.
5b. **Tópicos numerados (opcional)** — Reels em formato de lista ("5 coisas sobre X", "3 erros de…"): um cartão
   fixo no topo enquanto o professor fala de cada item (número grande + título + subtítulo + selo).
   Monte `<pasta>\topicos.json` com os tempos do `_EDITADO` (início de cada item pelo `.palavras.json`):
   ```json
   {"total": 5, "topicos": [{"ini": 2.2, "fim": 23.5, "titulo": "HyperFrames", "sub": "HTML vira vídeo", "selo": "grátis"}]}
   ```
   ```
   .venv\Scripts\python.exe tools\topicos.py gerar <pasta>\topicos.json --video <nome>_EDITADO.mp4
   ```
   Confira `topicos\conferencia.png` (cartão sobre o vídeo, com as zonas do Instagram). Título curto (≤ 16 caracteres;
   o script avisa se não couber), subtítulo de até ~30. Na exportação, acrescente `--topicos <pasta>\topicos.json`.
6. **Exportar**:
   ```
   .venv\Scripts\python.exe tools\finalizar.py <nome>_EDITADO.mp4 --preset reels [--topicos <pasta>\topicos.json]
   ```
   Vídeo já vertical → só ajusta para 1080x1920. Se o vídeo for horizontal: `--enquadrar rosto`
   (segue o rosto), `centro` ou `borrado` (vídeo inteiro sobre fundo desfocado).
   Resultado: `<nome>_REELS.mp4` 1080x1920, 30 fps, áudio −14 LUFS, legenda queimada.
7. **Conferir** — extraia quadros em ~1 s, meio e fim; olhe se a legenda está legível, fora do topo
   e da faixa inferior (descrição/botões), e se o rosto não ficou cortado.
8. **Post** — o **Codex** escreve `<pasta>\post.md` (`codex_tarefa.py --esforco low`, com a transcrição); o Claude lê uma vez:
   - Legenda do post: 1ª linha = gancho (aparece antes do "mais"), 2–4 linhas de valor, 1 pergunta
     para gerar comentário.
   - 5–10 hashtags relevantes (mistura de amplas e de nicho, ex.: #programação #sistemasoperacionais).
   - Sugestão de capa: o tempo do quadro mais expressivo + texto curto de capa (até 5 palavras).

## Entrega
Liste `_REELS.mp4`, `post.md` e a duração. Não apague bruto/intermediários sem confirmação.
