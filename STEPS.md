# Etapas — Tratamento editorial de fotos

## Fase 0 — Diagnóstico e fundação

**Status:** concluída; documentação e esqueleto executável criados.  
**Prioridade:** alta.

### Feito

- Identificada a planilha `Fotos_baixa_resolucao (1).xlsx`.
- Identificados 172 arquivos em `IMAGENS`, aproximadamente 440 MB.
- Confirmados formatos mistos: JPEG/JPG, PNG, TIFF, HEIC, WebP e JFIF.
- Confirmados 95 registros na relação.
- Confirmado que o EXIF pode conter o campo `Autores`.
- Definida a regra para autor ausente: `AUTOR NÃO INFORMADO`.
- Confirmado que nenhum arquivo final foi gerado.
- Criados `REQUIREMENTS.md`, `ARCHITECTURE.md` e este `STEPS.md`.
- Criados `foto_pipeline.py`, `requirements.txt`, `README_PIPELINE.md` e `tests/test_foto_pipeline.py`.
- Testes TDD executados: 7 testes passaram.
- Compilação sintática de `foto_pipeline.py` passou.
- Interface `--help` passou.

### Bloqueios

- Pillow, OpenCV e NumPy ainda não estão instalados; ImageMagick, Little CMS e ExifTool também não estão disponíveis.
- A instalação global pelo Chocolatey falhou por permissões/lock em `C:\ProgramData\chocolatey`.
- O terminal reporta 0 GB livres no C:, apesar de o usuário informar 36 GB; essa divergência precisa ser resolvida antes de downloads e processamento.
- O perfil CMYK da gráfica não foi informado.

### Critério de conclusão

Documentação atualizada, estado real registrado, bloqueios explícitos e plano validável.

## Fase 1 — Ambiente e dependências

**Status:** concluída em 24/11/2026 (Python 3.14.5, Pillow 12.3, OpenCV 5.0, NumPy 2.5; 37 GB livres no C:). Os bloqueios da Fase 0 sobre dependências e disco foram resolvidos.  
**Prioridade:** alta.

### Feito em 24/11/2026

- Simulação com 5 fotos: 5 s/foto em média.
- Corrigidos três bugs, cada um com um teste novo (10 testes passam):
  - crédito com acento corrompido (`MoisÃ©s` → `MOISÉS`): campo EXIF gravado em UTF-8 e lido como latin-1;
  - hífen existente reformatado (`SCS-UFF` virava `SCS - UFF`);
  - `FOTO 06.jpeg` não casava com o registro `6`, porque o zero à esquerda não era ignorado.
- Apenas 17 de 172 arquivos têm "Autores" no Windows; os demais recebem `AUTOR NÃO INFORMADO`.
- Registro `eq1` ("foto de equipe, fora da numeração") sem arquivo correspondente: decisão editorial pendente.
- Simulação completa (CMYK genérico, sem gravar imagens): 95 registros, 94 simulados, 1 ausente (`eq1`), 0 falhas. Todos os formatos abriram, inclusive HEIC, WebP e TIFF. Só 4 das 95 fotos da planilha têm autor no EXIF (69, 10, 163, 119).
- **Decisão do usuário (24/11/2026):** incluir no lote todos os arquivos de `IMAGENS`, não só os da planilha. São 77 extras, entre eles as fotos com crédito de João Fanara (5, 117, 160, 161, 161 A). Os extras mantêm as dimensões originais por não terem tamanho impresso, recebem o mesmo tratamento, crédito e CMYK, e aparecem no relatório com `origem = fora da planilha`. Arquivos sem número (`DSC08512`, cópia do WhatsApp, `Gemini_Generated_Image…`) mantêm o nome original antes do crédito.
- O JPEG final passou a gravar a resolução física (`--dpi`, padrão 300).
- FOTO 158 existe em `.jpeg` e `.png`: o script usa a maior.
- Instalado `pillow-heif`: os 6 HEIC (22, 65, 70, 114, 143, 144) abrem. Eles estavam fora da planilha e não tinham sido testados antes.
- **Bug grave corrigido:** o padrão `Crédito:` gravava a imagem num fluxo oculto do NTFS e deixava um arquivo visível de 0 bytes. O nome passou a ser `FOTO N - Crédito - AUTOR.jpg`, com teste de integração ponta a ponta.
- Amostras de revisão em `AMOSTRAS_TESTE/` (CMYK genérico, não servem para a gráfica). O usuário aprovou o resultado das fotos 107 e 117.

### Objetivo

Disponibilizar Pillow, OpenCV e NumPy para o script Python. ImageMagick, Little CMS e ExifTool permanecem alternativas externas; o script usa `ImageCms` para ICC e Pillow para EXIF quando as dependências Python estiverem instaladas.

