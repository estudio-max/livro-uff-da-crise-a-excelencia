# Etapas — projeto do livro

## Fase 0 — Diagnóstico da boneca

**Status:** concluída em 24/11/2026.

Miolo de 244 páginas (fólios 3–246), 200×200 mm, sangria de 3 mm, área de marcas de 8 mm, sem tags, sem
sumário navegável e sem metadados. Capa aberta 415×200 mm (lombada de 15 mm). Fontes Source Serif 4 e Libre
Franklin (fonte variável), com 3 glifos caídos em Liberation Serif. Indícios de composição em HTML/CSS impressa
pelo Chromium e reescrita pelo MuPDF (ver `ARCHITECTURE.md`).

## Fase 1 — Extração

**Status:** concluída em 24/11/2026.

`extrair.py` gera textos por capítulo, imagens, geometria de cada linha, manifesto de imagens com resolução e
origem, estilos, paleta, grade e capítulos. Testes: `python -m pytest tests -q` (10 testes na época, um deles contra o
PDF real; hoje 37).

Resultado: 13 capítulos + pré-textuais + 2 capas; 176 imagens posicionadas (174 arquivos), 127 sangradas;
156 casadas com `../IMAGENS` com confiança alta, 7 com confiança baixa, 13 sem origem; 37 abaixo de 150 ppi
(36 no miolo, 1 na capa) e 39 entre 150 e 239 ppi.

## Fase 2 — Ferramenta de remontagem e dupla-piloto

**Status:** concluída em 24/11/2026.

Ferramenta: DesignCraft 0.21.1 portátil (SHA-256 conferido, executáveis assinados), em
`%LOCALAPPDATA%\Programs\DesignCraft-0.21.1`. Libre Franklin (OFL, 6 pesos) em `designcraft/Document Fonts`.
O extrator passou a gravar o quadro visível de cada imagem e as formas vetoriais (`dados/formas.csv`).
Dupla-piloto 24–25: diferença média de 0,5% contra a boneca, sem texto excedente.

## Fase 2b — Livro completo no DesignCraft

**Status:** concluída em 24/11/2026.

`python gerar_designcraft.py` gera `designcraft/livro.designcraft`: 244 páginas, 28 páginas-mestre (título
corrente + fólio automático), 69 estilos de parágrafo, 36 cores, 172 imagens no enquadramento exato da
boneca, 322 formas, 842 quadros de texto (texto corrido encadeado por coluna) e a camada Boneca.
Conferência automática (`provas/comparacao.csv`): diferença média por página de 0,94% (mediana), 1,5% (p90),
4,9% no pior caso (fólio 37, onde a boneca cortava a última linha e o projeto a mostra). Nenhum texto
excedente; um único par de quadros sobrepostos (fólio 244).

Preflight: 75 imagens abaixo de 240 ppi (mais as 244 prévias da camada Boneca, que não imprime), cores RGB
(26 avisos, aguardam o perfil da gráfica), `→` e `₂` sem glifo na Libre Franklin (herdado da boneca) e
Source Serif 4 Light ausente (o "01" da abertura do cap. 1 sai em Regular).

Correções feitas durante a validação: camadas separadas para o rodapé da mestre não ficar sob o fundo;
recorte de imagem no padrão `object-fit: cover` (grades de fotos); enquadramento por `transform.set`;
entreletra medido só fora do texto corrido (inclusive negativo, nos números grandes); compositor linha a
linha; pedaços de linha justificada reunidos na extração.

## Fase 2c — Faixa lateral de capítulo

**Status:** concluída em 24/11/2026. Faixa na borda externa com a cor do bloco e o nome do capítulo em todas
as páginas dos capítulos 01–13 (inclusive fotos sangradas); rodapé só com o fólio; pré-textuais como na
boneca. Nenhum texto na zona da faixa. Especificação em `design/projeto-grafico.md`.

## Fase 4a — Fotos tratadas, créditos e PDF CMYK

**Status:** concluída em 24/11/2026, com as 170 fotos de `../SAIDA_CMYK` confirmadas pela frente de imagem
às 20:40 (FOTO 33, 66 e 97 regravadas às 20:39).

- 155 quadros com a foto tratada, alinhada pelo conteúdo (registro ORB + RANSAC contra a imagem da boneca;
  ajuste máximo de 0,2 mm). 17 ficam com a imagem da boneca convertida para CMYK: 11 sem original em
  `IMAGENS` (texturas, banco de imagens) e 6 de casamento incerto, entre elas as 5 fotos escurecidas para
  receber texto branco.
