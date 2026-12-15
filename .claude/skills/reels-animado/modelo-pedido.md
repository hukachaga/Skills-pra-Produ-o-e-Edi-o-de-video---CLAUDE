# Pedido de Reels animado: <tema>

> Modelo de pedido estruturado (mesmo molde do `/aula-animada`: prioridades, restrições, crítico visual que só vê
> capturas e critério de "pronto quando"). Preencha em `projetos\reels\AAAA-MM-DD-<tema>\pedido.md` e mostre ao
> professor ANTES de gerar a narração.

## OBJETIVO
O que quem assiste deve entender em menos de 1 minuto (uma frase, uma ideia só).

## PRIORIDADES (em conflito, a de cima vence)
1. Correção técnica.
2. Gancho nos 3 primeiros segundos (pergunta, dado surpreendente ou contraste, já visível no 1º quadro).
3. Uma ideia só, ritmo rápido (uma cena a cada 4–9 s).
4. Legível no celular, dentro da área segura do Instagram.
5. Visual coerente: fundo, 2–3 cores com significado fixo (ex.: CPU laranja, GPU ciano) e um destaque (amarelo da legenda).
6. Acabamento de estúdio (`producao-de-conteudo\guia-design.md`): um foco por instante, alinhamento à esquerda quando
   houver lista/código, movimento que explica, sem anti-padrões "cara de IA".

## RESTRIÇÕES
- 1080×1920, 30 fps, **30 a 60 s** no total (narração a 1,15x).
- Topo 0–270 px e base 1440–1920 px sem nada importante (interface do Instagram).
- Faixa 1250–1400 px reservada à legenda dinâmica. Conteúdo da animação entre 290 e 1230 px.
- Texto na tela: no mínimo 40 px (≈14 px no celular); títulos de 66 a 120 px; até ~14 caracteres por linha a 100 px.
- Imagens só quando ajudam: `/codex-imagem`, sem texto, sem marcas nem logotipos (logos oficiais nunca são gerados).
- Narração com a voz clonada do professor; aviso "voz sintetizada por IA" na cena final.
- Sem dados pessoais de alunos.

## CENAS (roteiro)
| # | Fala (narração, números em algarismos) | O que aparece / se move (e em que palavra) | Entrada |
|---|---|---|---|
| c01 | Gancho (≤ 3–5 s) | Pergunta/afirmação grande, visível já no 1º quadro | — |
| c02 | … | … (efeitos: contar, revelarFala, tracar, codigo/focar…) | funde |
| cNN | Fecho de 1 frase + CTA curto ("Segue pra mais…") | Resumo visual + botão de CTA + aviso de voz por IA | funde |

## CHECAGEM DE FATOS
Cada número, data, nome e afirmação, com a fonte (WebSearch quando houver dúvida) e as ressalvas que mudam a frase
(ex.: "núcleo CUDA" não é um núcleo completo como o de CPU → dizer "núcleos CUDA").

## PRONTO QUANDO
Crítico visual sem defeito acima de "menor" (no máximo 2 rodadas), Whisper confere todas as falas, duração ≤ 60 s,
`<tema>_REELS.mp4` 1080×1920 a −14 LUFS, `capa.png` e `post.md` prontos.
