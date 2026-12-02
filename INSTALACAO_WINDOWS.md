# Instalação no Windows e geração do PDF de impressão

Livro "Da crise à excelência" (UFF 2018–2026). Este guia leva um Windows 10/11 limpo até o PDF de impressão, igual ao da máquina original.

> **Quem só quer imprimir não precisa instalar nada.** O PDF final, `livro_impressao_cmyk.pdf` (PDF/X-4, CMYK Coated FOGRA39, 230×230 mm, sangria de 3 mm, marcas de corte), está pronto na página **Releases** do repositório: https://github.com/estudio-max/livro-uff-da-crise-a-excelencia/releases. Baixe e mande para a gráfica. O resto deste guia é só para quem precisa refazer o PDF.

## Formato

- Miolo de 230×230 mm (a boneca de 200 mm ampliada 15% por igual).
- Sangria de 3 mm, páginas espelhadas, 244 páginas.

## Programas e versões

| Programa | Versão |
|---|---|
| Git for Windows (inclui Git LFS 3.7) | 2.54 |
| Python 64-bit (python.org) | 3.14.5 |
| DesignCraft portátil, Windows x64 | 0.21.1 |
| Perfil de cor `CoatedFOGRA39.icc` | Adobe ICC Profiles |

## 1. Instalar o Git

Baixe o Git for Windows 2.54 em https://git-scm.com/download/win e instale com as opções padrão. O Git LFS já vem junto. Abra o PowerShell e ative o LFS uma única vez:

```powershell
git lfs install
```

## 2. Instalar o Python

Baixe o Python 3.14.5 (64-bit) em https://www.python.org/downloads/windows/. No instalador, **marque "Add python.exe to PATH"** antes de instalar. Confira:

```powershell
python --version
```

## 3. Baixar o repositório

Escolha uma pasta fora do OneDrive (caminhos com espaços e acentos funcionam, mas evite o OneDrive). O clone baixa cerca de 1,6 GB, porque as fotos vêm por Git LFS.

```powershell
git clone https://github.com/estudio-max/livro-uff-da-crise-a-excelencia.git
```

```powershell
cd livro-uff-da-crise-a-excelencia
```

## 4. Instalar o DesignCraft 0.21.1 (portátil)

O DesignCraft é livre (MIT/Apache-2.0): https://getartcraft.com/apps/designcraft.

1. Na página Releases do repositório, baixe o anexo `DesignCraft-0.21.1-windows-x64-portable.zip` (SHA-256 `491d390061553b75593bf6f20c88baf2b13d056983d649a757c0f7d19448f8ca`) para a pasta Downloads.
2. Extraia para a pasta do programa (o zip já traz a subpasta `designcraft-0.21.1-windows-x64-portable`):

```powershell
Expand-Archive "$env:USERPROFILE\Downloads\DesignCraft-0.21.1-windows-x64-portable.zip" -DestinationPath "$env:LOCALAPPDATA\Programs\DesignCraft-0.21.1"
```

   Deve existir exatamente este arquivo (é o caminho que o script procura):

```
%LOCALAPPDATA%\Programs\DesignCraft-0.21.1\designcraft-0.21.1-windows-x64-portable\designcraft-cli.exe
```

Para conferir:

```powershell
Test-Path "$env:LOCALAPPDATA\Programs\DesignCraft-0.21.1\designcraft-0.21.1-windows-x64-portable\designcraft-cli.exe"
```

O resultado deve ser `True`.

## 5. Instalar o perfil de cor CMYK

O arquivo é `CoatedFOGRA39.icc`, dos perfis ICC gratuitos da Adobe ("Adobe ICC Profiles" para Windows, no site da Adobe). Ele precisa ficar em:

```
C:\Program Files (x86)\Common Files\Adobe\Color\Profiles\Recommended\CoatedFOGRA39.icc
```

Se o Acrobat ou o Photoshop já estiver instalado, normalmente o arquivo já existe. Confira:

```powershell
Test-Path "C:\Program Files (x86)\Common Files\Adobe\Color\Profiles\Recommended\CoatedFOGRA39.icc"
```

Alternativa: deixar o .icc em qualquer pasta e apontar a variável de ambiente `LIVRO_PERFIL_CMYK` para o caminho completo (vale só para a janela atual do PowerShell):

