# Requisitos — projeto do livro a partir da boneca

## Objetivo

Transformar a boneca em PDF de *Da crise à excelência — Realizações da gestão UFF 2018–2026* (miolo de 244
páginas, 200×200 mm, e capa aberta 415×200 mm; o livro final sai em 230×230 mm) em um projeto editável: textos separados por capítulo, imagens
ligadas aos arquivos de origem, projeto gráfico documentado e dados suficientes para remontar o livro numa
ferramenta de diagramação.

O tratamento das fotos (resolução, artefatos, CMYK) é feito em outra frente, com `../foto_pipeline.py`. Este
projeto só mede a resolução e aponta a origem de cada foto, para que as versões tratadas possam ser religadas.

## Requisitos funcionais

| ID | Prioridade | Requisito | Status |
|---|---|---|---|
| RL-01 | Alta | Extrair o texto de cada capítulo em ordem de leitura, com títulos, rótulos, destaques e citações marcados | Implementado (`textos/`) |
| RL-02 | Alta | Extrair as imagens embutidas sem recompressão | Implementado (`imagens/`, bytes originais do PDF) |
| RL-03 | Alta | Registrar posição, tamanho, sangria e resolução efetiva de cada imagem | Implementado (`dados/imagens.csv`) |
| RL-04 | Alta | Ligar cada imagem ao arquivo de origem em `../IMAGENS` | Implementado por dHash; 156 de 176 com confiança alta |
| RL-05 | Alta | Documentar formato, grade, tipografia, cores e modelos de página | Implementado (`design/`) |
| RL-06 | Média | Guardar a geometria de cada linha de texto para remontagem | Implementado (`dados/linhas.jsonl`) |
| RL-07 | Média | Incluir as capas (externa e interna) | Implementado |
| RL-08 | Média | Apontar problemas de pré-impressão encontrados na boneca | Implementado (`alertas` em `design/tokens.json`) |
| RL-09 | Alta | Remontar o livro numa ferramenta de diagramação | Implementado no DesignCraft 0.21.1 (`gerar_designcraft.py` → `designcraft/livro.designcraft`) |
| RL-11 | Média | Conferir a remontagem página a página contra a boneca | Implementado (`provas/comparacao.csv`, camada Boneca) |
| RL-10 | Média | Revisar o texto extraído | Feito por revisor humano (.docx com alterações controladas), aplicado por `revisao.py`; conferência em `../REVISAO/conferencia_revisao.md` |
| RL-12 | Alta | Formato final de 230×230 mm (boneca ampliada 15%) | Implementado (`FORMATO`, `AMPLIACAO` em `gerar_designcraft.py`) |
| RL-13 | Alta | Fotos de fundo escuro com contraste ≥ 4,5:1 sob o texto branco, sem esconder a foto | Implementado nos fólios 65, 135, 153 e 241; fólio 77 pendente (original ausente) |
| RL-14 | Média | Reprodução por terceiros (repositório público, guia de instalação, dependências fixas) | Implementado (`../README.md`, `../INSTALACAO_WINDOWS.md`, `../requirements-livro.txt`) |

## Critérios de aceitação

1. Os PDFs e `../IMAGENS` continuam inalterados (o script só lê).
2. Todo capítulo do sumário tem um arquivo em `textos/`, com as páginas na ordem.
3. Toda imagem posicionada aparece em `dados/imagens.csv` com ppi e, quando houver, a origem.
4. `python -m pytest tests -q` passa, incluindo o teste contra o PDF real.
5. `python extrair.py` regenera tudo do zero sem intervenção.

## Dúvidas e decisões pendentes

- **Ferramenta de destino:** decidido em 24/11/2026: DesignCraft. Ele é pré-alfa; o arquivo também exporta
  IDML (`file.exportIdml`) se a gráfica pedir InDesign.
- **Perfil de cor da gráfica:** o PDF sai em PDF/X-4, CMYK, Coated FOGRA39. Confirmar com a gráfica o perfil, o X-4 e o formato de 230×230 mm.
- **Original do texto:** o revisor devolveu um .docx com alterações controladas; elas já foram aplicadas ao livro. Divergências não marcadas foram decididas pelo dono do livro (`../REVISAO/ajustes_manuais.json`).
- **Foto original do fólio 77** (Complexo de Atletismo): pedir; sem ela fica a imagem da boneca com o degradê queimado.
- **Fólios 1 e 2:** o miolo começa no fólio 3. Confirmar se as páginas 1–2 (falsa folha de rosto, folha de
  rosto) existem e onde estão.
- **Glifos fora da fonte:** `→` e `₂` (CO₂) caíram em Liberation Serif por não existirem na Libre Franklin.
  Trocar o caractere ou a fonte desses trechos antes da gráfica.
- **13 imagens sem origem em `IMAGENS`:** texturas e imagens de banco (aberturas, quadrados 2400×2400).
  Confirmar a fonte e o licenciamento.

## Fora do escopo

Tratamento de imagem (feito em outra frente), revisão ortográfica própria (feita pelo revisor humano) e edição de conteúdo.
