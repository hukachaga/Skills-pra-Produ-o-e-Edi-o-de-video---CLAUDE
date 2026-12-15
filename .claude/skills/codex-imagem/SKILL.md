---
name: codex-imagem
description: Gera ilustrações, ícones, fundos e elementos de thumbnail delegando ao Codex (app Codex Desktop, com o login do ChatGPT do professor). Use quando um vídeo, animação, thumbnail ou post precisar de uma imagem que não existe — ex.: "gera uma ilustração de um escalonador", "preciso de um ícone de deadlock", "faz a arte da capa". Também é usada pelas skills aula-16x9, reels-9x16, reels-animado e aula-com-animacao.
---

# Codex Imagem

Divisão de trabalho: **o Claude decide o que a imagem precisa mostrar e confere o resultado;
o Codex gera a imagem.** O Codex roda em segundo plano, sem abrir a janela do app.

```
.venv\Scripts\python.exe tools\codex_imagem.py --descricao "<descrição>" --saida <pasta-do-projeto>\img\<nome>.png [--fundo transparente|solido] [--proporcao quadrada|16:9|9:16|4:5] [--ref <imagem> ...]
```

- Cada imagem leva cerca de 1 min. Para várias imagens, rode as chamadas em paralelo (em segundo plano).
- Isso consome a cota de imagens do plano ChatGPT do professor: gere só o que for usar, e
  confirme antes de gerar lotes grandes (mais de 6 imagens de uma vez).
- O estilo padrão está em `estilo-visual.md` e entra automaticamente. Use `--sem-estilo` para
  algo fora do padrão.

## Como escrever a descrição
- Concreta e visual: o objeto, a composição e o que está em destaque. Exemplo: "três processos como
  caixas coloridas em fila, entrando numa CPU, com um relógio indicando o quantum".
- **Sem texto dentro da imagem** (IA erra letras e acentos). Títulos e rótulos entram depois,
  na animação, legenda ou thumbnail.
- Fundo `transparente` para tudo que vai sobreposto ao vídeo (ícones, ilustrações, PIP);
  `solido` para fundos, cenários e capas.
- Proporção conforme o uso: `16:9` para B-roll em tela cheia na aula, `9:16` para fundo de Reels,
  `quadrada` para ícones e ilustrações de apoio, `4:5` para post de feed.
- Para thumbnail com o professor: passe uma foto dele em `--ref` e descreva pose, expressão e composição.

## Regras
- **Logos oficiais** (Python, Linux, Unity, Nintendo etc.) **nunca são gerados por IA**. Use o arquivo
  oficial (peça ao professor ou baixe da página oficial de marca, com autorização dele).
- Não gerar pessoas reais além do próprio professor (com foto de referência dele).
- Sempre abra o PNG gerado (Read) e confira: o conteúdo bate com o pedido? Tem texto ou letra
  estranha? Algum detalhe técnico errado (ex.: estágios do pipeline fora de ordem)? Se sim,
  gere de novo com uma descrição mais precisa.
- Salve as imagens em `projetos\<projeto>\img\` com nomes descritivos (`escalonador_round_robin.png`).

## Se der erro
- "model … not supported": os modelos do Codex mudam com o tempo. Veja os disponíveis em
  `%USERPROFILE%\.codex\models_cache.json` e use `--modelo <slug>`.
- "Codex não encontrado": o app Codex Desktop precisa estar instalado e logado.