### Próximas ações

1. Confirmar o espaço livre visível para o processo.
2. Instalar `requirements.txt` sem modificar `IMAGENS`.
3. Verificar `Pillow`, `cv2`, `numpy` e suporte ICC.
4. Executar teste de abertura em JPEG, PNG, TIFF, HEIC e WebP.

### Testes

- Smoke test dos executáveis.
- `identify -verbose` ou equivalente para modo e perfil.
- Leitura do autor em uma amostra com EXIF e outra sem EXIF.

### Critério de conclusão

As dependências Python executam localmente, os formatos necessários abrem ou têm limitação registrada, e o teste de ICC CMYK passa.

## Fase 2 — Manifesto e resolução de arquivos

**Status:** concluída em 24/11/2026: 94 dos 95 registros casados com arquivo; `eq1` ignorado por decisão editorial (`não aplicável`); 77 arquivos fora da planilha incluídos no lote.  
**Prioridade:** alta.

### Objetivo

Transformar os 95 registros em manifesto determinístico com arquivo, autor, dimensões planejadas, uso e status.

### Critério de conclusão

Todos os registros têm correspondência ou motivo de ausência, sem modificar a planilha ou os originais.

## Fase 3 — Tratamento RGB e exportação piloto

**Status:** em andamento. Amostras em `AMOSTRAS_TESTE/` (JPG, PNG, WebP, TIF; HEIC abre). O usuário aprovou o resultado das fotos 107 e 117. Falta a prova com o perfil ICC da gráfica.  
**Prioridade:** alta.

### Objetivo

Processar uma amostra representativa com parâmetros conservadores e obter aprovação técnica antes do lote.

### Amostra mínima

- uma foto crítica de baixa resolução;
- uma foto limítrofe;
- uma foto JPEG grande;
- uma PNG;
- um TIFF;
- um HEIC ou WebP, se o codec estiver disponível.

### Critério de conclusão

Amostras abríveis, sem alteração dos originais, com dimensões corretas, provas geradas e parâmetros registrados.

## Fase 3b — Artefatos de JPEG e aberração cromática

**Status:** concluída em 24/11/2026. Piloto na GPU (RTX 3050): cerca de 2 s por megapixel, ~26 min para os 879 MP do lote. O usuário decidiu aplicar o FBCNN em todas as fotos.

- **FBCNN** (ICCV 2021, Apache 2.0) remove artefatos de JPEG na resolução original, antes da ampliação. Nos testes sintéticos, melhora a imagem comprimida com qualidade 20 e os blocos não deixam emenda. No piloto, as fotos 107 e 117 melhoraram de forma visível (letreiro mais limpo, azulejos menos manchados); as fotos com qualidade estimada 96 quase não mudam.
- **Clarity-upscaler avaliado e descartado:** é Stable Diffusion com 35% de redesenho e inventa detalhes (rostos, letreiros), o que não serve para fotos documentais com crédito. O passo de ampliação dele (4x-UltraSharp, família ESRGAN) é candidato a substituir o Lanczos.
- **Aberração lateral:** ligada. Detectada em 4 de 172 fotos (3, 69, 81 e 133), com desvios de 0,05 a 0,1%.
- **Franja roxa:** desligada por padrão (`--defringe`). A primeira versão mexia em até 21% dos pixels (o telão violeta da FOTO 110). Depois de exigir luz estourada por perto, caiu para 0,1 a 1,4%, mas ainda pega molduras de painéis solares (FOTO 68).

## Fase 4 — Lote CMYK e créditos

**Status:** pendente.  
**Prioridade:** alta.

### Objetivo

Processar todos os itens elegíveis, converter para o perfil ICC aprovado e nomear com crédito EXIF ou `AUTOR NÃO INFORMADO`.

### Dependências

- Fase 1 concluída.
- Fase 2 concluída.
- Perfil CMYK confirmado pela gráfica.
- Decisão sobre JPEG versus TIFF.

### Critério de conclusão

Cada saída tem validação técnica e o relatório não contém falhas silenciosas.

## Fase 5 — Revisão e quality gate

**Status:** pendente.  
**Prioridade:** alta.

### Objetivo

Gerar provas em 100% e no tamanho físico final, revisar visualmente e consolidar o relatório.

### Verificações

- abertura de todos os arquivos;
- modo CMYK;
- perfil ICC;
- resolução e dimensão;
- nomes e créditos;
- correspondência com a planilha;
- presença de artefatos introduzidos pelo tratamento;
- preservação dos originais.

### Critério de conclusão

Todos os critérios de aceitação do `REQUIREMENTS.md` atendidos ou explicitamente marcados como exceção editorial.

## Fase 6 — Entrega

