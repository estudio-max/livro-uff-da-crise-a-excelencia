# Projeto gráfico — *Da crise à excelência*

Medido na boneca (`../03_miolo_200x200.pdf` e capas) por `extrair.py`. Os números exatos estão em `tokens.json`
e `../dados/estilos.csv`; aqui está a leitura deles. Corpos em pontos nominais (o PDF traz 0,2% a menos). Os corpos impressos são os medidos × 1,15 (texto corrido 10 → 11,5 pt).

## Formato

| Item | Valor |
|---|---|
| Miolo (boneca) | 200 × 200 mm, páginas espelhadas, ímpar à direita |
| Miolo (formato final) | 230 × 230 mm: a boneca ampliada 15% por igual (página, fotos, margens, corpos). As medidas deste documento são da boneca; multiplique por 1,15 para o impresso. Sangria de 3 mm reais |
| Páginas | 244 no PDF, fólios 3 a 246 (fólios 1–2 não estão no arquivo) |
| Sangria | 3 mm; área de marcas de corte de 8 mm em volta do refile |
| Capa aberta | 415 × 200 mm = 4ª capa 200 + lombada 15 + 1ª capa 200 |
| Papel de fundo | creme `#f7f4ee` em 165 páginas; azul-marinho `#14284b` atrás de fotos e páginas escuras |

## Grade

| Item | Página ímpar (direita) | Página par (esquerda) |
|---|---|---|
| Margem interna | 19,0 mm | 19,4 mm |
| Margem externa | 18,0 mm | 17,6 mm |
| Mancha | 163 mm | 163 mm |

- **Duas colunas** de 78 mm com medianiz de 7 mm (x = 19–97 e 104–182 mm na página ímpar). Texto de uma
  coluna ocupa a mancha inteira (163 mm). Há variações com coluna estreita para notas e listas de nomes.
- **Vertical:** títulos a partir de ~27 mm do topo; texto corrido termina até ~183 mm.
- **Rodapé:** linha de base a ~188 mm (12 mm do pé), **alinhado à direita em todas as páginas** (não é
  espelhado): na par, `fólio  TÍTULO CORRENTE`; na ímpar, `TÍTULO CORRENTE  fólio`. O título corrente é o
  nome do capítulo (nas pré-textuais, o título do livro). Páginas de foto sangrada não têm rodapé.

## Alteração do projeto: faixa lateral de capítulo (24/11/2026; só na página ímpar desde 02/12/2026)

Pedido: identificar o assunto da página ao folhear, sem ler o conteúdo. Aplicado no projeto do DesignCraft
(`gerar_designcraft.py`); a boneca e os dados extraídos continuam descrevendo o original.

| Item | Especificação |
|---|---|
| Posição | só na página da direita (ímpar), na borda externa (corte da frente), altura total com sangria; a página par fica sem faixa (pedido do dono do livro) |
| Largura | 11,5 mm impressos (10 mm da boneca × 1,15) + 3 mm de sangria (a margem externa de ~18 mm da boneca deixa 8 mm livres até o texto) |
| Cor | a do bloco do capítulo (tabela de cores por seção abaixo); na abertura, faixa e fundo têm a mesma cor |
| Texto | nome do capítulo (o antigo título corrente), Libre Franklin SemiBold, corpo 8,5 × 1,15 impresso, versal, entreletra 200, branco vazado ([Paper]), centrado na faixa |
| Leitura | de cima para baixo (página ímpar) |
| Onde aparece | todas as páginas dos capítulos 01–13, inclusive fotos sangradas; não aparece nas pré-textuais nem na página em branco final |
| Rodapé | só o fólio, alinhado à margem externa da mancha (17,6 mm na par, 182 mm na ímpar, medidas da boneca); o título corrente saiu do rodapé e foi para a faixa. Nas pré-textuais o rodapé continua como na boneca |

## Alteração do projeto: crédito das fotos (24/11/2026)

| Item | Especificação |
|---|---|
| Quando | só nas fotos de autor conhecido no EXIF do original (15 fotos); sem autor, nada é impresso |
| Texto | `Foto: Nome`, na grafia do EXIF; nome gravado todo em maiúsculas vira nome próprio (`ANA DA MATA` → `Ana da Mata`) |
| Tipo | Libre Franklin Regular 4,5/5,5 pt (× 1,15 impresso), entreletra 20, sem sombra; branco vazado ([Paper]) sobre foto escura e grafite sobre foto clara (luminância média do canto > 150). Sombra foi descartada: o DesignCraft rasteriza efeitos suaves em RGB, e o PDF precisa sair todo em CMYK |
| Posição | canto inferior direito da parte visível da foto, a 1,5 mm das bordas, nunca sob a faixa lateral, a menos de 6 mm da lombada ou do corte, nem sobre o fólio |

## Cor para impressão

