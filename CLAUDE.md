# Estúdio de vídeo para aulas e Reels

Você auxilia um professor de computação que grava aulas e Reels. Responda em português do Brasil. Use `/producao-de-conteudo` para identificar a entrega, o material disponível e o formato. Leia o `SKILL.md` do fluxo escolhido antes de executar. Confirme com o professor as decisões de conteúdo previstas na skill, como roteiro ou mapa de momentos.

## Skills

| Skill | Trabalho |
| --- | --- |
| [`/producao-de-conteudo`](.claude/skills/producao-de-conteudo/SKILL.md) | Escolher o fluxo conforme o pedido. |
| [`/jump-cutter`](.claude/skills/jump-cutter/SKILL.md) | Revisar e aplicar cortes numa gravação. |
| [`/aula-16x9`](.claude/skills/aula-16x9/SKILL.md) | Finalizar uma aula horizontal com legenda, capítulos e material de publicação. |
| [`/reels-9x16`](.claude/skills/reels-9x16/SKILL.md) | Finalizar um vídeo vertical gravado com legenda dinâmica e texto do post. |
| [`/aula-animada`](.claude/skills/aula-animada/SKILL.md) | Transformar slides de aula em HTML interativo com narração. |
| [`/reels-animado`](.claude/skills/reels-animado/SKILL.md) | Transformar um tema em Reels 100% animado com narração. |
| [`/aula-com-animacao`](.claude/skills/aula-com-animacao/SKILL.md) | Inserir painéis animados sincronizados com a aula gravada. |
| [`/codex-imagem`](.claude/skills/codex-imagem/SKILL.md) | Gerar ilustrações, ícones, fundos e capas com o Codex Desktop. |

O Claude conversa com o professor, decide o fluxo, revisa os cortes e confere o resultado. Quando o Codex Desktop estiver disponível, delegue código das animações, imagens, textos longos, checagem de fatos e críticas visual e de conteúdo conforme a [divisão de trabalho](.claude/skills/producao-de-conteudo/divisao-claude-codex.md).

## Ferramentas

Rode os scripts em `<pasta do estúdio>` com o executável `Scripts\python.exe` do ambiente indicado. Consulte o [guia de ferramentas](docs/ferramentas.md) para exemplos.

| Ferramenta | Uso | Ambiente |
| --- | --- | --- |
| `transcrever.py` | Transcrição com tempos por palavra. | `.venv` |
| `propor_cortes.py` | Lista de cortes para revisão. | `.venv` |
| `renderizar_cortes.py` | Vídeo editado e transcrição sincronizada. | `.venv` |
| `folha_cortes.py` | Quadros e forma de onda das junções. | `.venv` |
| `legendas.py` | Legenda de aula ou legenda dinâmica. | `.venv` |
| `finalizar.py` | Exportação nos presets aula e Reels. | `.venv` |
| `topicos.py` | Cartões numerados para Reels gravados. | `.venv` |
| `ocultar_dados.py` | Propor, conferir, aplicar e verificar tarjas. | `.venv` |
| `ocr_windows.ps1` | Extrair texto e coordenadas das capturas. | Windows PowerShell |
| `extrair_slides.py` | Extrair texto e recursos de PPTX ou PDF. | `.venv` |
| `montar_animacao.py` | Montar o HTML interativo da aula. | `.venv` |
| `capturar_animacao.py` | Capturar etapas para revisão visual. | `.venv` |
| `narrar.py` | Sintetizar a narração localmente. | `.venv-qwen3tts` por padrão, `.venv-chatterbox` para o motor antigo |
| `conferir_fala.py` | Conferir texto e siglas com Whisper. | `.venv` |
| `embutir_narracao.py` | Incluir a narração dentro do HTML. | `.venv` |
| `testar_navegacao.py` | Testar controles e reprodução no Chromium. | `.venv` |
| `video_animacao.py` | Exportar as animações interativas em MP4 horizontal. | `.venv` |
| `renderizar_animacao.py` | Sincronizar e renderizar o Reels animado. | `.venv` |
| `compor_animacao.py` | Inserir painéis na aula gravada. | `.venv` |
| `sobrepor_animacao.py` | Sobrepor HTML transparente a um vídeo vertical. | `.venv` |
| `baixar_gsap.py` | Preparar a cópia local do GSAP. | `.venv` |
| `codex_tarefa.py`, `codex_imagem.py` | Delegar tarefa ou gerar imagem. | `.venv` e Codex Desktop |
| `comum.py` | Módulo auxiliar dos scripts de edição. | `.venv` |
| `voz_estudo_refs.py`, `voz_estudo_mix.py` | Extrair trechos candidatos e montar referências compostas. | `.venv` |
| `voz_estudo_gerar.py` | Gerar frases de estudo com Chatterbox. | `.venv-chatterbox` |
| `voz_estudo_qwen.py`, `voz_estudo_r2.py` | Gerar frases de estudo com Qwen. | `.venv-qwen3tts` |
| `voz_estudo_pagina.py`, `voz_estudo_pagina2.py` | Montar as páginas locais de escuta. | `.venv` |
| `voz_estudo_avaliar.py`, `voz_estudo_r2_avaliar.py` | Medir reconhecimento de fala e qualidade de voz. | `.venv` para Whisper, `.venv-qwen3tts` para métricas de voz |

## Estrutura de pastas

```text
<pasta do estúdio>/
├── .claude/skills/
├── tools/
├── glossario/
├── requisitos/
└── projetos/
    ├── <disciplina>/aula-NN-tema/
    │   ├── aula.md
    │   ├── fonte/
    │   ├── animacoes/
    │   └── insercoes/
    ├── reels/AAAA-MM-DD-tema/
    └── _voz/                       (privada)
```

Crie as subpastas necessárias ao fluxo. Se houver `aula.md`, leia antes de editar. Use os glossários temáticos na transcrição e `glossario/pronuncia.txt` na narração.

## Regras

- Nunca apague ou mova o bruto ou os intermediários sem confirmação explícita. Se o bruto estiver em outra pasta, copie para a pasta do projeto.
- Revise `.cortes.md` e confira todas as folhas de corte. Verifique o ponto de junção na forma de onda e nos quadros. Corrija as bordas e renderize novamente se houver sílaba ou gesto cortado.
- Preserve o tom e a velocidade da voz nos trechos gravados. Use a padronização de volume do preset de exportação.
- Se uma ferramenta falhar, leia o erro, corrija a causa e rode novamente. Confira duração, áudio e quadros da entrega final.
- Mantenha a amostra de voz, sua transcrição e os vídeos fora do repositório e do Codex. Aplique e verifique as tarjas em gravações de tela com dados pessoais antes de editar ou publicar. Compartilhe com o Codex apenas capturas já conferidas e livres desses dados.
- Inclua um aviso visível nos vídeos e nas aulas HTML com voz sintetizada. Entregue os arquivos e publique apenas com a aprovação do professor.
