# Divisão de trabalho: Claude × Codex

Objetivo: o professor usa as duas assinaturas (Claude e ChatGPT) sem esgotar nenhuma. **O Claude decide, conversa,
corta e confere; o Codex produz o volume** (texto longo, código de animação, imagens, críticas). Os scripts
(`tools\`) fazem o trabalho pesado de vídeo e não gastam cota de nenhum dos dois.

Testado em 23/11/2026 (Codex `gpt-6.2-sol`, via `tools\codex_tarefa.py`):

| Tarefa | Tempo no Codex | Resultado |
|---|---|---|
| Crítico visual (5 capturas) | 22 s | igual ao subagente Sonnet (achou os mesmos defeitos e outros de conteúdo) |
| `publicacao.md` a partir da transcrição | 53 s | bom, corrigiu os erros do Whisper sozinho |
| Animação de 2 momentos (motor de painéis), com autoconferência | ~8 min | boa na 1ª tentativa, sincronizada com a fala |
| Checagem de fato com busca na web | 13 s | certo, com a fonte oficial |
| Imagem (`codex_imagem.py`) | ~1 min | já em uso |

## Quem faz o quê

| Etapa | Quem | Como |
|---|---|---|
| Conversar, perguntar formato, aprovar roteiro/momentos | **Claude** | AskUserQuestion |
| Transcrever, cortar, renderizar, finalizar, ocultar dados | **scripts** (Claude só dispara e lê o resumo) | `tools\*.py` em segundo plano |
| Revisão semântica dos cortes (retomadas, "corta isso") | **Claude** | lê o `.cortes.md` (texto, barato) |
| Folhas de corte | **Claude**, só as junções duvidosas | abra 1 página; o resto, só se a forma de onda indicar problema |
| Roteiro de Reels, revisão de slides, checagem de fatos | **Codex** (rascunho com fontes) → Claude confere 2–3 pontos | `codex_tarefa.py` (tem busca na web) |
| Mapa de momentos-chave (`momentos.json`) | **Claude** | decisão didática; mostrar ao professor |
| Código das animações (`CONTEÚDO`/`CENAS`/`MOMENTOS`) | **Codex**, com autoconferência no `painel` | `codex_tarefa.py --ferramentas` |
| Crítico visual (passada 1) | **Codex** | `codex_tarefa.py --somente-leitura --imagem <capturas>` |
| Crítico de conteúdo (passada 2) | **Codex** | `codex_tarefa.py --somente-leitura` |
| Correções apontadas pelos críticos | **Codex** (mesma tarefa da animação, nova rodada) | Claude só repassa a lista |
| Imagens, ícones, capas | **Codex** | `codex_imagem.py` |
| `publicacao.md`, `post.md`, questões, descrição | **Codex** → Claude lê uma vez | `codex_tarefa.py --esforco low` |
| Conferência final (1–2 quadros do vídeo pronto, duração, áudio) | **Claude** | único olhar obrigatório do Claude |
| Narração com voz clonada | **scripts locais** | `narrar.py` (a amostra de voz NUNCA vai para o Codex) |

**Nunca vai para o Codex:** `projetos\_voz\` (a ferramenta recusa), vídeos ou quadros com dados pessoais ainda
não ocultados, credenciais. A privacidade (`ocultar_dados.py`) fica com o OCR local + Claude.

## Como chamar

```
.venv\Scripts\python.exe tools\codex_tarefa.py --tarefa <pedido.md> --pasta <onde ele pode escrever> [--saida resposta.md]
      [--imagem a.png b.png] [--somente-leitura] [--ferramentas] [--esforco low|medium|high]
```
- `--ferramentas`: deixa o Codex rodar Python do `.venv`, Playwright e FFmpeg (precisa para a animação se conferir).
- `--somente-leitura`: críticos e perguntas (não escreve nada).
- Esforço: `low` para texto simples, `medium` (padrão) para animação e crítica, `high` só se falhar em `medium`.
- Rode em **segundo plano** (`run_in_background`) e siga com outra etapa; leia só a resposta final (`--saida`).
- Tarefas independentes podem rodar ao mesmo tempo (ex.: animação + `publicacao.md` + imagem).
- Se o Codex falhar duas vezes na mesma tarefa: o Claude faz (crítico → subagente Sonnet; código → Claude).

## Modelos de pedido (copie, preencha e salve como `.md` na pasta do projeto)

**Animação** (aula-com-animacao: `insercoes\`; reels-animado: `animacao\`; aula-animada: pasta da animação):
> Leia (só leitura) `<SKILL.md da skill>` — seções do motor/animação —, `.claude\skills\producao-de-conteudo\guia-design.md`
> e `<pedido.md>`. Siga o "Bloco para o pedido de animação" do guia. Edite SÓ o bloco CONTEÚDO de
> `<index.html>`, mantendo MOTOR e INICIALIZAÇÃO. `<o que cada momento/cena deve mostrar e em que palavra>`.
> Depois rode `<comando painel>` a partir da raiz do estúdio, abra as capturas e corrija (no máximo 2 rodadas);
> `capturas\console.txt` precisa ficar vazio. Responda com o resumo do que cada parte mostra e quando entra.

**Crítico visual:** use os avisos que a skill manda dar ao crítico (grade reduzida, estados intermediários,
zonas de conferência…), mande-o ler as seções 7 (anti-padrões) e 8 (checklist de acabamento) do `guia-design.md`
e peça defeitos GRAVE/MÉDIO/MENOR com imagem, posição e correção; "não crie nem altere
arquivos". Anexe a grade + 3–6 quadros individuais com `--imagem`.

**Crítico de conteúdo:** passe os caminhos do roteiro/`momentos.json`, da transcrição (`.srt`) e dos slides; peça erros
técnicos, contradições com a fala e exageros, e erros da FALA como aviso ao professor.

**Texto (`publicacao.md`, `post.md`, roteiro):** caminho da transcrição/roteiro + o formato exigido pela skill +
"a transcrição tem erros do reconhecimento de voz; não invente o que não foi dito".

## Economia do lado do Claude (vale sempre)
- Não abrir imagens que o Codex já criticou; abrir no máximo 1–2 quadros para confirmar o veredito.
- Grades de captura em vez de quadros soltos; não reabrir imagens já vistas.
- Ler resumos e o fim das saídas (`tail`), não arquivos inteiros; transcrição completa só na revisão de cortes.
- Uma conversa nova por vídeo/aula (o histórico longo encarece cada mensagem).
