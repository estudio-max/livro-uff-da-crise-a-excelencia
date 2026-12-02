# Arquitetura — engenharia reversa do livro

## Como está hoje

Um script (`extrair.py`, Python 3.14 + PyMuPDF 1.27 + Pillow) lê os três PDFs e grava as pastas descritas no
`README.md`. Não há estado entre execuções: cada execução regera tudo. Os PDFs e `../IMAGENS` só são lidos.

```mermaid
flowchart LR
    M[03_miolo PDF] --> L[ler_pagina: linhas, imagens, fundos]
    C[capas PDF] --> L
    L --> E[estruturar: fólio, capítulo pelo título corrente, modelo de página]
    E --> P[paragrafos: une linhas, colunas e páginas; células por linha de base]
    P --> T[textos/*.md]
    L --> I[salvar_imagens: extrai bytes + dHash]
    O[../IMAGENS originais] --> H[indexar_origens: dHash] --> I
    I --> D[dados/imagens.csv + imagens/]
    E --> K[tokens: grade, paleta, estilos, capítulos, alertas]
    K --> J[design/tokens.json + dados/estilos.csv]
```

### Decisões técnicas

- **Papel editorial por fonte, corpo e posição** (`papel()`): o PDF não traz estrutura (sem tags, sem
  sumário). As regras cobrem os estilos medidos neste livro e não servem para outro livro sem revisão.
- **Capítulo pelo título corrente do rodapé**: mais robusto que detectar aberturas, porque toda página de
  texto repete o nome do capítulo. Páginas sem rodapé (fotos sangradas) herdam o anterior.
- **Parágrafo pela geometria**: os blocos do MuPDF partem parágrafos ao meio. Une-se linha seguinte na mesma
  coluna, mesma fonte e entrelinha curta; texto corrido (≥ 9 pt) sem pontuação final continua na próxima
  coluna ou página quando ela começa em minúscula.
- **Tabelas sem detector**: o `find_tables` do PyMuPDF fragmentava as células (tabelas só com fios
  horizontais). Células na mesma linha de base viram `a · b`.
- **Origem das fotos por dHash** (64 bits, 4 rotações, distância ≤ 10 = alta, 11–16 = baixa): casa a imagem
  embutida com o arquivo em `../IMAGENS`, para religar as fotos tratadas pela outra frente de trabalho.
- **Corpo nominal = corpo no PDF ÷ 0,998**: todos os corpos saem 0,2% menores (10 → 9,98), indício de que a
  boneca foi composta em HTML/CSS e impressa pelo Chromium (subconjuntos de fonte `AAAAAA+`, `BAAAAA+`,
  fonte variável nomeada `LibreFranklinThin-*`, substituição por Liberation Serif). O PDF foi depois
  reescrito pelo MuPDF 1.28 (caixas de sangria e refile).

## Limites conhecidos

- O texto é o que está impresso, não o original do autor: hifenização desfeita por heurística, ordem de
  leitura pela ordem de desenho do PDF.
- Fotos recortadas antes da diagramação podem não casar pelo dHash (ficam sem origem no CSV).
- Gráficos vetoriais (barras, linhas do tempo) não são extraídos como objeto; aparecem nos previews e na
  paleta.

## Remontagem no DesignCraft (`gerar_designcraft.py`)

Ferramenta escolhida em 24/11/2026: DesignCraft 0.21.1 portátil (`designcraft-cli.exe` incluso). O harness
`diagramacao-agentica-designcraft` não foi instalado: é voltado a livro de texto corrido e seu instalador exige
o CLI no PATH e altera a configuração global do Claude Code. Só o catálogo de comandos dele foi consultado.

```mermaid
flowchart LR
    D[dados/linhas.jsonl, imagens.csv, formas.csv, paginas.csv] --> S[semente: file.new + document.inspect]
    S --> M[mapa fólio → dupla, deslocamento, lado]
    D --> G[montar: cores, estilos, mestres, fundos, formas, imagens, quadros de texto, camada Boneca]
    M --> G --> DCS[designcraft/livro.dcs]
    DCS --> CLI[designcraft-cli script --in semente --save livro.designcraft]
    CLI --> P[provas: PDF, PNG, comparacao.csv, preflight]
```

