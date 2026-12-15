# Skills pra Produção e Edição de vídeo — CLAUDE

Um estúdio de vídeo para professores, operado pelo Claude Code com skills. A partir de uma gravação, de slides ou de um tema, você pode produzir aulas 16:9, Reels 9:16, aulas interativas em HTML, Reels 100% animados e aulas gravadas com painéis animados ao lado do rosto.

Abra o Claude Code em `<pasta do estúdio>` e comece com `/producao-de-conteudo`. Informe o que você já tem, o que quer entregar e o formato. A skill encaminha o pedido para o fluxo adequado.

## As oito skills

| Skill | Quando usar | O que entrega |
| --- | --- | --- |
| [`/producao-de-conteudo`](.claude/skills/producao-de-conteudo/SKILL.md) | Para iniciar uma produção, especialmente se o formato ou o fluxo ainda estiver em aberto. | Escolha da skill e encaminhamento conforme o material, o formato e os extras solicitados. |
| [`/jump-cutter`](.claude/skills/jump-cutter/SKILL.md) | Para limpar uma gravação de câmera, tela com webcam ou slides com voz. | Vídeo editado, transcrição sincronizada, SRT e folhas para conferir cortes de silêncios, hesitações e retomadas. |
| [`/aula-16x9`](.claude/skills/aula-16x9/SKILL.md) | Para finalizar uma videoaula horizontal a partir do bruto. | MP4 em 1920×1080 com áudio padronizado, legenda separada ou queimada, capítulos e material de publicação com resumo e questões. |
| [`/reels-9x16`](.claude/skills/reels-9x16/SKILL.md) | Para transformar uma gravação própria em vídeo vertical curto. | MP4 em 1080×1920 com cortes enxutos, gancho, legenda dinâmica e áudio padronizado, mais texto do post com hashtags. |
| [`/aula-animada`](.claude/skills/aula-animada/SKILL.md) | Para ensinar, por etapas, conceitos de uma apresentação PPTX ou PDF. | HTML interativo em arquivo único que funciona offline e no celular, com conteúdo revisado e narração na voz sintetizada do professor. |
| [`/reels-animado`](.claude/skills/reels-animado/SKILL.md) | Para explicar um tema em vídeo curto sem gravar. | Roteiro com checagem de fatos, MP4 vertical 100% animado com narração sintetizada e legenda dinâmica, capa e texto do post. |
| [`/aula-com-animacao`](.claude/skills/aula-com-animacao/SKILL.md) | Para combinar uma aula gravada com slides, tema ou roteiro e explicar momentos-chave com painéis. | Mapa de momentos para aprovação, painéis alinhados à fala original, vídeo horizontal e/ou vertical, legenda e material de publicação. |
| [`/codex-imagem`](.claude/skills/codex-imagem/SKILL.md) | Quando uma aula, um vídeo ou um post precisa de uma ilustração, ícone, fundo ou capa. | PNG gerado pelo Codex Desktop, com transparência conferida quando solicitada. |

## Fluxo de produção

```mermaid
flowchart LR
    P["/producao-de-conteudo"] --> G["Gravação"]
    G --> J["jump-cutter"]
    J --> A["aula-16x9"]
    J --> R["reels-9x16"]
    P --> S["Slides"]
    S --> H["aula-animada"]
    P --> T["Tema"]
    T --> V["reels-animado"]
    P --> M["Gravação + slides"]
    M --> C["aula-com-animacao"]
```

Na aula com painéis, o `jump-cutter` também entra antes do mapa de momentos. Os painéis seguem os tempos do vídeo editado.

## Claude × Codex

O Claude conversa com o professor, define o formato, revisa os cortes, aprova com ele o roteiro e os momentos e confere a entrega. Com o Codex Desktop configurado, o Codex pode escrever o código das animações e os textos longos, gerar imagens, checar fatos e fazer as revisões visual e de conteúdo. Os scripts locais transcrevem, aplicam tarjas, cortam, sintetizam a voz, renderizam e exportam. [Divisão de trabalho](.claude/skills/producao-de-conteudo/divisao-claude-codex.md)

## Requisitos e instalação

- Windows e GPU NVIDIA com driver compatível com CUDA. O estúdio foi testado com uma RTX 3060 de 12 GB.
- FFmpeg e FFprobe disponíveis no `PATH`. Use uma distribuição do FFmpeg com suporte a NVENC para os fluxos de renderização acelerada.
- Python 3.12 e Claude Code.
- App Codex Desktop instalado e com sessão iniciada, opcional para delegar tarefas e gerar imagens.

No PowerShell, em `<pasta do estúdio>`, instale o ambiente principal para edição, transcrição e renderização:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requisitos\principal.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe tools\baixar_gsap.py
```

O download do GSAP prepara a cópia local usada pelos motores de vídeo. Para extrair slides em PDF, instale também `PyMuPDF` no ambiente principal.

Para o Qwen3-TTS, motor padrão da narração, instale o PyTorch com CUDA 12.4 antes dos demais pacotes. A última linha garante a versão CUDA caso uma dependência (o `speechbrain`) tenha trocado o PyTorch pela versão CPU.

```powershell
py -3.12 -m venv .venv-qwen3tts
.\.venv-qwen3tts\Scripts\python.exe -m pip install torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cu124
.\.venv-qwen3tts\Scripts\python.exe -m pip install -r requisitos\qwen3tts.txt
.\.venv-qwen3tts\Scripts\python.exe -m pip install --force-reinstall --no-deps torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cu124
```

Na primeira narração, o modelo `Qwen/Qwen3-TTS-12Hz-1.7B-Base` (~4,3 GB) é baixado do Hugging Face; na primeira transcrição, o Whisper `large-v3-turbo` (~1,6 GB).

Para comparar com o motor antigo, monte também o ambiente opcional do Chatterbox:

```powershell
py -3.12 -m venv .venv-chatterbox
.\.venv-chatterbox\Scripts\python.exe -m pip install -r requisitos\chatterbox.txt
```

## Pastas de trabalho

```text
<pasta do estúdio>/
├── .claude/skills/
├── tools/
├── glossario/
├── requisitos/
└── projetos/
    ├── <disciplina>/aula-NN-tema/
    ├── reels/AAAA-MM-DD-tema/
    └── _voz/                       (privada)
```

Mantenha a gravação, os slides e as entregas na pasta da aula ou do Reels. Os glossários por assunto orientam a transcrição pelo Whisper. `glossario/pronuncia.txt` orienta a voz sintetizada.

## Privacidade

- Mantenha a amostra de voz, sua transcrição e os vídeos no computador. Nunca os inclua no repositório ou em tarefas do Codex.
- Antes de editar ou publicar uma gravação de tela, use `ocultar_dados.py` para aplicar tarjas sólidas. Confira as capturas e verifique o vídeo tarjado. Para a revisão pelo Codex, use apenas capturas conferidas e sem dados pessoais.
- Nos vídeos e nas aulas HTML que usam voz sintetizada, inclua um aviso visível. Exemplo de texto para o aviso — “Narração com voz sintetizada por IA a partir da voz do professor”.

## Guias

- [Ferramentas e exemplos de comando](docs/ferramentas.md)
- [Voz clonada e testes de escuta](docs/voz-clonada.md)
- [Motores de animação e design didático](docs/motores-de-animacao.md)