O livro sai em **PDF/X-4** com conteúdo todo em CMYK e condição **Coated FOGRA39** (ISO 12647-2:2004), a mesma
das fotos tratadas (`../SAIDA_CMYK`). As cores do projeto são convertidas do sRGB da boneca pelo ICC oficial
(`CoatedFOGRA39.icc`, colorimétrico relativo, compensação de ponto preto) e entram no DesignCraft já como
amostras CMYK; as poucas imagens que vêm da boneca são convertidas pelo mesmo perfil (`imagens_cmyk/`). O
espaço de mesclagem da transparência (sombra dos créditos) é CMYK.

Por que X-4 e não X-1a: o X-1a exige achatar a transparência, e o achatador do DesignCraft 0.21.1 falha neste
livro (erro numérico no fólio 24 e limite de 512 MB por vez). O X-4 é o padrão recomendado hoje (FOGRA/Ghent)
e é aceito pelas gráficas com fluxo PDF moderno; confirme com a gráfica. Se ela exigir X-1a, o achatamento pode
ser feito no RIP dela ou num Acrobat/Enfocus.

| Cor | sRGB | CMYK FOGRA39 |
|---|---|---|
| Creme papel | `#f7f4ee` | C3 M4 Y8 K0 |
| Azul-marinho | `#14284b` | C100 M87 Y40 K42 |
| Grafite texto | `#26303b` | C83 M67 Y51 K59 |
| Cinza rodapé | `#6e7781` | C57 M43 Y36 K20 |
| Cinza legenda | `#59626b` | C64 M49 Y41 K30 |
| Ouro (Gestão) | `#a0742b` | C29 M48 Y90 K23 |
| Verde (Conhecimento) | `#2f6e45` | C82 M33 Y82 K23 |
| Laranja (Estudantes) | `#b8611e` | C22 M67 Y98 K11 |
| Petróleo (Saúde) | `#17707a` | C83 M35 Y42 K21 |
| Roxo (Cultura) | `#5e3a87` | C76 M87 Y8 K1 |
| Ouro claro | `#c1a575` | C23 M31 Y57 K9 |

**Atenção para a gráfica:** o grafite do texto vira uma mistura de 4 tintas (260% de carga). Em corpo 10 e
menor, qualquer desvio de registro borra a letra. Vale confirmar com a gráfica se aceita, ou trocar o texto
por uma cor de base preta (ex.: C30 M20 Y10 K85), que muda pouco o tom e é mais segura.

## Tipografia

Duas famílias, ambas livres (SIL OFL, Google Fonts): **Source Serif 4** (títulos, fólio, citações) e
**Libre Franklin** (texto, números, rótulos), esta usada como fonte variável.

| Papel | Fonte | Corpo / entrelinha | Cor | Observação |
|---|---|---|---|---|
| Texto corrido | Libre Franklin Light | 10 / 15 pt (impresso 11,5 / 17,25) | `#26303b` | justificado ou alinhado à esquerda; `#eff0f2` sobre fundo escuro |
| Texto em coluna estreita | Libre Franklin Light | 9,7 / 14,2 pt | `#26303b` | |
| Título de matéria | Source Serif 4 SemiBold | 15 / 17 pt | `#26303b` | variantes de 19, 16,5, 14,5 e 13,6 pt; fio curto de destaque abaixo |
| Subtítulo | Source Serif 4 SemiBold | 12,4 / 14,2 pt | `#26303b` | |
| Título de capítulo | Source Serif 4 SemiBold | 27–34 pt | branco | versal, sobre a cor do capítulo |
| Número de capítulo | Source Serif 4 Light | 64 pt | `#c1a575` | só na abertura do cap. 1 |
| Rótulo / sobretítulo | Libre Franklin SemiBold | 6,8 pt | cor do capítulo | versal com entreletra largo (`CAPÍTULO 03`, `1.1 CONTEXTO…`) + fio de 12 mm |
| Faixa de seção | Source Serif 4 SemiBold | 15 pt | branco | versal dentro de faixa da cor do capítulo (`FINANÇAS`) |
| Número em destaque | Libre Franklin Bold | 25 pt (18 pt menor) | cor do capítulo | páginas de dados chegam a 46 e 72 pt (ExtraBold) |
| Legenda do número | Libre Franklin Medium | 7 / 9,6 pt | `#59626b` | versal |
| Legenda de dado (serifada) | Source Serif 4 Regular | 9,6 pt | `#26303b` | nas páginas de dados grandes |
| Citação | Source Serif 4 Italic | 12 pt | cor do capítulo | |
| Tabela | Libre Franklin Regular / Bold | 7,6 pt | `#26303b` / cor do capítulo | só fios horizontais; cabeçalho SemiBold versal na cor |
| Nomes e cargos | Source Serif 4 Regular 7,6 / LF SemiBold 5,8 | | `#26303b` / `#1f3a5f` | expediente |
| Título corrente | Libre Franklin Regular | 6,4 pt | `#6e7781` | versal, entreletra largo |
| Fólio | Source Serif 4 SemiBold | 9 pt | `#26303b` (branco no escuro) | |