- **Coordenadas:** a semente diz onde cada página cai na dupla (a página 3 fica sozinha; depois, par em
  0..W e ímpar em W..2W). A sangria do lado da lombada é cortada, senão cobriria a página vizinha.
- **Camadas:** itens de página-mestre ficam abaixo dos itens da página na mesma camada; por isso fundos,
  fotos e formas ficam numa camada de baixo e o texto, com os rodapés das mestres, na de cima.
- **Fontes:** a semente é salva em `designcraft/`; ao abri-la com `--in`, o DesignCraft carrega
  `Document Fonts` e compõe o texto já com a Libre Franklin. Criar o documento direto no script
  comporia com a fonte substituta.
- **Texto corrido em cadeia:** parágrafos seguidos da mesma coluna vão num só quadro (separados por
  `\n`, com o espaço entre parágrafos medido no estilo) e a coluna seguinte da página é encadeada
  (`text.thread`); o parágrafo que a boneca partiu entre colunas volta a ser um só. Assim, editar o texto
  reflui a página em vez de sobrepor quadros. Títulos, números, legendas e células ficam em quadros
  próprios, na posição original.
- **Quadros:** largura encostada na borda da coluna medida; coluna intermediária com a altura original
  (+0,6 corpo, menos que uma linha); o último quadro de cada cadeia cresce com o texto (`autoSize`), então
  nunca há texto excedente escondido.
- **Composição como no navegador:** compositor linha a linha (`singleLine`) e espaço mínimo entre
  palavras de 100%, que é o que o Chromium faz; com isso as quebras de linha batem com a boneca na maior
  parte dos parágrafos. Alinhamento deduzido das bordas das linhas.
- **Entreletra:** medido só em rótulos, rodapés e legendas, comparando a largura impressa com a natural
  da fonte (linha justificada é esticada e enganaria a medida).
- **Imagens:** quadro = recorte visível do PDF; a imagem inteira entra com `transform.set` na posição e
  escala exatas da boneca.
- **Fotos tratadas:** lidas de `../SAIDA_CMYK` pelo `../RELATORIO/relatorio_processamento.csv` (o nome do
  original em `IMAGENS` liga o relatório à coluna `origem` de `dados/imagens.csv`); só casamentos de alta
  confiança. Cada foto é registrada sobre a imagem da boneca (ORB + RANSAC, sem rotação) para cair no mesmo
  lugar e recorte; sem registro confiável, fica a imagem da boneca e o quadro é marcado para conferir.
  Autor lido do EXIF do original com `read_author` do `../foto_pipeline.py` (reaproveitado, não copiado).
- **CMYK:** amostras calculadas pelo ICC Coated FOGRA39 oficial (Pillow/LittleCMS); imagens da boneca
  convertidas para `imagens_cmyk/`; nenhum efeito com transparência (o DesignCraft os rasteriza em RGB; o degradê das fotos escurecidas é mesclado nos pixels);
  exportação PDF/X-4 em partes de 30 páginas juntadas pelo PyMuPDF, checada por `validate-pdf` e por uma
  varredura de objetos RGB.
- **Faixa lateral e rodapé:** nas páginas-mestre, uma por capítulo e cor de fólio (ou sem fólio). A faixa existe só na página da direita (ímpar); a par não a tem.
- **Conferência:** cada página é renderizada e comparada com o preview da boneca (diferença média de
  cinza, 0 a 1).

### Formato final e constantes (`gerar_designcraft.py`)

O livro sai em 230×230 mm: a boneca de 200 mm é ampliada 15% por igual (página, fotos, margens e corpos). Todas as medidas internas e os dados (`dados/`) continuam em mm da boneca; a conversão acontece só ao gravar no DesignCraft.

| Constante | Valor | Papel |
|---|---|---|
| `FORMATO` | 230 mm | lado do livro impresso |
| `LADO` | 200 mm | lado da boneca (unidade das medidas internas) |
| `AMPLIACAO` | `FORMATO / LADO` = 1,15 | fator de ampliação uniforme |
| `PT0` | 72 / 25,4 | pontos por mm |
| `PT` | `PT0 × AMPLIACAO` | pontos do formato final por mm da boneca (corpos, entrelinhas e coordenadas) |
| `SANGRIA` | `3 / AMPLIACAO` | 3 mm reais de sangria, em mm da boneca |