**Status:** não iniciada.  
**Prioridade:** média.

### Saídas esperadas

- `SAIDA_CMYK/`
- `PROVAS_100/`
- `PROVAS_TAMANHO_FINAL/`
- `RELATORIO/relatorio_processamento.csv`
- `RELATORIO/relatorio_processamento.md`
- script de execução e instruções de retomada

## Decisões do usuário (24/11/2026)

- **`eq1` ignorado:** sai no relatório como `não aplicável` (opção `--ignorar`, padrão `eq1`).
- **Créditos definitivos:** só os que estão no EXIF; as demais fotos ficam com `AUTOR NÃO INFORMADO`.
- **Todas as fotos de `IMAGENS` entram no lote**, inclusive as fora da planilha.
- **FBCNN em todas as fotos.**
- **Balanço de branco limitado a ±10% por canal.** O primeiro lote FOGRA39 passou no validador técnico, mas a revisão visual mostrou que o gray-world sem limite estragava fotos com cor dominante: na FOTO 110 (palco azul) o texto branco ficou amarelo, e na FOTO 33 o vermelho foi multiplicado por 6. Havia 15 fotos com correção acima de 30%. Com o limite, a 110 e a 107 ficaram corretas. A 33 (mapa digital) ficou menos saturada, em parte pelo limite de gama do CMYK. O lote foi regerado. A regeração foi interrompida às 18:24 pelo reinício do app; as 8 fotos que faltaram (9, 36, 83, 88, 89, 90, 91 e Gemini) foram regeradas à parte, e o validador passou nas 170.
- **Sem balanço de branco nas fotos 33, 66 e 97** (`--sem-balanco`, com esse padrão). A 33 (mapa) e a 97 (cartaz da SBPC) são ilustrações, e na 66 o limite de 10% deixava a pele rosada. Depois da mudança, a pele da 66 voltou ao natural e o laranja da 97 ficou próximo do original. A 33 segue mais escura que o original: o azul-marinho e o ciano luminoso ficam fora da gama do CMYK, e nenhum ajuste de cor resolve isso.
- **Tamanho pela diagramação (pedido do usuário, via sessão do livro):** a diagramação amplia e recorta várias fotos sangradas, e 41 delas ficavam abaixo de 240 ppi no tamanho real de uso (a pior, FOTO 116, com 135 ppi). O arquivo `tamanhos_diagramacao.csv` (`foto,lado_maior_px`) foi gerado de `PROJETO_LIVRO/provas/fotos.csv`, usando o maior quadro de cada foto. O pipeline lê esse arquivo (`--tamanhos`), amplia a foto inteira sem cortar e nunca reduz. As 41 fotos e a FOTO 96 foram regeradas, e as linhas delas no relatório foram atualizadas.
- **FOTO 96 sem balanço de branco:** é uma ilustração (a planta do Centro de Inovação Arariboia Tecno), e o balanço escurecia a fachada.
- A sessão do projeto do livro (`PROJETO_LIVRO`) lê `SAIDA_CMYK` e o relatório. Ela é avisada antes e depois de qualquer regravação.
- **`Cópia de WhatsApp Image 2026-11-14 at 20.43.19 (1).jpeg` retirada de `IMAGENS` pelo usuário, de propósito.** A pasta agora tem 171 arquivos, e a FOTO 158 tem duas versões (usa-se a maior). Simulação completa: 170 tratadas, 0 falhas.
- **Perfil ICC: Coated FOGRA39 (ISO 12647-2:2004)**, de `C:\Program Files (x86)\Common Files\Adobe\Color\Profiles\Recommended\CoatedFOGRA39.icc`. A gráfica não deve enviar perfil. A ordem de serviço indica miolo em Couché Matte 150 g e revestimento em Couché Brilho 150 g, ambos 4 cores; o FOGRA39 cobre couché brilho e fosco. Na FOTO 107, o CMYK genérico do Pillow saía sem preto (K = 0) e apagado, enquanto o FOGRA39 ficou fiel ao original (comparação em `AMOSTRAS_TESTE/CMYK genérico x ISO - FOTO 107.jpg`). Se a gráfica pedir outro perfil, basta rodar de novo com `--cmyk-profile`.

## Decisões pendentes

- Formato final obrigatório (o padrão atual é JPEG).
- Permissão para corte ou apenas preservação de proporção (o padrão atual é preservar).
- Tratamento de substitutas das fotos 113 e 139.

## Quality gate atual

**Resultado:** aprovado para simulação; bloqueado para entrega. Os testes automatizados passam (dependências, HEIC, nome de arquivo válido no Windows, CMYK, dpi, FBCNN e aberração). A execução real depende só do perfil ICC. Nenhum arquivo final existe ainda.