## Cores

**Por seção** (aberturas, rótulos, números em destaque, citações, faixas):

| Seção | Capítulos | Cor |
|---|---|---|
| Gestão | 01 Gestão & Governança · 02 Território & Infraestrutura · 03 Gestão de Pessoas | ouro `#a0742b` |
| Conhecimento | 04 Ensino & Rankings · 05 Pesquisa & Inovação · 06 Extensão · 07 Internacionalização | verde `#2f6e45` |
| Estudantes | 08 Assistência Estudantil · 09 Diversidade & Inclusão · 10 Colégio Universitário | laranja `#b8611e` |
| Saúde | 11 Hospital Universitário · 12 UFF no Combate à Covid-19 | petróleo `#17707a` |
| Cultura | 13 Cultura | roxo `#5e3a87` |

**Neutras:** creme `#f7f4ee` (papel), azul-marinho `#14284b` (páginas escuras, sumário, capa), grafite
`#26303b` (texto), cinza `#6e7781` (rodapé, secundário), cinza `#59626b` (legendas), ouro claro `#c1a575`.

## Modelos de página

Contagem por `../dados/paginas.csv` (classificação automática; conferir nos previews).

| Modelo | Páginas | Exemplos (fólio) | Como é |
|---|---|---|---|
| Abertura de capítulo | 13 | 19, 58, 112, 122 | (a) cor chapada com número grande, título e olho; (b) foto no terço de cima e faixa da cor com `CAPÍTULO 0N`, título e olho |
| Foto de página inteira | 64 | 4, 6, 10, 30 | foto sangrada, sem rodapé; muitas vezes a página ímpar de uma dupla foto + texto |
| Texto | 74 | 22, 24, 26 | rótulo + fio + título + 1 ou 2 colunas |
| Texto com imagem | 47 | 5, 20 | foto dentro da mancha (sem sangria) acima ou abaixo do texto |
| Texto com destaques | 35 | 21, 23, 25 | números grandes com legenda em versal, separados do texto por fio |
| Texto com imagem e destaques | 10 | 61, 63, 183 | |
| Página escura | — | 65, 72, 77, 83 | foto sangrada com degradê para o azul-marinho e texto branco por cima (contadas como texto com imagem, fundo `#14284b`); no projeto, o degradê é refeito nos fólios 65, 135, 153 e 241 |
| Em branco | 1 | 246 | |

Elementos recorrentes: fio curto (~12 × 0,8 mm) na cor da seção acima ou abaixo de títulos; fio fino de largura
total separando texto e números em destaque; faixa de seção de largura total da mancha com título em versal.

## Capas

- **1ª capa:** foto sangrada do campus com véu azul-marinho; `UNIVERSIDADE FEDERAL FLUMINENSE` em versal
  espacejada no topo; fio ouro; título *Da crise à excelência* em Source Serif 4 SemiBold branco; subtítulo
  `Realizações da gestão UFF 2018–2026`; linha *Resistir, avançar, transformar* em itálico ouro; autores em
  versal; marca UFF branca.
- **Lombada (15 mm):** azul-marinho, título e subtítulo na vertical, marca UFF no pé.
- **4ª capa:** azul-marinho chapado com a marca UFF branca centralizada.
- **Capa interna:** 2ª capa com foto sangrada; 3ª capa creme com fio roxo e colofão.

## Problemas encontrados na boneca

1. **Glifos em fonte substituta:** `→` (fólio 27) e `₂` (fólios 57 e 98) não existem na Libre Franklin e
   foram compostos em Liberation Serif. Trocar o caractere ou usar uma fonte que o tenha.
2. **Resolução:** 37 imagens abaixo de 150 ppi (36 no miolo, 1 na capa) e 39 entre 150 e 239 ppi no tamanho em que foram
   diagramadas (`../dados/imagens.csv`, coluna `qualidade`). O tratamento está com a outra frente; a
   coluna `origem` diz qual arquivo religar em cada quadro.
3. **Uma foto entrou reduzida:** a do fólio 68 está a 139 ppi no PDF, mas o original (`FOTO 40.tif`) daria
   278 ppi. Religar o original já resolve.
4. **Páginas escuras com degradê queimado:** nos fólios 65, 135, 153 e 241 o degradê azul-marinho estava gravado na imagem a cerca de 90% e a foto sumia. No projeto foi refeito sobre a foto tratada, mais leve (82%, 76%, 67% e 58%, contraste ≥ 4,5:1 com o texto branco). Fólio 77 segue com a imagem da boneca: falta o original.
5. **PDF sem padrão de gráfica:** sem OutputIntent, sem PDF/X, cores em RGB. Resolvido no projeto: o
   DesignCraft exporta PDF/X-4 todo em CMYK FOGRA39 (ver "Cor para impressão").