```powershell
$env:LIVRO_PERFIL_CMYK = "C:\caminho\CoatedFOGRA39.icc"
```

**Sem o perfil, as cores saem em RGB e o PDF não serve para a gráfica.**

## 6. Instalar os pacotes Python

Na raiz do repositório:

```powershell
python -m pip install -r requirements-livro.txt
```

O arquivo fixa PyMuPDF 1.27.2.3, Pillow 12.2.0, pillow-heif 1.8.1, numpy 2.4.6, opencv-python 5.0.0.93, lxml 6.1.1, python-docx 1.2.0 e pytest 9.1.1.

O `requirements.txt` antigo (com torch) é só da frente de tratamento de fotos (`foto_pipeline.py`, ver `README_PIPELINE.md`) e **não é necessário** para gerar o livro.

## 7. Fontes

Não é preciso instalar fontes no Windows. A Libre Franklin (OFL) vem no repositório, em `PROJETO_LIVRO\designcraft\Document Fonts`, e o DesignCraft a carrega sozinho. A Source Serif 4 já vem com o DesignCraft.

## 8. Rodar os testes

Entre na pasta do projeto:

```powershell
cd PROJETO_LIVRO
```

```powershell
python -m pytest tests -q
```

Todos os testes devem passar.

## 9. Gerar o livro e o PDF

Gera o livro inteiro e o PDF. Demora.

```powershell
python gerar_designcraft.py
```

Saídas:

- `designcraft\livro.designcraft`: o projeto do livro.
- `provas\livro_impressao_cmyk.pdf`: o PDF de impressão.
- `provas\pagNNN.png`: um PNG por página.
- `provas\fotos.csv`: qual foto entrou em cada quadro e por quê.
- `provas\revisao_aplicada.csv`: relatório das correções de texto aplicadas.
- `provas\comparacao.csv`: comparação de cada página com a boneca.

Para refazer só o PDF, sem remontar o livro:

```powershell
python gerar_designcraft.py --so-provas
```

Para gerar só um trecho (por exemplo, os fólios 24 e 25):

```powershell
python gerar_designcraft.py --folios 24-25
```

## 10. Conferir o resultado

Ao final, o script deve imprimir estas duas linhas:

- `validate-pdf x4: ok`
- `cores fora de CMYK no PDF: nenhuma`

Se aparecer qualquer outra coisa, não envie o PDF para a gráfica. Veja "Problemas comuns".

## Abrir o projeto para ajustes manuais

Abra o `designcraft.exe`, na pasta do DesignCraft, e carregue `PROJETO_LIVRO\designcraft\livro.designcraft`. A camada "Boneca (referência)" fica oculta e não imprime.

## Revisão de texto

As alterações do revisor estão em `REVISAO\alteracoes.json` (extraídas do .docx de revisão, que não vai no repositório). Os ajustes conferidos à mão estão em `REVISAO\ajustes_manuais.json`. O gerador aplica os dois e grava o relatório `provas\revisao_aplicada.csv`.

## Problemas comuns

| Sintoma | Causa e solução |
|---|---|
| "designcraft-cli não encontrado" | Caminho do DesignCraft errado. Refaça o passo 4 e confira com `Test-Path`. |
| Fotos aparecendo como arquivos pequenos de texto | O clone foi feito sem `git lfs install`. Rode `git lfs install` e depois `git lfs pull`. |
| Cores em RGB, aviso de perfil | Perfil `CoatedFOGRA39.icc` ausente. Refaça o passo 5. |
| Erro em pasta com espaços ou acentos | Funciona, mas evite OneDrive. Se persistir, clone em `C:\livro`. |

## Para a gráfica

| Item | Especificação |
|---|---|
| Arquivo | `livro_impressao_cmyk.pdf` |
| Formato do miolo | 230 × 230 mm |
| Sangria | 3 mm |
| Marcas de corte | Sim |
| Padrão PDF | PDF/X-4 |
| Condição de cor | CMYK, Coated FOGRA39 |
| Número de páginas | 244 (páginas espelhadas) |

Notas para confirmar com a gráfica:

- Se ela aceita PDF/X-4. Se exigir PDF/X-1a, o achatamento de transparências pode ser feito no RIP dela.
- Se ela aceita o texto em grafite de 4 cores (ver `PROJETO_LIVRO\design\projeto-grafico.md`).