- 15 créditos `Foto: Nome` (autor do EXIF), discretos, sem sombra, branco ou grafite conforme o fundo.
- PDF/X-4 todo em CMYK FOGRA39 (`provas/livro_impressao_cmyk.pdf`), validado, sem nenhum objeto RGB. X-1a
  descartado: o achatador do DesignCraft 0.21.1 falha neste livro.
- Resolução no tamanho em que o livro usa cada foto (`provas/fotos.csv`, colunas `ppi` e
  `px_para_300ppi`): 114 das 155 tratadas com 240 ppi ou mais, 32 entre 200 e 239, 9 abaixo de 200. A
  planilha dimensionou pelo tamanho impresso, mas a diagramação amplia e recorta várias fotos sangradas.

## Fase 4b — Pendências de imagem (frente de imagem)

**Status:** pendente. Refazer as fotos abaixo de 240 ppi no tamanho `px_para_300ppi`. Desde o formato de 23 cm a lista cresceu (o ppi perdeu ~15%) e deve ser recontada em `provas/fotos.csv`; pedir a foto original do fólio 77 (Complexo de Atletismo); tirar o balanço
de branco da FOTO 96 (ilustração do Centro de Inovação, fólio 150), como já feito nas FOTO 33 e 97. Depois,
`python gerar_designcraft.py`.

## Fase 3 — Revisão do texto

**Status:** feita via revisor humano (alterações controladas em .docx, aplicadas na Fase 6). Resta, se necessário, conferir a hifenização desfeita e as tabelas (células separadas por ` · `) de `textos/`, que não são regenerados com a revisão.

## Fase 5 — Entrega à gráfica

**Status:** pendente. Confirmar com a gráfica: PDF/X-4 (ou exigência de X-1a), condição FOGRA39, texto em
grafite de 4 cores (ou trocar por base preta), sangria 3 mm. Pendências pequenas: refazer à mão os 12
marcadores da linha do tempo (fólio 21); decidir `→` e `₂`; baixar Source Serif 4 Light se o "01" da
abertura precisar ser idêntico.

## Fase 6 — Formato 23 cm, revisão humana e repositório

**Status:** concluída em 02/12/2026. Resultado da montagem (preflight, comparação, páginas): ver `provas/`.

- **Formato 230×230 mm:** a boneca de 200 mm ampliada 15% por igual (constantes `FORMATO`, `LADO`, `AMPLIACAO`, `PT0`, `PT`, `SANGRIA`); texto corrido de 10 para 11,5 pt. O ppi de `provas/fotos.csv` passou a ser medido no tamanho impresso de 23 cm.
- **Faixa lateral só na página ímpar** (pedido do dono do livro); largura de 11,5 mm impressos.
- **Fotos escurecidas:** fólios 65, 135, 153 e 241 com degradê refeito sobre a foto tratada original (FOTO 38, 84, 98 e 162, achadas por ORB): 82%, 76%, 67% e 58% de opacidade máxima, contraste ≥ 4,5:1, mesclado em CMYK (`imagens_cmyk/escurecidas/`). Fólio 77 ficou com a imagem da boneca (sem original em `IMAGENS`).
- **Revisão humana:** `REVISAO/extrair_revisao.py` → `REVISAO/alteracoes.json` (178 parágrafos); `revisao.py` aplicou 224 trocas automáticas; `REVISAO/ajustes_manuais.json` traz os ajustes conferidos e a data partida do fól. 104; relatório em `provas/revisao_aplicada.csv`; conferência em `REVISAO/conferencia_revisao.md`.
- **Itálico** em estrangeirismos (campus, campi, startup(s), rooftop, facilities, face shields), exceto em caixa alta e "Campus B"; Libre Franklin itálica gerada da fonte variável do Google Fonts (OFL), 6 pesos estáticos.
- **Repositório público** `estudio-max/livro-uff-da-crise-a-excelencia` no GitHub, fotos por Git LFS, PDF final e DesignCraft portátil como anexos da Release; guia `INSTALACAO_WINDOWS.md`; dependências fixas em `requirements-livro.txt`; perfil de cor pela variável `LIVRO_PERFIL_CMYK`.
- **Testes:** 37 (`python -m pytest tests -q` em `PROJETO_LIVRO`).

## Quality gate atual

Aprovado para prova: 37 testes verdes (`python -m pytest tests -q`), extração e remontagem completas sem
erro, nenhum texto excedente, PDF/X-4 válido e todo em CMYK. Bloqueado para entrega à gráfica: fotos
abaixo de 240 ppi (recontar em `provas/fotos.csv` no formato de 23 cm), foto original do fólio 77 e confirmação da gráfica sobre formato e cor.
