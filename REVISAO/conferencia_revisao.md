# Conferência da revisão (alterações controladas do .docx × texto do livro)

Base: `alteracoes.json` (178 parágrafos), 817 cadeias de texto do livro, `revisao.aplicar` rodado agora:
**224 aplicadas**, 1 "já estava assim", 3 "já estava assim (só espaço duplo)", 5 "não encontrada" (233 diferenças).
(O resumo anterior falava em 225 / 7; a diferença é de contagem: o par. 707 tem um espaço duplo que agora cai em "só espaço".)

Método: diff (difflib) de `orig[i]` × `novos[i]` em todas as cadeias alteradas (229 operações, todas atribuíveis a uma troca
do relatório; as 5 extras são trocas de duas palavras/frases que o difflib parte em duas operações) e, para cada troca
aplicada, comparação de até 60 caracteres de cada lado entre o parágrafo do .docx e o lugar do livro.
Nenhuma troca corrompeu palavra, hífen ou pontuação; os casos fora de padrão estão abaixo.

## 1. Trocas aplicadas com problema

| # | Par. .docx | Fólio | Problema | Situação |
|---|---|---|---|---|
| 1 | 991 | 220 / 221 | A troca `equipes do hospital. Em` → `Hospital` do par. 991 não achou o lugar certo (no livro há quebra de parágrafo: `equipes do hospital.\nEm salas…`, fól. 220) e foi aplicada no trecho idêntico do par. 993 (`…Instituto de Computação e equipes do hospital. Em abril de 2024…`, fól. 221). A troca do par. 993 então saiu como "já estava assim". Resultado: fól. 221 correto, fól. 220 ficou com "hospital" minúsculo. | Corrigido em `ajustes_manuais.json` (item 1). |
| 2 | 326 | 71 | A exclusão da última frase do parágrafo ("Enquanto isso, a gestão também recuperou as instalações em uso no Valonguinho…") deixou um espaço antes da quebra: `após a entrega. \nEnquanto preparava`. | Corrigido em `ajustes_manuais.json` (item 4). |

Todas as demais 222 trocas conferem com o que o revisor marcou (mesmo parágrafo, mesmo ponto). Conferidos à parte, por não
serem só caixa alta: COVID19→Covid-19 (fól. 5), "muros: em 27 de maio" (28), "técnicos-administrativos" (53),
"inovação aberto" (97), "Arariboia" (131), "funcionamento; o modelo" (193), "dos 4º e 5º andares" (71),
"Nova Friburgo foi inaugurada" (83), "nela trabalham" (112), "Programa de Universalização em Línguas Estrangeiras - PULE" (115;
hífen simples, como o revisor digitou), "da Instituição" (116), "o governador do Rio de Janeiro em exercício" (156),
"Lula da Silva, que" (156), "filhos e filhas" (193).

Observação: no par. 785 o revisor trocou "As universidades" por "As Universidades" (plural, fól. 172). Foi aplicado como marcado;
vale o autor confirmar, porque nos demais casos a maiúscula foi usada só para a UFF.

## 2. Ajustes manuais propostos (`ajustes_manuais.json`)

Os quatro "antes" foram conferidos: cada um aparece uma única vez em `novos` e `revisao.aplicar_ajustes` aplica os quatro.

| Item | Par. | Fólio | Antes → depois | Motivo |
|---|---|---|---|---|
| 1 | 991 | 220 | `equipes do hospital.\nEm salas` → `equipes do Hospital.\nEm salas` | Ver problema 1 acima. |
| 2 | 187 | 39 | `onde a universidade mantém campi.\nEm Macaé` → `onde a Universidade…` | O livro quebra o parágrafo antes de "Em Macaé"; mesma redação. |
| 3 | 447 | 98 | `contribuição ambiental da universidade.` → `…da Instituição.` | No .docx o parágrafo termina com espaço; mesma redação. |
| 4 | 326 | 71 | `após a entrega. \nEnquanto preparava` → `após a entrega.\nEnquanto preparava` | Espaço que sobrou da frase apagada pelo revisor. |

Não entraram nos ajustes:

- **Par. 116** (fól. 24): o livro tem outra redação, mais curta: "Em junho de 2019, a administração abriu as contas à comunidade.
  A nota publicada em 12 de junho é, até hoje, o documento mais claro do que significava administrar a UFF naquele ano."
  Nenhum dos dois trechos alterados ("publicou na imprensa" → "divulgou à imprensa"; "pela universidade" → "pela Universidade")
  existe no livro. Nada a aplicar; ver divergências (seção 3).
- **Par. 180** (2ª troca, fól. 37): "condição para que a universidade pudesse responder…": o trecho **não existe no livro** (a frase
  está cortada; ver seção 3, item 1).
