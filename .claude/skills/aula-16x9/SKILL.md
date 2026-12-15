---
name: aula-16x9
description: Produz uma videoaula 16:9 completa a partir da gravação bruta — cortes limpos, legenda (SRT separada ou queimada), áudio padronizado, capítulos e material de publicação (título, descrição com capítulos, resumo e questões de revisão para os alunos). Use quando o professor pedir para editar/finalizar uma aula, videoaula ou vídeo horizontal para YouTube, Moodle, Classroom ou Drive.
---

# Aula 16:9

Disciplinas do professor: Programação, Arquitetura de Computadores, Sistemas Operacionais,
IA Aplicada (entre outras). Público: alunos de graduação/técnico. Idioma: português do Brasil.

Ferramentas: `.venv\Scripts\python.exe tools\<script>.py` a partir de `<pasta do estúdio>`.

## Entrada esperada
`/aula-16x9 <vídeo> [disciplina] [tema da aula] [queimar legenda? sim/não]`

## Etapas
> **Divisão Claude × Codex (economia de cota):** siga `.claude\skills\producao-de-conteudo\divisao-claude-codex.md`.
> Código de animação, críticas, checagem de fatos, imagens e textos longos vão para o Codex
> (`tools\codex_tarefa.py`); o Claude decide, conversa com o professor e faz a conferência final.

1. **Cortes** — siga a skill `jump-cutter` por completo (modo normalmente `tela` ou `slides`;
   `fala` se for só o professor na câmera). Ritmo de aula: pausas naturais são bem-vindas;
   não deixe o corte tão seco quanto num Reels.
2. **Legenda** — com o vídeo `_EDITADO`:
   ```
   .venv\Scripts\python.exe tools\legendas.py <nome>_EDITADO.mp4 --estilo aula --correcoes <pasta>\correcoes.txt
   ```
   Leia o `.srt` gerado e corrija termos técnicos ainda errados (código, nomes de função, siglas).
   Se houver apresentação (.pptx) indicada no `aula.md`, extraia o texto dos slides (zip + XML) e use
   para conferir a grafia de termos e nomes.
3. **Capítulos** — a partir de `<nome>_EDITADO.txt` (e dos títulos dos slides, se houver), escreva `<pasta>\capitulos.txt`
   (`0:00 Introdução`, `2:35 Pipeline de 5 estágios`…). Regras do YouTube: primeiro em `0:00`,
   no mínimo 3 capítulos, cada um com 10 s ou mais. Títulos curtos e descritivos.
4. **Exportar**:
   ```
   .venv\Scripts\python.exe tools\finalizar.py <nome>_EDITADO.mp4 --preset aula --capitulos <pasta>\capitulos.txt [--queimar]
   ```
   Padrão: legenda **separada** (`.srt` ao lado do vídeo, melhor para acessibilidade e busca).
   `--queimar` só se o professor pedir (ex.: vídeo vai para o WhatsApp/Drive).
   Resultado: `<nome>_FINAL.mp4` 1920x1080, áudio −16 LUFS, capítulos embutidos.
5. **Conferir** — extraia 3–4 quadros do `_FINAL` (início, meio, fim) e olhe: enquadramento,
   legenda legível, nada cortado. Confirme duração e que há áudio.
6. **Material de publicação** — o **Codex** escreve `<pasta>\publicacao.md` (`codex_tarefa.py --esforco low`,
   passando a transcrição `_EDITADO.txt` e `capitulos.txt`); o Claude lê uma vez. Conteúdo:
   - 3 opções de título (uma direta, uma em forma de pergunta, uma com o "porquê").
   - Descrição: 2–3 frases do que o aluno vai aprender + lista de capítulos com tempos.
   - Resumo da aula em tópicos (para o aluno revisar).
   - 5 questões de revisão (mistura de conceitual e aplicada), com gabarito separado no fim.
   - Termos-chave citados (glossário rápido).

## Entrega
Liste os arquivos finais (`_FINAL.mp4`, `.srt`, `publicacao.md`) e a duração.
Não apague bruto/intermediários sem confirmação.
