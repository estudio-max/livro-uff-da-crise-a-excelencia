# Arquitetura — Pipeline local de tratamento de fotos

## Arquitetura existente hoje

O diretório é um conjunto de dados, não uma aplicação implementada. A estrutura observada é:

```text
.
├── Fotos_baixa_resolucao (1).xlsx
└── IMAGENS/
    └── 172 arquivos em formatos mistos
```

Existe agora um script Python (`foto_pipeline.py`), um `requirements.txt`, um README operacional e testes unitários. Pillow, OpenCV, NumPy, ImageMagick, Little CMS e ExifTool ainda não estão disponíveis no ambiente. O Photoshop está instalado, mas não será usado. A tentativa de instalação pelo Chocolatey falhou por bloqueio de permissões/lock no diretório global. O comando `convert.exe` encontrado é o utilitário nativo do Windows, não o ImageMagick.

## Arquitetura proposta

O fluxo será um pipeline local, determinístico e em camadas:

```mermaid
flowchart LR
    A[Planilha XLSX] --> B[Leitor de relação]
    I[IMAGENS originais] --> C[Localizador e leitor EXIF]
    B --> C
    C --> D[Decisão de dimensão e nome]
    D --> E[Tratamento RGB conservador]
    E --> F[Redimensionamento e nitidez]
    F --> G[Conversão ICC via Little CMS]
    G --> H[Exportação CMYK]
    H --> J[Validador técnico]
    H --> K[Provas 100% e tamanho físico]
    J --> L[Relatório]
    K --> L
```

### Componentes planejados

- **Leitor de planilha:** PowerShell com leitura XML do XLSX ou biblioteca local equivalente. Deve produzir uma representação interna dos 95 registros.
- **Localizador:** resolve nomes como `FOTO 107`, `FOTO 94A`, `FOTO 161 A` e extensões variadas sem depender de uma única extensão.
- **Leitor EXIF:** ExifTool, consultando prioritariamente `Authors`, `Author`, `Artist`, `Credit` e campos equivalentes. O valor ausente vira `AUTOR NÃO INFORMADO`.
- **Motor de pixels atual:** OpenCV, com Pillow para decodificação, orientação EXIF, conversão e exportação. A instalação de Pillow/OpenCV/NumPy ainda é pré-requisito.
- **Gerenciamento de cor:** `PIL.ImageCms` com perfil CMYK fornecido pela produção gráfica. O script recusa CMYK genérico por padrão.
- **Orquestrador atual:** `foto_pipeline.py`, com modo de simulação, processamento incremental por manifesto, logs CSV e tratamento de erro por arquivo.
- **Validador:** identifica modo, perfil, dpi, dimensão, formato, nome, abertura e correspondência com a planilha.
- **Saídas:** `SAIDA_CMYK/`, `PROVAS_100/`, `PROVAS_TAMANHO_FINAL/` e `RELATORIO/`. Essas pastas ainda não existem.

## Fluxo de dados

1. Ler a planilha sem modificá-la.
2. Resolver o arquivo de cada registro e registrar ausências.
3. Extrair o crédito e normalizar o nome para o padrão Windows.
4. Abrir a imagem em RGB/alta profundidade quando suportado.
5. Aplicar correções técnicas conservadoras.
6. Redimensionar somente se necessário, preservando proporção.
7. Aplicar nitidez no tamanho de saída.
8. Converter para o perfil ICC CMYK aprovado.
9. Exportar em arquivo novo.
10. Validar e criar provas.
11. Atualizar o relatório com sucesso ou erro por item.

## Segurança e preservação

- O diretório `IMAGENS` é somente leitura lógica para o pipeline.
- Os nomes de saída nunca devem apontar para a mesma extensão/caminho do original.
- Os arquivos de origem não serão apagados, renomeados ou regravados.
- O pipeline deve rejeitar caminhos fora da pasta do projeto e caracteres de controle nos nomes.
- Logs não devem registrar dados além de nomes de arquivos, metadados técnicos e mensagens de erro necessárias.

## Testes e quality gate

Os testes unitários das regras puras estão implementados em `tests/test_foto_pipeline.py`: parsing de dimensão, fallback de crédito, sanitização de nome, resolução de sufixos, indexação case-insensitive e cálculo de tamanho. Eles passam com `python -m unittest discover -s tests -v`. Ainda faltam testes de integração com Pillow/OpenCV, perfil ICC e cada formato de imagem.

O quality gate bloqueia a fase de entrega se ocorrer qualquer um destes casos: original alterado, saída sem CMYK, perfil ICC ausente ou incorreto, imagem não abrível, dimensão fora do limite, nome sem crédito, registro sem status ou falha silenciosa.

## Trade-offs e débitos técnicos

- ImageMagick é mais simples de automatizar; libvips tende a usar menos memória. A decisão deve ser tomada após os binários rodarem localmente.
- O campo “tamanho impresso” não define corte. O comportamento seguro é preservar a proporção.
- Correção automática não substitui decisão editorial em imagens críticas; por isso as provas são obrigatórias.
- HEIC pode exigir codec adicional. Se o binário não abrir algum HEIC, o relatório deve indicar o arquivo e não convertê-lo silenciosamente.
