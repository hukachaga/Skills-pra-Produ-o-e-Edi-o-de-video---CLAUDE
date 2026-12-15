# Pedido de animação — <título>

> Modelo de pedido estruturado, adaptado do "molde" usado no repositório *uno-com-escada* (ViktorKav),
> que por sua vez vem do *Abyssal Garden* (Noniv). Preencha um por animação, em
> `animacoes/<slug>/pedido.md`, e mostre ao professor antes de construir.

## OBJETIVO
O que o aluno deve entender ao final (1 frase, ligada a um objetivo de aprendizagem da aula).

## PRIORIDADES (em ordem; em conflito, a de cima vence)
1. Correção técnica do conteúdo.
2. Clareza didática (uma ideia por etapa, causa → efeito visível).
3. Qualidade visual, coerente com a identidade da apresentação (`fonte/estilo.json`).
4. Funcionar bem no celular (retrato) e no notebook (paisagem).
5. Tamanho do arquivo.

## RESTRIÇÕES
- Um único `index.html`, que funciona offline. Nada de CDN, de bibliotecas nem de fontes externas.
- SVG + CSS + JavaScript puro. Partir do motor da referência (`referencia/von-neumann.html`).
- Imagens só se forem essenciais: geradas pelo `/codex-imagem` e embutidas em base64. Logos oficiais, nunca geradas por IA.
- Textos curtos na tela; a explicação fica na legenda e na narração.
- Sem dados pessoais de alunos.

## ALVO
Navegadores atuais (Chrome, Edge, Safari) em notebook de 1280×720 e celular de 390×844. 6 a 18 etapas, de 2 a 4 min com narração.

## CENA E ELEMENTOS
Componentes do diagrama, a posição deles no layout de **paisagem** e no de **retrato**, e as cores.

## ETAPAS (roteiro)
| # | Legenda / narração (1–2 frases) | O que se move/aparece |
|---|---|---|
| 1 | … | … |

## INTERAÇÃO
Ficha ao tocar em cada componente (texto de 1–2 frases), play/pausa, ←/→, barra de etapas.

## VERIFICAÇÃO
1. **Crítico visual:** um subagente novo a cada rodada, que **só vê as capturas** (`capturas/painel_*.png` e as individuais), nunca o código. Classifica os defeitos em grave, médio ou menor. Repetir até não sobrar nada acima de "menor", com no máximo 3 rodadas.
2. **Crítico de conteúdo:** um subagente que lê as legendas e a ficha de cada componente e confere a correção técnica (com fontes externas, se precisar).
3. **Técnica:** `capturas/console.txt` vazio (sem erros de JS); funciona com `?etapa=N`.
4. **Narração:** cada fala transcrita pelo Whisper bate com o texto, incluindo números e siglas.

## PRONTO QUANDO
As quatro verificações passarem e o professor aprovar a animação ouvindo a narração.
