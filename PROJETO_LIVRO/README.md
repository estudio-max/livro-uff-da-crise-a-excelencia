# Da crise à excelência — projeto do livro (engenharia reversa)

Projeto reconstruído a partir da boneca em PDF (`../03_miolo_200x200.pdf` e as duas capas). Os PDFs
originais não são alterados. Tudo nesta pasta, exceto os `.md` escritos à mão, é regenerado por
`extrair.py`.

## O que tem aqui

| Pasta / arquivo | Conteúdo |
|---|---|
| `textos/NN_capitulo.md` | Texto de cada capítulo em Markdown, na ordem de leitura, com a página e as imagens marcadas |
| `textos/capa_externa.md`, `capa_interna.md` | Textos das capas (4ª capa, lombada, orelhas) |
| `imagens/` | Cada imagem embutida no PDF, no arquivo e na resolução em que está na boneca (`pag024_1.jpeg` = 1ª imagem da página 24) |
| `dados/imagens.csv` | Cada imagem posicionada: página, caixa em mm, resolução efetiva (ppi), sangria e foto de origem em `../IMAGENS` |
| `dados/paginas.csv` | Cada página: fólio, capítulo, modelo de página, cor de fundo, imagens e quantidade de texto |
| `dados/linhas.jsonl` | Cada linha de texto com caixa em mm, fonte, corpo, cor e papel editorial (a geometria completa para remontar) |
| `dados/estilos.csv` | Estilos tipográficos encontrados, com corpo nominal e onde aparecem |
| `design/tokens.json` | Formato, grade medida, paleta, estilos, capítulos e alertas, em formato de máquina |
| `design/projeto-grafico.md` | O projeto gráfico explicado: formato, grade, tipografia, cores, modelos de página |
| `previews/` | JPEG de cada página (100 dpi) e folhas de miniaturas para consulta |

## Projeto no DesignCraft

`designcraft/livro.designcraft` é o livro remontado no [DesignCraft](https://getartcraft.com/apps/designcraft)
0.21.1 (livre, MIT/Apache-2.0), gerado por `gerar_designcraft.py` a partir de `dados/`. Abra-o pelo
DesignCraft; a pasta `designcraft/Document Fonts` (Libre Franklin, OFL) carrega junto. A Source Serif 4 já
vem com o programa.

- **Páginas:** formato final de 230×230 mm (a boneca de 200 mm ampliada 15% por igual: página, fotos, margens e corpos; o texto corrido vai de 10 para 11,5 pt), sangria de 3 mm reais, espelhadas, numeradas a partir do fólio 3. Os dados em `dados/` e as medidas internas do script continuam em mm da boneca.
- **Camadas:** `Texto`, `Fundos, imagens e formas` e, no topo, `Boneca (referência)`, oculta, travada e sem
  impressão, com a página original: ligue a visibilidade para ver a boneca, desligue para ver o projeto.
- **Páginas-mestre** `R1…Rn`: uma por título corrente e cor de rodapé, com o fólio automático.
- **Estilos de parágrafo** nomeados `Papel corpo família peso · cor` (ex.: `Texto 10 Libre Franklin Light ·
  Grafite texto`), com a entrelinha e o entreletra medidos na boneca.
- **Fotos tratadas** (CMYK FOGRA39, alta resolução) vinculadas direto de `../SAIDA_CMYK`, no mesmo
  enquadramento da boneca. Ficam com a imagem da boneca só os quadros sem foto tratada correspondente (texturas,
  imagens de banco e o fólio 77, cuja foto original não está em `IMAGENS`). `provas/fotos.csv` diz, quadro
  a quadro, qual arquivo entrou e por quê. O ppi dessa tabela é medido no tamanho impresso de 23 cm. Para usar as imagens da boneca: `--fotos-da-boneca`.
- **Fotos escurecidas** (fólios 65, 135, 153 e 241): o degradê azul-marinho é refeito sobre a foto tratada original, mais leve que o da boneca, e mesclado em CMYK nos pixels (`imagens_cmyk/escurecidas/`). Ver `ARCHITECTURE.md`.
- **Crédito** `Foto: Nome` discreto no canto da foto, só quando o autor está no EXIF do original.
- **Faixa lateral** de capítulo só na página da direita (ímpar), com a cor do bloco e o nome do capítulo; a página par fica sem faixa. O rodapé mostra só o fólio.
- **Texto corrido** encadeado: os parágrafos de uma coluna ficam num quadro e as colunas da página são
  ligadas, então editar reflui o texto. Títulos, números, legendas e células de tabela ficam em quadros
  próprios na posição original. A composição imita a da boneca (linha a linha, sem apertar espaços); a
  hifenização é a do DesignCraft (sem dicionário pt-BR), então algumas quebras diferem.
- **Revisão humana:** as alterações controladas do .docx do revisor entram no texto por `revisao.py` (224 trocas automáticas) e por `../REVISAO/ajustes_manuais.json`; relatório por troca em `provas/revisao_aplicada.csv`. Estrangeirismos (campus, campi, startup, rooftop, facilities, face shields) saem em itálico, exceto em caixa alta e "Campus B"; a Libre Franklin itálica vem da fonte variável oficial do Google Fonts (OFL), em 6 pesos estáticos.
- **PDF para impressão:** `provas/livro_impressao_cmyk.pdf`, PDF/X-4 com tudo em CMYK (Coated FOGRA39), sangria
  de 3 mm e marcas de corte, validado por `designcraft-cli validate-pdf` e conferido sem nenhum objeto RGB.
  `python gerar_designcraft.py --so-provas` refaz só o PDF e as provas.
- **Provas** em `provas/`: um PNG por página e `comparacao.csv`, a diferença média de cada página contra a
  boneca (0 = idêntica), sem contar a faixa lateral e o rodapé, que mudaram de propósito.

O DesignCraft portátil está em `%LOCALAPPDATA%\Programs\DesignCraft-0.21.1` (abra `designcraft.exe`). Instalação em outra máquina: `../INSTALACAO_WINDOWS.md`; dependências fixas em `../requirements-livro.txt`; o perfil de cor se configura pela variável `LIVRO_PERFIL_CMYK` (caminho do `CoatedFOGRA39.icc`).

```powershell
python gerar_designcraft.py --folios 24-25
```
```powershell
python gerar_designcraft.py
```

## Convenções do Markdown

`#` título de capítulo · `##` título de matéria · `###` subtítulo · `####` rótulo em versal espaçada (sobretítulo,
número do capítulo) · `**valor**` número em destaque · `>` citação · ` · ` separa colunas de uma mesma linha
(tabelas, sumário) · `<!-- página N (pdf M) · modelo -->` início de página.

O texto vem do PDF, não do original do autor: a hifenização de fim de linha é desfeita pelo vocabulário do
próprio livro, e parágrafos que mudam de coluna ou de página são reunidos. Revise antes de usar como original.

## Regenerar

```powershell
python extrair.py
python -m pytest tests -q
```

`python extrair.py --paginas 22-23 --saida <pasta> --sem-previews` roda só um trecho (páginas do PDF).
Requer PyMuPDF e Pillow (`pillow-heif` opcional, para casar fotos HEIC). A suíte tem 37 testes.
