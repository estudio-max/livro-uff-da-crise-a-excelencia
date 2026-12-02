# Requisitos — Tratamento editorial de fotos

## Estado do projeto

- **Status geral:** alternativa Python implementada; lote de imagens ainda bloqueado pelas dependências não instaladas e pelo perfil ICC pendente.
- **Objetivo:** tratar as fotos relacionadas na planilha `Fotos_baixa_resolucao (1).xlsx`, preservando os originais em `IMAGENS` e gerando cópias finais para impressão.
- **Entrada identificada:** 1 planilha XLSX e 172 arquivos de imagem em `IMAGENS`, totalizando aproximadamente 440 MB.
- **Relação da planilha:** 95 registros de fotos, com página, dpi atual, situação, pixels atuais, tamanho impresso, pixels necessários, uso na página e observações.
- **Saída ainda não gerada:** nenhuma imagem tratada, nenhum arquivo CMYK e nenhuma prova visual; o script opera em simulação por padrão.
- **Artefatos criados:** `foto_pipeline.py`, `requirements.txt`, `README_PIPELINE.md` e `tests/test_foto_pipeline.py`.

## Requisitos funcionais

| ID | Prioridade | Requisito | Status |
|---|---|---|---|
| RF-01 | Alta | Ler os 95 registros da planilha e localizar o arquivo correspondente, aceitando extensões e nomes variantes. | Implementado e simulado: 94/95 (falta `eq1`) |
| RF-01b | Alta | Incluir também os arquivos de `IMAGENS` fora da planilha, mantendo as dimensões originais. | Implementado (decisão de 24/11/2026) |
| RF-02 | Alta | Preservar `IMAGENS` e nunca sobrescrever os arquivos originais. | Planejado |
| RF-03 | Alta | Corrigir exposição, balanço de branco e cores de modo conservador e reproduzível. | Implementado no script; não executado em lote |
| RF-04 | Alta | Reduzir ruído e artefatos de compressão sem destruir detalhes de impressão. | Pendente |
| RF-05 | Alta | Ampliar somente quando a resolução necessária para o tamanho físico exigir. | Pendente |
| RF-06 | Alta | Aplicar nitidez específica para impressão após o redimensionamento final. | Pendente |
| RF-07 | Alta | Definir resolução física final conforme a planilha, com referência de 300 dpi quando não houver outra especificação. | Implementado: dpi gravado no JPEG (`--dpi`, padrão 300) |
| RF-08 | Alta | Converter e exportar em CMYK com perfil ICC definido pela produção gráfica. | Bloqueado: perfil não informado |
| RF-09 | Alta | Ler o autor/crédito no EXIF, preferindo o campo `Autores`. | Implementado e verificado contra o campo "Autores" do Windows |
| RF-10 | Alta | Quando não houver autor no EXIF, usar `Crédito: AUTOR NÃO INFORMADO`, sem inventar nomes. | Decidido |
| RF-11 | Alta | Nomear arquivos no padrão `FOTO <número> - Crédito - <AUTOR>.jpg` (o `:` do exemplo original é inválido no Windows e foi trocado por ` -`). | Implementado e testado |
| RF-12 | Média | Gerar relatório de arquivos processados, ausentes, falhas, dimensões, dpi, modo de cor e perfil ICC. | Pendente |
| RF-13 | Média | Gerar provas para revisão em 100% e no tamanho físico final. | Pendente |
| RF-14 | Média | Validar cada saída com identificação técnica e checagem de abertura. | Pendente |

## Requisitos não funcionais

- O fluxo deve rodar localmente no Windows e ser reproduzível por script.
- O fluxo deve ser incremental e interrompível, permitindo retomar sem repetir arquivos já validados.
- O processamento deve limitar memória e arquivos temporários, pois o conjunto contém TIFF, HEIC, WebP, PNG e JPEG.
- A conversão de cor deve usar Little CMS/LCMS ou mecanismo ICC equivalente, nunca apenas renomear o modo do arquivo.
- Nenhum segredo, credencial ou dado pessoal deve entrar nos scripts ou na documentação.
- Os nomes devem ser sanitizados para Windows, mantendo acentos somente se validados pela ferramenta escolhida.

## Critérios de aceitação

1. Os 95 registros da planilha têm estado explícito: processado, ausente, falha ou não aplicável.
2. Os originais continuam byte a byte inalterados.
3. Cada saída existente abre corretamente e é identificada como JPEG CMYK com perfil ICC incorporado ou referenciado conforme a especificação da gráfica.
4. A dimensão e a resolução física respeitam o tamanho planejado sem ampliação desnecessária.
5. O relatório informa o autor usado ou `AUTOR NÃO INFORMADO`.
6. As provas 100% e de tamanho físico são geradas e revisadas antes da entrega.
7. O quality gate técnico não registra falhas de abertura, perfil, modo de cor, nome, dimensão ou correspondência com a planilha.

## Dúvidas e decisões pendentes

- **Perfil CMYK exigido:** não informado. Alternativas: ISO Coated v2 / FOGRA39 300%, PSO Coated v3 / FOGRA51 ou perfil fornecido pela gráfica. Não escolher definitivamente sem confirmação.
- **Formato de entrega:** o exemplo usa `.jpg`, mas TIFF pode ser tecnicamente preferível para algumas imagens. Confirmar se todas devem ser JPEG.
- **Corte:** a planilha informa uso e tamanho, mas não define se a imagem pode ser cortada. O padrão será preservar proporção e não cortar.
- **Correção automática:** definir limites conservadores e registrar parâmetros por arquivo; correções criativas ou restauração manual estão fora do escopo.
- **Fotos sem correspondente:** a planilha menciona substitutas para FOTO 113 e FOTO 139. A substituição precisa ser confirmada editorialmente.

## Fora do escopo atual

- Inventar créditos ausentes.
- Retoque manual complexo, reconstrução de áreas ou remoção de objetos.
- Alterar a planilha original.
- Publicar, enviar ou compartilhar imagens externamente.
