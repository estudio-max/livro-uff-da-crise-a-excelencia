# Pipeline Python de tratamento de fotos

Alternativa local ao ImageMagick usando Pillow, OpenCV e NumPy. O pipeline é reversível: nunca grava em `IMAGENS`.

## Instalação

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

O script não inclui um perfil CMYK. É necessário receber o ICC aprovado pela gráfica, por exemplo `ISOcoated_v2_300_eci.icc`.

## Testes

```powershell
python -m unittest discover -s tests -v
```

## Simulação

A simulação lê a planilha, localiza arquivos, lê autores e gera apenas o relatório, sem escrever imagens:

```powershell
python foto_pipeline.py --cmyk-profile C:\caminho\perfil-grafica.icc
```

Para testar poucos arquivos:

```powershell
python foto_pipeline.py --limit 3 --cmyk-profile C:\caminho\perfil-grafica.icc
```

## Execução real

Somente após validar a simulação e o perfil:

```powershell
python foto_pipeline.py --execute --cmyk-profile C:\caminho\perfil-grafica.icc
```

As saídas vão para `SAIDA_CMYK` e o relatório para `RELATORIO/relatorio_processamento.csv`.

## Regra de CMYK

Por padrão, o script recusa converter sem perfil ICC. A opção `--allow-generic-cmyk` existe apenas para teste técnico e não deve ser usada para a entrega gráfica: ela gera CMYK sem preto (K = 0) e as fotos saem apagadas.

Perfil adotado para este livro (couché matte e brilho 150 g):

```powershell
python foto_pipeline.py --execute --cmyk-profile "C:\Program Files (x86)\Common Files\Adobe\Color\Profiles\Recommended\CoatedFOGRA39.icc"
```

## Tratamento aplicado (nesta ordem)

Na resolução original:

1. orientação EXIF;
2. remoção de artefatos de JPEG com o modelo FBCNN (desligue com `--sem-artefatos`). A qualidade JPEG estimada vai para a coluna `qualidade_jpeg` do relatório;
3. correção de aberração cromática lateral, só quando detectada. As escalas aplicadas vão para a coluna `aberracao`;
4. franja roxa junto a luz estourada, **só com `--defringe`**. É experimental: no teste com as fotos reais ainda marcava molduras de painéis solares, então revise o resultado.

Depois:

5. ampliação Lanczos, somente quando o tamanho impresso exigir. Vale o maior entre o tamanho da planilha e o de `tamanhos_diagramacao.csv` (`--tamanhos`), que traz o lado maior em pixels que a diagramação exige a 300 ppi;
6. balanço de branco gray-world limitado a ±10% por canal (sem o limite, cenas com cor dominante eram "corrigidas" para a cor oposta), ajuste de faixa tonal (percentis 1–99), redução de ruído, filtro bilateral leve e nitidez unsharp;
7. conversão ICC para CMYK, JPEG com perfil incorporado e resolução em dpi (`--dpi`, padrão 300).

## Modelo FBCNN (artefatos de JPEG)

Fica em `modelos/fbcnn/`:

- `fbcnn_color.pth`: pesos da release v1.0 de https://github.com/jiaxi-jiang/FBCNN, licença Apache 2.0, SHA-256 `8b0e4ef23d59cf7ac934a342cb31a17619e4fa4a0b3374a9d78c5174312387e8`;
- `network_fbcnn.py`: arquitetura copiada do mesmo repositório, sem o `import torchvision`, que não era usado.

Os pesos são carregados com `weights_only=True`. Com o PyTorch para CUDA instalado, o modelo usa a placa NVIDIA; sem ele, roda na CPU, bem mais devagar:

```powershell
python -m pip install --force-reinstall --no-deps torch --index-url https://download.pytorch.org/whl/cu128
```

## Formatos

HEIC depende do `pillow-heif`. Arquivos que não abrirem entram no relatório como `falha`.
