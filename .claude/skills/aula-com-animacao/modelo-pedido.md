# Pedido: aula com animação — <disciplina>, aula NN, <tema>

> Modelo de pedido estruturado (mesmo molde do `/aula-animada` e do `/reels-animado`: prioridades, restrições,
> duas passadas de validação e critério de "pronto quando"). Preencha em `<pasta da aula>\insercoes\pedido.md`.

## OBJETIVO
O que o aluno deve entender melhor por causa das animações (uma frase). Público: <curso, semestre>.

## FORMATO
Horizontal (16:9) / Vertical (9:16) / os dois — **perguntado ao professor antes de editar**.

## PRIORIDADES (em conflito, a de cima vence)
1. Correção técnica (a animação nunca contradiz a fala nem os slides).
2. Não esconder o que o aluno precisa ver (professor apontando o slide, código, demonstração).
3. Sincronia: cada elemento entra quando o professor fala dele.
4. Legível no celular: texto ≥ 40 px no palco da arte 1080×900.
5. Visual coerente com a aula: 2–3 cores com significado fixo + um destaque; cores do `estilo.json` dos slides
   quando fizer sentido.

## RESTRIÇÕES
- Momentos de 10 a 40 s, no máximo 1 a cada ~1,5 min, com ≥ 20 s de vídeo original entre eles.
- Palco da arte 1080×900: cabeçalho em y 0–160, conteúdo em y 190–880, margens ≥ 40 px.
- Vertical: interface do Instagram no topo (0–270) e na base (1440–1920); legenda na emenda (~1100–1210).
- Imagens só quando ajudam (`/codex-imagem`, sem texto e sem logotipos).
- Áudio original intacto.

## MOMENTOS
| id | tempo (EDITADO) | o que o professor fala | o que o painel mostra (e em que palavra cada parte entra) |
|---|---|---|---|
| m01 | 0:44–1:21 | … | … |

## TRECHOS EVITADOS (e por quê)
Ex.: 0:05–0:31: o professor aponta as fotos do slide ("nesse que tá desmontado").

## CHECAGEM DE CONTEÚDO
Afirmações dos painéis, com a fonte (slides, livro, documentação). Erros na fala → aviso ao professor.

## PRONTO QUANDO
Momentos aprovados; crítico visual e de conteúdo sem nada acima de MENOR (≤ 2 rodadas cada); `console.txt` vazio;
vídeo(s) final(is) com legenda, áudio padronizado e capítulos; transições conferidas.