- **Par. 63, 311, 707** (espaço duplo): o livro já tem espaço simples ("Milani 2018-2019", fól. 16; "INVESTIDOS PELA PREFEITURA DE
  NITERÓI NO RESTAURO", fól. 67; "recebeu o presidente", fól. 156). Nada a fazer.

## 3. Divergências de conteúdo para decisão do autor (não aplicadas)

Diferenças reais entre o .docx e o livro **que o revisor não marcou como alteração controlada**:

1. **Par. 180, fól. 37: frase cortada no livro (grave).** O livro termina o parágrafo em "…manutenção de projetos e processos
   licitatórios prontos, condição para que" e passa direto para "A destinação desses recursos…". Está assim em `dados/linhas.jsonl`
   e em `textos/01_gestao-governanca.md`.
   .docx (já com a revisão): "…licitatórios prontos, condição para que a Universidade pudesse responder às oportunidades no momento em que surgiam."
   Se o autor aprovar, o ajuste é `"antes": "licitatórios prontos, condição para que\nA destinação"` →
   `"depois": "licitatórios prontos, condição para que a Universidade pudesse responder às oportunidades no momento em que surgiam.\nA destinação"`
   (o "antes" é único em `novos`).
2. **Par. 28, fól. 9: instituição de Marco Lucchesi.** Livro: "…professor titular da Faculdade de Letras da **UFF**."
   .docx: "…professor titular da Faculdade de Letras da **UFRJ**."
3. **Par. 183, fól. 37: pontuação.** Livro: "…mede corretamente o esforço que foi necessário para obtê-lo ano após ano" (sem vírgula e
   **sem ponto final**). .docx: "…para obtê-lo, ano após ano."
4. **Par. 106, fól. 21: livro mais curto.** O livro omite dois trechos do .docx:
   - depois de "…menos da metade do custeio de que necessitava": o .docx continua ", com um orçamento de capital radicalmente reduzido a
     uma pequena fração do que fora uma década antes." (o livro fecha a frase em "necessitava.");
   - depois de "tomadas sob pressão,": o .docx tem "muitas vezes sem margem para erro, sobre passivos orçamentários-financeiros,
     contratos, captação de recursos, parcerias e relação com fornecedores," antes de "sempre com construção coletiva…".
   (As trocas do revisor neste parágrafo, "a Universidade precisou", entraram normalmente.)
5. **Par. 116, fól. 24: livro mais curto e com outra redação** (texto na seção 2). .docx revisado: "Em junho de 2019, a administração abriu
   as contas à comunidade, realizou apresentações no Conselho Universitário, divulgou à imprensa, realizou dezenas de agendas de
   apresentação para dentro e fora da UFF. A nota publicada em 12 de junho é, até hoje, o documento mais transparente já produzido pela
   Universidade sobre sua própria situação financeira, e o retrato que ela desenha explica tudo o que veio depois."
   Livro: "…abriu as contas à comunidade. A nota publicada em 12 de junho é, até hoje, o documento mais claro do que significava
   administrar a UFF naquele ano."

Diferenças menores de redação nos destaques numéricos (provavelmente decisão de diagramação; listadas para o autor confirmar):

- Par. 112 e 113, fól. 23: livro "R$ 29,58 bi" e "R$ 5,84 bi"; .docx "R$ 29,58 bilhões" e "R$ 5,84 bilhões".

### Só formatação/diagramação (ignorar)

Os outros 23 parágrafos são destaques "número · legenda" que o livro compõe em dois blocos (número + legenda em caixa alta) ou títulos
de cargo em caixa alta, com o mesmo texto: 86, 144, 242, 472, 473, 485, 486, 503, 505, 526, 547, 574, 793, 794, 804, 853, 858, 881,
882, 892, 982, 1023, 1052. (No 892, fól. 191, o livro tem um espaço de largura zero U+200B entre os dois destaques; não aparece na impressão.)

Um problema de diagramação apareceu nessa conferência: no **par. 473 (fól. 104)** a data "31/03/2025" foi partida entre o número
e a legenda: número "31", legenda "/03/2025 · ADESÃO À AGENDA AMBIENTAL…". Convém conferir na prova.

## 4. Outras observações

- **Itálicos do revisor não entraram no livro.** Além das 454 marcas de texto (`w:ins`/`w:del`), o .docx tem **67 alterações de
  formatação** (`w:rPrChange`), todas do mesmo revisor e todas para pôr em itálico palavras estrangeiras: *campus/campi* (a maioria),
  *startups*, *rooftop*, *facilities*, *face shields*. O extrator e `revisao.py` tratam só texto, então nenhuma delas foi aplicada.
  O gerador não tem itálico no texto corrido (as linhas do livro usam só Libre Franklin sem itálico). O autor decide se quer o itálico.
  O revisor também não marcou todas as ocorrências: 21 "campus" e 4 "campi" do .docx continuam sem itálico (parte delas em nomes
  próprios, como "Campus Retiro").
- **Tabelas:** o .docx tem 2 tabelas (indicadores de 2019; apps UFF Mobile/Carteirinha/HuapFone), **sem alterações controladas**.
- Nenhum parágrafo com `w:ins`/`w:del` ficou fora de `alteracoes.json`. Não há marca de parágrafo inserida ou apagada (junção ou
  divisão de parágrafo), nem `moveFrom`/`moveTo`, nem alteração de tabela ou de propriedade de parágrafo.
- Cabeçalho, notas de rodapé e notas de fim: sem alterações.
- **Comentários:** o .docx não tem `word/comments.xml` (nenhum comentário do revisor). Há `word/people.xml`, que só registra o autor das revisões.
- Consistência depois da revisão: "Losekann" e "Di Sabbato" aparecem uma vez cada (fól. 16); "covid" minúsculo não ocorre mais no
  texto corrido (sobram "COVID-19" em títulos e destaques em caixa alta e o nome "psiCOVIDa").
- `gerar_designcraft.py` (l. 678–680) já chama `revisao.aplicar_ajustes` depois de `revisao.aplicar`, então os 4 ajustes entram na
  próxima montagem sem mudar código.
