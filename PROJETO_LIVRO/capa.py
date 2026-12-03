#!/usr/bin/env python3
"""Remonta as capas do livro no DesignCraft em capa dura (revestimento 528 × 270 mm) e exporta PDF/X-4 em CMYK.

As capas vêm da boneca (PDF de 415×200 mm, lombada entre x=200 e x=215; ver dados/). Aqui cada medida passa de
"mm da boneca" para mm reais: cada painel é ampliado 15% (como o miolo) e a lombada ganha a largura LOMBADA.
  1. designcraft/semente_capa.designcraft   documento vazio de uma página (fontes do documento só carregam por --in)
  2. designcraft/capa_*.dcs                 script: cores, estilos, fundos, imagens, fio, lombada e textos
  3. designcraft/capa_*.designcraft         o projeto; provas/ traz o PDF/X-4 CMYK e o PNG de cada capa

Uso: python capa.py [--so externa|interna]
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageFont

import extrair as ex
import gerar_designcraft as g

RAIZ, DC = g.RAIZ, g.DC
# Capa dura, pelo orçamento da gráfica (03/12/2026): revestimento 528 × 270 mm, papelão 235 × 235 mm, lombada 18 mm.
# A conta fecha com dobra de 17,5 mm e canaleta de 2,5 mm de cada lado da lombada:
# 17,5 + 235 + 2,5 + 18 + 2,5 + 235 + 17,5 = 528 e 17,5 + 235 + 17,5 = 270. Confirmar com o gabarito da gráfica.
TABUA = 235.0  # papelão (mm)
LOMBADA_LIVRO = 18.0
CANALETA = 2.5
DOBRA = 17.5  # revestimento que dobra para dentro do papelão: faz o papel da sangria
PT0 = g.PT0
AMP = TABUA / 200  # o desenho da boneca (200 mm) ocupa a tábua inteira
LOMBADA = LOMBADA_LIVRO + 2 * CANALETA  # espaço entre as tábuas
PAINEL = TABUA
LARGURA = 2 * PAINEL + LOMBADA
ALTURA = TABUA
SANGRIA = DOBRA
COBRIR_QUINA = 8.0  # as fotos dos painéis passam este tanto da borda do papelão (cobrem a quina e a dobra visível)
FOTO_4CAPA = RAIZ.parent / "IMAGENS" / "IACS 1.jpeg"
LOGO_4CAPA_SOBE = 40.0  # mm: o logo da 4ª capa sobe para dar lugar à foto
BONECA_LOMBADA = (200.0, 215.0)  # limites da lombada na boneca (mm)
AZUL = "#14284b"
CORES_LOGO = {"claro": "#ffffff", "fundo": AZUL}

# lombada: dois trechos na mesma linha (medidos no PDF original, mm da boneca)
TITULO_LOMBADA = "Da crise à excelência"
SUBTITULO_LOMBADA = "REALIZAÇÕES DA GESTÃO UFF 2018–2026"
TEXTO_LOMBADA = f"{TITULO_LOMBADA}   {SUBTITULO_LOMBADA}"
LOMBADA_SUBTITULO_Y = (89.3, 152.0)
LOMBADA_CENTRO_Y = (47.1 + 152.0) / 2
CORPO_TITULO_LOMBADA, CORPO_SUBTITULO_LOMBADA, COR_SUBTITULO_LOMBADA = 10.88, 6.93, "#c8d0da"
ESTILO_LOMBADA, ESTILO_TITULO_LOMBADA = "Lombada · subtítulo", "Lombada · título serifado"


# ---------------------------------------------------------------- geometria

def mapear_x(x: float, zona: str | None = None) -> float:
    """x da boneca (mm) -> x real (mm). Zonas: 'esq' (painel até x=200), 'lombada' (200 a 215) e 'dir' (a
    partir de 215). Sem `zona`, ela vem do próprio x; com `zona`, a fórmula do painel vale além da borda
    (imagens que passam por baixo da lombada)."""
    zona = zona or ("esq" if x <= BONECA_LOMBADA[0] else "lombada" if x <= BONECA_LOMBADA[1] else "dir")
    if zona == "esq":
        return x * AMP
    if zona == "lombada":
        return PAINEL + (x - BONECA_LOMBADA[0]) * LOMBADA / (BONECA_LOMBADA[1] - BONECA_LOMBADA[0])
    return PAINEL + LOMBADA + (x - BONECA_LOMBADA[1]) * AMP


def zona_de(x0: float, x1: float) -> str:
    """Zona de um objeto pela posição do seu centro."""
    centro = (x0 + x1) / 2
    return "esq" if centro < BONECA_LOMBADA[0] else "lombada" if centro <= BONECA_LOMBADA[1] else "dir"


def mapear_caixa(c: list[float], zona: str | None = None) -> list[float]:
    """[x0, y0, x1, y1] da boneca -> mm reais, tudo pela mesma zona (a do centro, se não for dada)."""
    zona = zona or zona_de(c[0], c[2])
    return [mapear_x(c[0], zona), c[1] * AMP, mapear_x(c[2], zona), c[3] * AMP]


def recortar_quadro(q: list[float], zona: str) -> list[float]:
    """Quadro (mm reais) que não passa da borda do painel com a lombada, nem da sangria do lado de fora."""
    x0, y0, x1, y1 = q
    esq, dir_ = (-SANGRIA, PAINEL) if zona == "esq" else (PAINEL + LOMBADA, LARGURA + SANGRIA)
    return [max(x0, esq), max(y0, -SANGRIA), min(x1, dir_), min(y1, ALTURA + SANGRIA)]


def ultimos_retangulos(formas: list[dict]) -> list[dict]:
    """O navegador desenhou a mesma área várias vezes (cinza, creme, azul): vale o de cima. Descarta o
    retângulo totalmente coberto por um desenhado depois (tolerância de 0,5 mm), mantendo a ordem."""
    def caixa(f):
        return [float(f[k]) for k in ("x0", "y0", "x1", "y1")]

    def coberto(a, b):
        return b[0] <= a[0] + 0.5 and b[1] <= a[1] + 0.5 and b[2] >= a[2] - 0.5 and b[3] >= a[3] - 0.5

    return [f for i, f in enumerate(formas) if not any(coberto(caixa(f), caixa(p)) for p in formas[i + 1:])]


def e_lombada(f: dict) -> bool:
    """Retângulo alto e estreito entre as dobras: o fundo da lombada."""
    x0, y0, x1, y1 = (float(f[k]) for k in ("x0", "y0", "x1", "y1"))
    return x0 >= BONECA_LOMBADA[0] - 1 and x1 <= BONECA_LOMBADA[1] + 0.5 and y1 - y0 > 150


def deslocamento_utf8(texto: str, trecho: str) -> tuple[int, int]:
    """Posição do trecho no texto em bytes UTF-8, que é como o DesignCraft conta em text.select."""
    i = texto.index(trecho)
    return len(texto[:i].encode()), len(texto[:i + len(trecho)].encode())


def entreletra_lombada() -> int:
    """Entreletra (1/1000 em) do subtítulo da lombada: largura natural da Libre Franklin Regular contra o trecho
    medido no original (de y=89,3 a y=152,0 mm da boneca)."""
    natural = ImageFont.truetype(str(g.FONTES / "LibreFranklin-Regular.ttf"), 1000).getlength(SUBTITULO_LOMBADA) \
        * CORPO_SUBTITULO_LOMBADA / 1000
    medido = (LOMBADA_SUBTITULO_Y[1] - LOMBADA_SUBTITULO_Y[0]) * PT0
    return round((medido - natural) / len(SUBTITULO_LOMBADA) / CORPO_SUBTITULO_LOMBADA * 1000 / 5) * 5


# ---------------------------------------------------------------- dados e imagens

# Pedidos de 03/12/2026. Título da 1ª capa 30% maior: cresce para cima a partir da base de "à excelência", e o fio
# dourado sobe junto. Foto IACS 1 na 4ª capa, em faixa de largura inteira no pé (a foto é panorâmica, 2048×988:
# esticada no painel quadrado perderia metade do prédio e ficaria com ~95 ppi).
AUMENTO_TITULO = 1.3


def ampliar_titulo(linhas: list[dict], formas: list[dict], fator: float = AUMENTO_TITULO) -> None:
    """Amplia as linhas de título da capa (papel titulo-capitulo) em torno da base da última, e sobe os fios que
    ficam logo acima delas pela mesma diferença."""
    tit = [l for l in linhas if l["papel"] == "titulo-capitulo"]
    if not tit:
        return
    base, topo = max(l["y1"] for l in tit), min(l["y0"] for l in tit)
    for l in tit:
        l["y0"], l["y1"] = base - (base - l["y0"]) * fator, base - (base - l["y1"]) * fator
        l["x1"] = l["x0"] + (l["x1"] - l["x0"]) * fator
        l["corpo"] = round(l["corpo"] * fator, 2)
    sobe = (base - topo) * (fator - 1)
    for f in formas:
        if float(f["x1"]) - float(f["x0"]) <= 100 and topo - 10 <= float(f["y0"]) < topo:
            f["y0"], f["y1"] = str(float(f["y0"]) - sobe), str(float(f["y1"]) - sobe)


def faixa_4capa(largura_px: int, altura_px: int) -> list[float]:
    """Caixa (mm reais) da foto da 4ª capa: largura inteira do painel esquerdo (da dobra até a lombada), no pé."""
    x0, x1 = -SANGRIA, PAINEL
    h = (x1 - x0) * altura_px / largura_px
    return [x0, ALTURA + SANGRIA - h, x1, ALTURA + SANGRIA]


def cobrir_painel(inteira: list[float], zona: str, d: float = COBRIR_QUINA) -> list[float]:
    """Amplia a imagem (em torno do centro, sem distorcer) até cobrir o painel e passar `d` mm das bordas de fora
    do papelão: a foto da boneca só ia 3 mm além do corte."""
    alvo = [-d, -d, PAINEL, ALTURA + d] if zona == "esq" else [PAINEL + LOMBADA, -d, LARGURA + d, ALTURA + d]
    x0, y0, x1, y1 = inteira
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    f = max(1.0, (cx - alvo[0]) / (cx - x0), (alvo[2] - cx) / (x1 - cx), (cy - alvo[1]) / (cy - y0), (alvo[3] - cy) / (y1 - cy))
    return [cx - (cx - x0) * f, cy - (cy - y0) * f, cx + (x1 - cx) * f, cy + (y1 - cy) * f]


def ler_csv(nome: str, doc: str) -> list[dict]:
    with (RAIZ / "dados" / nome).open(encoding="utf-8-sig") as f:
        return [r for r in csv.DictReader(f, delimiter=";") if r["doc"] == doc]


def ler_linhas(doc: str) -> list[dict]:
    with (RAIZ / "dados" / "linhas.jsonl").open(encoding="utf-8") as f:
        return [l for l in map(json.loads, f) if l["doc"] == doc]


def logo_na_lombada(origem: Path, pasta: Path = RAIZ / "imagens_cmyk") -> Path:
    """O logo da lombada é branco sobre preto (a máscara de transparência se perdeu na extração): usa a luminância
    como máscara e achata sobre o azul da lombada, já em CMYK."""
    from PIL import ImageCms
    destino = pasta / f"{origem.stem}_lombada.jpg"
    if not g.PERFIL_CMYK.exists():
        return origem
    pasta.mkdir(exist_ok=True)
    with Image.open(origem) as im:
        mascara = im.convert("L")
        fundo = Image.new("RGB", im.size, AZUL)
        fundo.paste(Image.new("RGB", im.size, "white"), mask=mascara)
        ImageCms.applyTransform(fundo, g._rgb_para_fogra39()).save(
            destino, "JPEG", quality=95, icc_profile=g.PERFIL_CMYK.read_bytes(), dpi=(300, 300))
    return destino


def imagem_da_capa(im: dict, tratadas: dict) -> tuple[Path, list[float]]:
    """Arquivo CMYK e caixa da imagem inteira (x0, y0, x1, y1 em mm da boneca). A foto da capa interna vem da
    foto tratada (alinhada pelo conteúdo); as demais são as imagens da boneca convertidas para CMYK."""
    if im["origem"] and im["confianca"] == "alta":
        f = g.escolher_foto(im, tratadas)
        x0, y0, w, h = f["caixa"]
        return (g.imagem_cmyk(f["caminho"]) if f["da_boneca"] else f["caminho"]), [x0, y0, x0 + w, y0 + h]
    x0, y0, w, h = (float(im[k]) for k in ("x0_mm", "y0_mm", "larg_mm", "alt_mm"))
    origem = RAIZ / "imagens" / im["arquivo"]
    return (logo_na_lombada(origem) if im["arquivo"] == "capa_externa_3.png" else g.imagem_cmyk(origem)), [x0, y0, x0 + w, y0 + h]


# ---------------------------------------------------------------- montagem

def pt(c: list[float]) -> list[float]:
    return [v * PT0 for v in c]


def nome_cor(h: str) -> str:
    return "[Paper]" if h == "#ffffff" else g.cor_nome(h)


def retangulo(s: g.Script, caixa: list[float], cor: str) -> None:
    q = s.add("frame.create", spread=0, rect=pt(caixa), shape="rectangle", content="unassigned")
    s.add("object.fill", swatch=nome_cor(cor), ids=[f"${q}.id"])


def imagem(s: g.Script, arquivo: Path, quadro: list[float], inteira: list[float]) -> None:
    """Imagem inteira na posição e escala da boneca; o quadro recorta."""
    q = s.add("frame.create", spread=0, rect=pt(quadro), content="graphic")
    s.add("file.place", path=arquivo.as_posix(), frame=f"${q}.id")
    x0, y0, x1, y1 = pt(inteira)
    s.add("transform.set", content=True, ids=[f"${q}.id"], ref=0, x=x0, y=y0, width=x1 - x0, height=y1 - y0)


def paragrafos(linhas: list[dict]) -> list[list[dict]]:
    out: list[list[dict]] = []
    for l in linhas:
        if out and ex.continua(out[-1][-1], l):
            out[-1].append(l)
        else:
            out.append([l])
    return out


def texto_comum(s: g.Script, ls: list[dict]) -> None:
    """Um quadro por parágrafo, no lugar da boneca; uma linha só acompanha o texto (largura e altura)."""
    k = (ls[0]["papel"], ls[0]["fonte"], ls[0]["corpo"], ls[0]["cor"])
    x0, y0 = min(l["x0"] for l in ls), min(l["y0"] for l in ls)
    x1, y1 = max(l["x1"] for l in ls), max(l["y1"] for l in ls)
    uma_linha = len(ls) == 1
    caixa = mapear_caixa([x0, y0, x1 + (1.5 if uma_linha else 8.0), y1 + max(2.0, 0.3 * (y1 - y0))])
    q = s.add("frame.create", spread=0, rect=pt(caixa), content="text", text="\n".join(l["texto"] for l in ls))
    s.add("selection.set", ids=[f"${q}.id"])
    s.add("style.paragraph.apply", name=g.estilo_nome(*k))
    opcoes = {"autoSize": "heightAndWidth", "noLineBreaks": True} if uma_linha else {"autoSize": "heightOnly"}
    s.add("object.textFrameOptions", ids=[f"${q}.id"], autoSizeReference="topLeft", **opcoes)


def lombada_texto(s: g.Script) -> None:
    """Texto vertical, lido de cima para baixo (giro de −90° como na faixa lateral ímpar do miolo): título
    serifado em branco e, depois de três espaços, o subtítulo espaçado, na mesma linha."""
    s.add("style.paragraph.create", name=ESTILO_LOMBADA, para={"align": "center"},
          chars={"fontFamily": "Libre Franklin", "fontStyle": "Regular", "size": round(CORPO_SUBTITULO_LOMBADA * AMP, 2),
                 "tracking": entreletra_lombada(), "fill": g.cor_nome(COR_SUBTITULO_LOMBADA),
                 "leading": {"kind": "points", "value": round(CORPO_TITULO_LOMBADA * AMP * 1.2, 1)}})
    s.add("style.character.create", name=ESTILO_TITULO_LOMBADA,
          chars={"fontFamily": "Source Serif 4", "fontStyle": "SemiBold", "size": round(CORPO_TITULO_LOMBADA * AMP, 2),
                 "tracking": 0, "fill": "[Paper]"})
    cx, cy = PAINEL + LOMBADA / 2, LOMBADA_CENTRO_Y * AMP
    q = s.add("frame.create", spread=0, rect=pt([cx - 80, cy - 5, cx + 80, cy + 5]), content="text", text=TEXTO_LOMBADA)
    s.add("selection.set", ids=[f"${q}.id"])
    s.add("style.paragraph.apply", name=ESTILO_LOMBADA)
    ini, fim = deslocamento_utf8(TEXTO_LOMBADA, TITULO_LOMBADA)
    s.add("text.select", story=f"${q}.story", anchor=ini, focus=fim)
    s.add("style.character.apply", name=ESTILO_TITULO_LOMBADA)
    s.add("object.textFrameOptions", ids=[f"${q}.id"], verticalJustification="center")
    s.add("transform.set", ids=[f"${q}.id"], rotation=-90, ref=4)


def montar(doc: str, tratadas: dict) -> g.Script:
    s = g.Script()
    s.add("prefs.set", typographersQuotes=False)
    s.add("selection.set", ids=[])
    s.add("object.stroke", swatch="[None]")
    s.add("layer.set", id=1, name="Capa")
    linhas = [l for l in ler_linhas(doc) if l["x1"] > BONECA_LOMBADA[1]]  # a linha da lombada é montada à mão
    formas = ultimos_retangulos(ler_csv("formas.csv", doc))
    imagens = ler_csv("imagens.csv", doc)
    if doc == "capa_externa":
        ampliar_titulo(linhas, formas)

    cores = {l["cor"] for l in linhas} | {f["cor"] for f in formas} | {AZUL, COR_SUBTITULO_LOMBADA}
    for c in sorted(cores - {"#ffffff"}):
        s.add("swatch.create", name=g.cor_nome(c), color=g.cmyk(c))
    lead, track = g.entrelinhas(linhas), g.entreletras(linhas)
    for k in sorted({(l["papel"], l["fonte"], l["corpo"], l["cor"]) for l in linhas}):
        fam, peso = g.fonte_dc(k[1])
        chars = {"fontFamily": fam, "fontStyle": peso, "size": round(k[2] * AMP, 2), "fill": nome_cor(k[3]),
                 "leading": {"kind": "points", "value": lead.get(k, round(k[2] * AMP * 1.2, 1))}}
        if track.get(k):
            chars["tracking"] = track[k]
        s.add("style.paragraph.create", name=g.estilo_nome(*k), chars=chars,
              para={"hyphenate": False, "composer": "singleLine", "wordSpaceMin": 1, "wordSpaceDesired": 1, "wordSpaceMax": 4})

    # guias nas dobras
    for x in (PAINEL, PAINEL + LOMBADA):
        s.add("guide.add", orientation="vertical", position=x * PT0, spread=0, page=0)

    # fundos grandes -> imagens -> fio sobre imagem -> fundo da lombada -> logo da lombada -> textos
    if doc == "capa_externa":  # o revestimento inteiro, inclusive a dobra
        retangulo(s, [-SANGRIA, -SANGRIA, LARGURA + SANGRIA, ALTURA + SANGRIA], AZUL)
    grandes = [f for f in formas if not e_lombada(f) and float(f["x1"]) - float(f["x0"]) > 100]
    pequenas = [f for f in formas if not e_lombada(f) and float(f["x1"]) - float(f["x0"]) <= 100]
    for f in grandes:
        zona = zona_de(float(f["x0"]), float(f["x1"]))
        retangulo(s, recortar_quadro(mapear_caixa([float(f[k]) for k in ("x0", "y0", "x1", "y1")], zona), zona), f["cor"])
    logo = None
    for im in imagens:
        arquivo, inteira = imagem_da_capa(im, tratadas)
        if im["arquivo"] == "capa_externa_3.png":
            logo = (arquivo, inteira)
            continue
        zona = zona_de(float(im["quadro_x0_mm"]), float(im["quadro_x1_mm"]))
        quadro = [float(im[f"quadro_{k}_mm"]) for k in ("x0", "y0", "x1", "y1")]
        caixa = cobrir_painel(mapear_caixa(inteira, zona), zona)
        q = recortar_quadro(mapear_caixa(quadro, zona), zona)
        q = [min(q[0], caixa[0]) if zona == "dir" else max(caixa[0], -SANGRIA), max(caixa[1], -SANGRIA),
             min(caixa[2], LARGURA + SANGRIA) if zona == "dir" else min(caixa[2], PAINEL), min(caixa[3], ALTURA + SANGRIA)]
        if zona == "dir":
            q[0] = max(q[0], PAINEL + LOMBADA)
        if doc == "capa_externa" and zona == "esq" and FOTO_4CAPA.exists():  # logo sobe; o azul de baixo continua
            caixa = [caixa[0], caixa[1] - LOGO_4CAPA_SOBE, caixa[2], caixa[3] - LOGO_4CAPA_SOBE]
            q = [q[0], q[1], q[2], q[3] - LOGO_4CAPA_SOBE]
        imagem(s, arquivo, q, caixa)
    if doc == "capa_externa" and FOTO_4CAPA.exists():  # foto IACS 1 em faixa no pé da 4ª capa
        with Image.open(FOTO_4CAPA) as o:
            caixa = faixa_4capa(o.width, o.height)
        imagem(s, g.imagem_cmyk(FOTO_4CAPA), caixa, caixa)
    for f in pequenas:
        retangulo(s, mapear_caixa([float(f[k]) for k in ("x0", "y0", "x1", "y1")]), f["cor"])
    for f in formas:
        if e_lombada(f):
            retangulo(s, [PAINEL, -SANGRIA, PAINEL + LOMBADA, ALTURA + SANGRIA], f["cor"])
    if logo:  # escalado como o resto e centrado na lombada
        arquivo, (x0, y0, x1, y1) = logo
        larg = (x1 - x0) * AMP
        cx = PAINEL + LOMBADA / 2
        caixa = [cx - larg / 2, y0 * AMP, cx + larg / 2, y1 * AMP]
        imagem(s, arquivo, caixa, caixa)
    for ls in paragrafos(linhas):
        texto_comum(s, ls)
    if doc == "capa_externa":
        lombada_texto(s)
    s.add("selection.set", ids=[])
    return s


def semente() -> Path:
    """Documento vazio de uma página (capa aberta, sangria de 3 mm); as fontes do documento só carregam quando o
    script roda com --in sobre um arquivo salvo ao lado de Document Fonts."""
    s = g.Script()
    margem = 12 * PT0
    s.add("file.new", width=LARGURA * PT0, height=ALTURA * PT0, pages=1, facingPages=False, columns=1, gutter=5 * PT0,
          margins={"top": margem, "bottom": margem, "inside": margem, "outside": margem},
          bleed=SANGRIA * PT0, intent="print", title="Da crise à excelência")
    destino = DC / "semente_capa.designcraft"
    g.cli("script", "-", "--save", str(destino), entrada=s.texto())
    return destino


# ---------------------------------------------------------------- provas

def provas(doc: str, projeto: Path) -> None:
    pasta = RAIZ / "provas"
    pasta.mkdir(exist_ok=True)
    pdf = pasta / f"{doc}_cmyk.pdf"
    s = g.Script()
    s.add("file.exportPdf", path=pdf.as_posix(), pages="1", standard="x4", bleed=True, marks=True, title="Da crise à excelência")
    s.add("preflight.run", minPpi=240)
    res = g.cli("script", "-", "--in", str(projeto), entrada=s.texto())
    v = subprocess.run([str(g.CLI), "validate-pdf", str(pdf), "--standard", "x4"], capture_output=True, text=True, encoding="utf-8")
    print(f"[{doc}] validate-pdf x4:", "ok" if v.returncode == 0 else "FALHOU", (v.stdout + v.stderr).strip()[-400:])
    print(f"[{doc}] cores fora de CMYK:", g.fora_de_cmyk(pdf) or "nenhuma")
    with ex.fitz.open(pdf) as d:
        t = d[0].trimbox
        print(f"[{doc}] TrimBox: {t.width * 25.4 / 72:.1f} x {t.height * 25.4 / 72:.1f} mm "
              f"(MediaBox {d[0].mediabox.width * 25.4 / 72:.1f} x {d[0].mediabox.height * 25.4 / 72:.1f} mm)")
    avisos = [i for i in res["results"][1].get("issues", [])]
    print(f"[{doc}] preflight: {len(avisos)} avisos")
    for i in avisos:
        print("   ", {k: i[k] for k in i if k in ("kind", "message", "name", "ppi", "font", "detail")} or i)
    png = pasta / f"{doc}.png"
    g.cli("run", "--in", str(projeto), "--page", "0", "--scale", f"{100 / 72:.4f}", "--export", str(png))
    with Image.open(png) as a:
        b = round(SANGRIA * PT0 * 100 / 72)  # o PNG inclui a sangria
        a.crop((b, b, a.width - b, a.height - b)).save(png)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--so", choices=("externa", "interna"), help="gera só uma das capas")
    a = ap.parse_args()
    if not g.CLI.exists():
        raise SystemExit(f"designcraft-cli não encontrado em {g.CLI}")
    base = semente()
    tratadas = g.fotos_tratadas()
    for doc in (f"capa_{a.so}",) if a.so else ("capa_externa", "capa_interna"):
        script = montar(doc, tratadas)
        (DC / f"{doc}.dcs").write_text(script.texto(), encoding="utf-8")
        projeto = DC / f"{doc}.designcraft"
        g.cli("script", str(DC / f"{doc}.dcs"), "--in", str(base), "--save", str(projeto))
        print("salvo:", projeto)
        provas(doc, projeto)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
