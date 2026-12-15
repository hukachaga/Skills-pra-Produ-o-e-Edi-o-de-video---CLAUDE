---
name: producao-de-conteudo
description: Porta de entrada única para produzir qualquer conteúdo de vídeo ou animação do professor — aula para o EaD/Moodle/YouTube ou Reels para Instagram/TikTok/Shorts. Pergunta o tipo de conteúdo, o formato (horizontal/vertical) e o que o professor tem (gravação, slides, só o tema), escolhe a skill especializada certa e divide o trabalho entre o Claude e o Codex para economizar a cota das duas assinaturas. Use quando o professor pedir "produção de conteúdo", "quero fazer um vídeo/aula/Reels", "edita esse vídeo" sem dizer qual skill, ou quando não estiver claro qual skill usar.
---

# Produção de conteúdo (entrada única)

Esta skill só escolhe o caminho e aplica a divisão de trabalho. O passo a passo de cada tipo está na skill
especializada, que você abre (Read) e segue depois de escolher.

## 1. Perguntar (um único AskUserQuestion, pulando o que o professor já disse)
1. **Para onde?** Aula (EaD/Moodle/YouTube/portal) · Instagram (Reels/TikTok/Shorts) · os dois.
2. **O que você tem?** Gravação de aula (OBS/câmera) · gravação no celular · slides (PPTX/PDF) · só o tema/ideia.
3. **Formato do vídeo:** horizontal (16:9) · vertical (9:16) · os dois. (Pule se for só animação HTML.)
4. **Extras** (múltipla escolha): animações ao lado do rosto · ocultar dados pessoais da tela · legenda queimada ·
   material de publicação/post.

Peça também o caminho do arquivo (vídeo/slides) ou o tema, se ainda não vieram.

## 2. Escolher a skill e abrir o SKILL.md dela
| Tem… | Quer… | Abra e siga |
|---|---|---|
| gravação de aula | só editar (cortes, legenda, capítulos) | `.claude\skills\aula-16x9\SKILL.md` |
| gravação de aula | com animações ao lado do rosto (horizontal e/ou vertical) | `.claude\skills\aula-com-animacao\SKILL.md` |
| gravação de aula | Reels a partir da aula | `aula-com-animacao` no formato vertical |
| slides | animação interativa em HTML para o aluno | `.claude\skills\aula-animada\SKILL.md` |
| gravação no celular | Reels | `.claude\skills\reels-9x16\SKILL.md` |
| só tema | Reels sem gravar (voz clonada) | `.claude\skills\reels-animado\SKILL.md` |
| gravação bruta | só tirar silêncios/erros | `.claude\skills\jump-cutter\SKILL.md` |
| — | só uma imagem/capa/ícone | `.claude\skills\codex-imagem\SKILL.md` |

"Os dois" (aula + Instagram): faça a versão de aula primeiro e reaproveite cortes, momentos e animações no vertical.
Dados pessoais na tela: qualquer caminho com gravação de tela passa antes pela seção "1b" da `aula-com-animacao`.

## 3. Dividir o trabalho com o Codex (sempre)
Leia `divisao-claude-codex.md` (nesta pasta) e aplique a tabela "Quem faz o quê" a todas as etapas da skill
escolhida. Em resumo: **Claude** conversa, decide (formato, roteiro, momentos, cortes) e faz a conferência final;
**Codex** escreve o código das animações, os textos, a checagem de fatos, as imagens e as duas críticas; os
**scripts** fazem o vídeo. Onde a skill especializada disser "subagente", "crítico", "WebSearch" ou mandar escrever
animação/texto longo, use o Codex como descrito ali.

## 4. Fechar
Entregue como a skill especializada manda e diga, numa linha, o que ficou com o Codex (ex.: "animações, críticas e
publicacao.md feitas pelo Codex").