Efeito: texto corrido de 10 pt na boneca vira 11,5 pt impresso. O ppi de `provas/fotos.csv` é medido no tamanho impresso de 23 cm, então as fotos perdem cerca de 15% de resolução efetiva.

### Fotos escurecidas (degradê)

Na boneca, o degradê azul-marinho de quatro fotos sangradas estava queimado na imagem, com cerca de 90% de opacidade, e a foto sumia. Em `ESCURECIDAS` (fólios 65, 135, 153 e 241 → FOTO 38, 84, 98 e 162) o original foi achado por pontos em comum (ORB), porque o dHash não casava com a imagem escurecida, e o degradê é refeito sobre a foto tratada CMYK original:

- transparente em cima; sobe em `RAMPA_MM` = 40 mm até o topo do texto e fica na menor opacidade que dá contraste ≥ 4,5:1 com o texto branco (luminância relativa ≤ `LUMINANCIA_MAX` = 0,18 em 95% do fundo): 82%, 76%, 67% e 58%, na ordem dos fólios;
- mesclado em CMYK nos pixels (`imagens_cmyk/escurecidas/`), sem transparência no PDF;
- fólio 77 (Complexo de Atletismo): o original não está em `IMAGENS`; fica a imagem da boneca.

### Fluxo da revisão humana

```mermaid
flowchart LR
    X[.docx do revisor com alterações controladas] --> E[REVISAO/extrair_revisao.py]
    E --> A[REVISAO/alteracoes.json: 178 parágrafos]
    A --> R[revisao.aplicar: troca por trecho com contexto único]
    R --> J[REVISAO/ajustes_manuais.json: ajustes conferidos]
    J --> G[gerar_designcraft.py]
    R --> C[provas/revisao_aplicada.csv: relatório por troca]
```

- `extrair_revisao.py` lê as inserções e remoções do .docx e grava o texto antigo e o novo de cada parágrafo alterado.
- `revisao.py` transforma cada diferença em uma troca com contexto (o trecho antigo mais alguns caracteres de cada lado, crescendo até ser único) e a procura nas cadeias de texto do livro. Aplicou 224 automaticamente; o que não acha ou é ambíguo vai para o relatório e não é trocado.
- `ajustes_manuais.json` traz os ajustes conferidos: correções de 2 trocas automáticas, trechos com redação diferente, decisões do dono do livro de seguir o .docx em divergências não marcadas (frase cortada restaurada no fól. 37, Lucchesi "da UFRJ" no fól. 9, trechos dos fól. 21 e 24, pontuação no fól. 37, "bilhões" no fól. 23) e a data partida "31/03/2025" no fól. 104.
- Conferência por revisor (modelo Opus): `REVISAO/conferencia_revisao.md`.
- Itálico: `ITALICOS` marca campus, campi, startup(s), rooftop, facilities e face shields em todas as ocorrências, exceto em caixa alta e "Campus B". Libre Franklin itálica gerada da fonte variável oficial do Google Fonts (OFL) em 6 pesos estáticos, em `designcraft/Document Fonts`.

### Reprodução em outra máquina

Dependências fixas em `../requirements-livro.txt`; guia em `../INSTALACAO_WINDOWS.md`; perfil de cor pela variável de ambiente `LIVRO_PERFIL_CMYK` (padrão: o `CoatedFOGRA39.icc` da Adobe).

### Limites da remontagem

- Caminhos vetoriais complexos não são redesenhados: são 12 no livro, todos no fólio 21 (marcadores da
  linha do tempo), visíveis na camada Boneca para refazer à mão. Das 334 formas, 322 são retângulos e
  entram fiéis. Não há degradê vetorial na boneca.
- Formatação dentro do parágrafo (um trecho em negrito no meio do texto) não é preservada: o parágrafo
  recebe o estilo da linha dominante.
- Hifenização sem dicionário pt-BR.
