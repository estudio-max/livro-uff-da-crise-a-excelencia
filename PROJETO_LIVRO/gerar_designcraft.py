#!/usr/bin/env python3
"""Remonta o livro no DesignCraft a partir de dados/ (gerado por extrair.py).

Tudo pelo designcraft-cli, sem abrir a janela:
  1. designcraft/semente.designcraft  documento 230×230 mm (boneca de 200 mm ampliada 15%), sangria 3 mm, páginas espelhadas a partir do fólio 3
  2. designcraft/livro.dcs            script: cores, estilos, páginas-mestre com título corrente e fólio
                                      automático, fundos, faixas e fios, imagens nos quadros originais, um quadro
                                      de texto por parágrafo e a camada "Boneca (referência)", que não imprime
  3. designcraft/livro.designcraft    o projeto; provas/ traz PDF, PNG e comparacao.csv contra a boneca

Uso: python gerar_designcraft.py [--folios 24-25] [--sem-boneca] [--sem-provas]
"""
from __future__ import annotations

import argparse
import collections
import csv
import functools
import json
import math
import re
import os
import statistics
import subprocess
from pathlib import Path

from PIL import Image, ImageChops, ImageFont, ImageOps, ImageStat

import extrair as ex
import hifenizacao
import revisao

RAIZ = Path(__file__).resolve().parent
DC = RAIZ / "designcraft"
FONTES = DC / "Document Fonts"
CLI = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/DesignCraft-0.21.1/designcraft-0.21.1-windows-x64-portable/designcraft-cli.exe"
# Formato: o livro foi medido na boneca de 200 mm e sai em 230 mm, tudo ampliado por igual (página, fotos,
# margens e corpos), para manter a diagramação e as quebras de linha. As medidas internas continuam em "mm da
# boneca"; PT converte mm da boneca em pontos do formato final.
FORMATO = 230.0  # mm do livro impresso
LADO = 200.0  # mm da boneca
AMPLIACAO = FORMATO / LADO
PT0 = 72 / 25.4  # pontos por mm
PT = PT0 * AMPLIACAO  # pontos (no formato final) por mm da boneca
SANGRIA = 3.0 / AMPLIACAO  # 3 mm reais de sangria, em mm da boneca
FAMILIAS = {"LibreFranklinThin": "Libre Franklin", "SourceSerif4": "Source Serif 4", "LiberationSerif": "Liberation Serif"}
NOMES_COR = {
    "#f7f4ee": "Creme papel", "#14284b": "Azul-marinho", "#26303b": "Grafite texto", "#ffffff": "Branco",
    "#a0742b": "Ouro (Gestão)", "#2f6e45": "Verde (Conhecimento)", "#b8611e": "Laranja (Estudantes)",
    "#17707a": "Petróleo (Saúde)", "#5e3a87": "Roxo (Cultura)", "#6e7781": "Cinza rodapé",
    "#59626b": "Cinza legenda", "#c1a575": "Ouro claro", "#eff0f2": "Branco texto escuro",
}
PAPEIS = {"texto": "Texto", "titulo": "Título", "subtitulo": "Subtítulo", "titulo-capitulo": "Título de capítulo",
          "numero-capitulo": "Número de capítulo", "rotulo": "Rótulo", "citacao": "Citação",
          "numero-destaque": "Número em destaque", "rodape": "Rodapé"}
# bordas direitas das colunas medidas (mm): página ímpar e página par
# Páginas ímpares: com a faixa de capítulo só na borda externa da direita, o texto ficava a 9 mm da faixa e a
# 22 mm da lombada. Todo o conteúdo que não sangra desloca DESLOCAMENTO_IMPAR para a lombada (02/12/2026):
# 18 mm até a lombada e 13 mm até a faixa, impressos.
DESLOCAMENTO_IMPAR = 3.5  # mm da boneca
BORDAS = {1: (97.0 - DESLOCAMENTO_IMPAR, 182.0 - DESLOCAMENTO_IMPAR), 0: (95.6, 180.6)}
# Texto restaurado do .docx que não coube na mancha: composição um pouco mais apertada só no texto corrido dessas
# páginas, em vez de cortar texto: (entreletra em 1/1000 em, entrelinha a menos em pt impressos). Conferido na prova
# (02/12/2026).
APERTO = {21: (-12, 0.0), 37: (-12, 0.5)}
FUNDO_MANCHA = 183.5  # mm da boneca: o texto corrido termina até aqui; o fólio fica abaixo


def excecoes_hifenizacao(textos: list[str]) -> list[str]:
    """Exceções de hifenização pt-BR ("ma~nu~ten~ção") para as palavras dos textos: o DesignCraft não tem
    dicionário de português e quebrava errado. Palavra sem ponto de quebra entra sem "~" (nunca quebra)."""
    palavras = {w.lower() for t in textos for w in re.findall(r"[^\W\d_]{5,}", t)}
    return sorted(hifenizacao.marcar(w) for w in palavras)
# Página em branco final (verso da 245) sai do PDF; na gráfica, o verso da 245 fica sem impressão.
EXCLUIR_FOLIOS = {246}


def fonte_dc(nome: str) -> tuple[str, str]:
    """'LibreFranklinThin-SemiBold' -> ('Libre Franklin', 'SemiBold')."""
    fam, _, peso = nome.partition("-")
    return FAMILIAS.get(fam, fam), peso or "Regular"


PERFIL_CMYK = Path(os.environ.get("LIVRO_PERFIL_CMYK") or Path(os.environ.get("ProgramFiles(x86)", "")) / "Common Files/Adobe/Color/Profiles/Recommended/CoatedFOGRA39.icc")


@functools.cache
def _rgb_para_fogra39():
    from PIL import ImageCms
    return ImageCms.buildTransform(ImageCms.createProfile("sRGB"), ImageCms.getOpenProfile(str(PERFIL_CMYK)), "RGB", "CMYK",
                                   renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC,
                                   flags=ImageCms.Flags.BLACKPOINTCOMPENSATION)


def cmyk(h: str) -> dict | str:
    """Cor da boneca (sRGB) em CMYK pelo ICC Coated FOGRA39, o mesmo das fotos tratadas (colorimétrico relativo
    com compensação de ponto preto), em % para o DesignCraft. Sem o perfil instalado, fica em RGB."""
    if not PERFIL_CMYK.exists():
        return h
    from PIL import ImageCms
    c, m, y, k = ImageCms.applyTransform(Image.new("RGB", (1, 1), h), _rgb_para_fogra39()).getpixel((0, 0))
    return {"c": round(c / 2.55), "m": round(m / 2.55), "y": round(y / 2.55), "k": round(k / 2.55)}


def imagem_cmyk(origem: Path, pasta: Path = RAIZ / "imagens_cmyk") -> Path:
    """Cópia CMYK FOGRA39 (ICC embutido) de uma imagem RGB da boneca, para o PDF sair todo em CMYK.
    Fica em RGB se o perfil não estiver instalado."""
    if not PERFIL_CMYK.exists():
        return origem
    from PIL import ImageCms
    destino = pasta / f"{origem.stem}.jpg"
    if not destino.exists() or destino.stat().st_mtime < origem.stat().st_mtime:
        destino.parent.mkdir(exist_ok=True)
        with Image.open(origem) as im:
            if im.mode == "CMYK":
                return origem
            rgb = im.convert("RGBA") if "A" in im.getbands() or im.mode == "P" else im.convert("RGB")
            if rgb.mode == "RGBA":  # transparência sobre branco, como o papel
                fundo = Image.new("RGB", rgb.size, "white")
                fundo.paste(rgb, mask=rgb.getchannel("A"))
                rgb = fundo
            cmyk_im = ImageCms.applyTransform(rgb, _rgb_para_fogra39())
            cmyk_im.save(destino, "JPEG", quality=95, icc_profile=PERFIL_CMYK.read_bytes(), dpi=im.info.get("dpi", (300, 300)))
    return destino


def cor_nome(h: str) -> str:
    return NOMES_COR.get(h, f"RGB {h}")


def estilo_nome(papel: str, fonte: str, corpo: float, cor: str) -> str:
    fam, peso = fonte_dc(fonte)
    return f"{PAPEIS.get(papel, papel)} {round(corpo / ex.ESCALA * AMPLIACAO, 1):g} {fam} {peso} · {cor_nome(cor)}"


def alinhamento(ls: list[dict]) -> str:
    """Alinhamento do parágrafo pelas bordas das linhas (uma linha só não revela: fica à esquerda, na mesma posição)."""
    if len(ls) < 2:
        return "left"
    x0s, x1s = [l["x0"] for l in ls], [l["x1"] for l in ls]
    centros = [(a + b) / 2 for a, b in zip(x0s, x1s)]
    if max(x0s) - min(x0s) > 1 and max(centros) - min(centros) < 1:
        return "center"
    if max(x0s) - min(x0s) > 1 and max(x1s) - min(x1s) < 0.8:
        return "right"
    if len(ls) > 2 and max(x1s[:-1]) - min(x1s[:-1]) < 0.8:
        return "leftJustified"
    return "left"


def blocos(linhas: list[dict], hifenizadas: set[str]) -> list[dict]:
    """Agrupa as linhas de uma página em parágrafos posicionados: um quadro de texto cada."""
    out: list[dict] = []
    for l in linhas:
        if l["papel"] == "rodape":
            continue
        if out and ex.continua(out[-1]["linhas"][-1], l):
            out[-1]["linhas"].append(l)
        else:
            out.append({"linhas": [l]})
    for b in out:
        ls = b["linhas"]
        b["texto"] = functools.reduce(lambda a, c: ex.juntar(a, c, hifenizadas), (l["texto"] for l in ls))
        b["alinhamento"] = alinhamento(ls)
        b["estilo"] = (ls[0]["papel"], ls[0]["fonte"], ls[0]["corpo"], ls[0]["cor"])
    return out


def cadeias(bs: list[dict]) -> list[list[list[dict]]]:
    """Encadeia o texto corrido: parágrafos seguidos da mesma coluna vão num quadro e a coluna à direita,
    que recomeça mais acima, é encadeada à anterior. Devolve cadeias -> colunas -> blocos; os blocos que não
    são texto corrido (títulos, números, legendas) ficam sozinhos."""
    out: list[list[list[dict]]] = []
    atual = None
    for b in bs:
        l0 = b["linhas"][0]
        if atual and ex.corrido(l0):
            col = atual[-1]
            ult, topo = col[-1]["linhas"][-1], col[0]["linhas"][0]
            mesmo = ult["fonte"] == l0["fonte"] and abs(ult["corpo"] - l0["corpo"]) < 0.5 and ult["cor"] == l0["cor"]
            passo = (l0["y0"] - ult["y0"]) / (l0["corpo"] * ex.PT_MM)
            if mesmo and abs(topo["x0"] - l0["x0"]) < 3 and 0 < passo < 3.5:
                col.append(b)
                continue
            if mesmo and l0["x0"] > topo["x0"] + 20 and l0["y0"] < ult["y0"]:
                atual.append([b])
                continue
        atual = [[b]] if ex.corrido(l0) else None
        out.append(atual or [[b]])
    return out


def texto_cadeia(bs: list[dict], hifenizadas: set[str]) -> str:
    """Parágrafos separados por \\n; o parágrafo que a boneca partiu entre colunas volta a ser um só."""
    texto = bs[0]["texto"]
    for b in bs[1:]:
        partido = not texto.endswith(ex.FIM_FRASE) and b["texto"][:1].islower()
        texto = ex.juntar(texto, b["texto"], hifenizadas) if partido else texto + "\n" + b["texto"]
    return texto


# Estrangeirismos em itálico, pedido do revisor (alterações de formatação do .docx, 02/12/2026), aplicado a todas
# as ocorrências para ficar consistente: o revisor marcou 67, mas não legendas e títulos. Ficam de fora a caixa alta
# (rótulos versais) e "Campus B", nome de organização.
ITALICOS = re.compile(r"\b(?:campus|campi|startups?|rooftop|facilities|face shields)\b(?! B\b)", re.IGNORECASE)
COM_ITALICO = {"Libre Franklin", "Source Serif 4"}


def italicos(texto: str) -> list[tuple[int, int]]:
    """Trechos a pôr em itálico, em bytes UTF-8 (é como o DesignCraft conta a posição no texto)."""
    return [(len(texto[:m.start()].encode()), len(texto[:m.end()].encode())) for m in ITALICOS.finditer(texto)
            if not m.group(0).isupper()]


def estilo_italico(fonte: str) -> tuple[str, str] | None:
    """Nome e fonte do estilo de caractere itálico para o peso do parágrafo (None se já é itálico ou não há)."""
    fam, peso = fonte_dc(fonte)
    if fam not in COM_ITALICO or "Italic" in peso:
        return None
    if (fam, peso) == ("Source Serif 4", "SemiBold"):
        # não vem com o DesignCraft: gerada da fonte variável do Google Fonts com família própria, para não esconder
        # a Source Serif 4 embutida (Document Fonts/SourceSerif4-SemiBoldItalic.ttf)
        return "Source Serif 4 Italic", "SemiBold"
    return fam, "Italic" if peso == "Regular" else f"{peso} Italic"


def caixa_texto(b: dict, impar: bool) -> list[float]:
    """Caixa do quadro em mm: largura da coluna quando a linha encosta nela; folga embaixo contra excesso de texto."""
    ls = b["linhas"]
    x0, y0 = min(l["x0"] for l in ls), min(l["y0"] for l in ls)
    x1, y1 = max(l["x1"] for l in ls), max(l["y1"] for l in ls)
    borda = next((e for e in BORDAS[int(impar)] if 0 <= e - x1 <= 6), None)
    x1 = borda if borda and len(ls) > 1 else x1 + 1.5
    return [x0, y0, x1, y1 + max(2.0, 0.3 * (y1 - y0))]


def limitar_lombada(r: list[float], lado: str) -> list[float]:
    """Corta a sangria do lado da lombada: na dupla, ela cobriria a página vizinha."""
    x0, y0, x1, y1 = r
    return [max(x0, 0.0), y0, x1, y1] if lado == "right" else [x0, y0, min(x1, LADO), y1]


FAIXA = 10.0  # mm visíveis da faixa lateral de capítulo (mais a sangria)
ESTILO_FAIXA = "Faixa lateral · nome do capítulo"
MANCHA = {"left": 17.6, "right": 182.0 - DESLOCAMENTO_IMPAR}  # borda externa da mancha (mm): fólio alinhado a ela


def faixa_lateral_caixas(lado: str) -> tuple[list[float], list[float], int]:
    """Faixa (mm, coordenadas da página, com sangria) e caixa do texto antes do giro, centrada na parte
    visível da faixa; giro de 90° na página par (lê de baixo para cima) e −90° na ímpar."""
    if lado == "left":
        faixa, centro, giro = [-SANGRIA, -SANGRIA, FAIXA, LADO + SANGRIA], FAIXA / 2, 90
    else:
        faixa, centro, giro = [LADO - FAIXA, -SANGRIA, LADO + SANGRIA, LADO + SANGRIA], LADO - FAIXA / 2, -90
    texto = [centro - 80, LADO / 2 - FAIXA / 2, centro + 80, LADO / 2 + FAIXA / 2]
    return faixa, texto, giro


def faixa_lateral(s: "Script", indice: int, capitulo: str, cor: str) -> None:
    """Põe na página-mestre `indice` a faixa da cor do bloco com o nome do capítulo, só na página da direita
    (ímpar), como pedido em 02/12/2026; a página par fica sem faixa."""
    for lado, ox in (("right", LADO),):
        faixa, texto, giro = faixa_lateral_caixas(lado)
        pt = lambda r: [(ox + r[0]) * PT, r[1] * PT, (ox + r[2]) * PT, r[3] * PT]
        mestre = {"kind": "parent", "index": indice}
        q = s.add("frame.create", spread=mestre, rect=pt(faixa), shape="rectangle", content="unassigned")
        s.add("object.fill", swatch=cor_nome(cor), ids=[f"${q}.id"])
        q = s.add("frame.create", spread=mestre, rect=pt(texto), content="text", text=capitulo)
        s.add("selection.set", ids=[f"${q}.id"])
        s.add("style.paragraph.apply", name=ESTILO_FAIXA)
        s.add("object.textFrameOptions", ids=[f"${q}.id"], verticalJustification="center")
        s.add("transform.set", ids=[f"${q}.id"], rotation=giro, ref=4)


def folio_isolado(s: "Script", indice: int, estilo: str, y0: float) -> None:
    """Fólio automático no pé, alinhado à borda externa da mancha, nas duas páginas da mestre."""
    for lado, ox, x0, x1, alinha in (("left", 0.0, MANCHA["left"], 80.0, "left"),
                                      ("right", LADO, 120.0, MANCHA["right"], "right")):
        rect = [(ox + x0) * PT, y0 * PT, (ox + x1) * PT, (y0 + 6) * PT]
        q = s.add("frame.create", spread={"kind": "parent", "index": indice}, rect=rect, content="text", text="")
        s.add("selection.set", ids=[f"${q}.id"])
        s.add("style.paragraph.apply", name=estilo)
        s.add("type.para", attrs={"align": alinha})


SAIDA_FOTOS = RAIZ.parent / "SAIDA_CMYK"
RELATORIO_FOTOS = RAIZ.parent / "RELATORIO" / "relatorio_processamento.csv"
SEM_AUTOR = "AUTOR NÃO INFORMADO"
ESTILO_CREDITO = "Crédito de foto"
PARTICULAS = {"da", "de", "do", "das", "dos", "e"}


def fundo_claro(arquivo: Path, caixa_img: list[float], rect: list[float], texto: str) -> bool:
    """A foto é clara sob o crédito? Mede a luminância média da área do texto (alinhado à direita em `rect`)
    na imagem posicionada em `caixa_img` [x0, y0, larg, alt] (mm). Sem sombra: efeito suave vira imagem RGB
    no PDF, e o livro precisa sair todo em CMYK."""
    x0, y0, w, h = caixa_img
    largura_texto = len(texto) * 0.85  # ~0,85 mm por caractere em 4,5 pt
    with Image.open(arquivo) as im:
        cinza = im.convert("L")
    fx, fy = cinza.width / w, cinza.height / h
    area = (max((rect[2] - largura_texto - x0) * fx, 0), max((rect[1] - y0) * fy, 0),
            min((rect[2] - x0) * fx, cinza.width), min((rect[3] - y0) * fy, cinza.height))
    if area[2] <= area[0] or area[3] <= area[1]:
        return False
    return ImageStat.Stat(cinza.crop(tuple(round(v) for v in area))).mean[0] > 150


def nome_proprio(nome: str) -> str:
    """'ANA DA MATA' -> 'Ana da Mata'; nome já em caixa mista fica como o autor gravou."""
    if nome != nome.upper():
        return nome
    return " ".join(p.lower() if p.lower() in PARTICULAS and i else p.capitalize() for i, p in enumerate(nome.split()))


def fotos_tratadas() -> dict[str, dict]:
    """Fotos tratadas pela frente de imagem (../foto_pipeline.py), por nome do arquivo original em ../IMAGENS:
    caminho em SAIDA_CMYK, dimensões e autor lido do EXIF do original, na grafia de quem o gravou."""
    if not RELATORIO_FOTOS.exists():
        return {}
    import sys
    sys.path.insert(0, str(RAIZ.parent))
    from foto_pipeline import read_author  # reaproveita a leitura de EXIF da outra frente
    out = {}
    with RELATORIO_FOTOS.open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            caminho = SAIDA_FOTOS / r["saida"]
            if r["status"] != "processado" or not r["saida"] or not caminho.exists():
                continue
            autor = r["autor"] if r["autor"] and r["autor"] != SEM_AUTOR else ""
            if autor:
                try:
                    autor = read_author(RAIZ.parent / "IMAGENS" / r["arquivo"]) or autor
                except OSError:
                    pass
            out[r["arquivo"]] = {"caminho": caminho, "w": int(r["largura"]), "h": int(r["altura"]), "autor": autor}
    return out



def _cinza(caminho: Path, lado_max: int = 1200):
    import numpy as np
    with Image.open(caminho) as im:
        im.draft("RGB", (lado_max, lado_max))
        g = ImageOps.equalize(im.convert("L"))  # o tratamento muda o tom; os pontos de interesse ficam
        escala = lado_max / max(g.size)
        if escala < 1:
            g = g.resize((round(g.width * escala), round(g.height * escala)), Image.Resampling.LANCZOS)
        with Image.open(caminho) as orig:
            return np.asarray(g), g.width / orig.width


def registrar(boneca: Path, tratada: Path) -> tuple[float, float, float, int] | None:
    """Escala e deslocamento (em pixels da boneca) que levam a foto tratada sobre a imagem da boneca, por pontos
    em comum (ORB + RANSAC, sem rotação). None se não há encaixe confiável (poucos pontos ou foto girada)."""
    import cv2
    a, fa = _cinza(boneca)
    b, fb = _cinza(tratada)
    orb = cv2.ORB_create(3000)
    ka, da = orb.detectAndCompute(a, None)
    kb, db = orb.detectAndCompute(b, None)
    if da is None or db is None:
        return None
    pares = [m for m, n in (p for p in cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(db, da, k=2) if len(p) == 2)
             if m.distance < 0.75 * n.distance]
    if len(pares) < 20:
        return None
    import numpy as np
    src = np.float32([kb[m.queryIdx].pt for m in pares]) / fb   # pixels da tratada
    dst = np.float32([ka[m.trainIdx].pt for m in pares]) / fa   # pixels da boneca
    M, dentro = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=4 / fa)
    if M is None or int(dentro.sum()) < 20:
        return None
    escala, giro = float(np.hypot(M[0, 0], M[1, 0])), float(np.degrees(np.arctan2(M[1, 0], M[0, 0])))
    if abs(giro) > 1:
        return None
    return escala, float(M[0, 2]), float(M[1, 2]), int(dentro.sum())


def escolher_foto(im: dict, tratadas: dict) -> dict:
    """Para um quadro de dados/imagens.csv: a foto tratada (se o casamento com o original é seguro e a
    orientação bate) ou a imagem da boneca; a caixa da imagem inteira (mm); o autor; o ppi efetivo no tamanho
    em que o livro a usa e os pixels que dariam 300 ppi."""
    caixa = [float(im[k]) for k in ("x0_mm", "y0_mm", "larg_mm", "alt_mm")]
    t = tratadas.get(im["origem"]) if im["confianca"] == "alta" else None
    out = {"caminho": RAIZ / "imagens" / im["arquivo"], "caixa": caixa, "da_boneca": True, "autor": t["autor"] if t else "",
           "situacao": "boneca: sem foto tratada" if im["origem"] else "boneca: sem original em IMAGENS",
           "px": (int(im["px_w"]), int(im["px_h"]))}
    if t:
        # a foto tratada vai exatamente onde o conteúdo da boneca estava (a boneca pode ter usado outro recorte)
        reg = registrar(out["caminho"], t["caminho"])
        if reg:
            s, tx, ty, _ = reg
            mm_x, mm_y = caixa[2] / out["px"][0], caixa[3] / out["px"][1]  # mm por pixel da boneca
            nova = [caixa[0] + tx * mm_x, caixa[1] + ty * mm_y, s * t["w"] * mm_x, s * t["h"] * mm_y]
            out.update(caminho=t["caminho"], caixa=nova, da_boneca=False, px=(t["w"], t["h"]),
                       situacao="alinhada pelo conteúdo")
        else:
            out["situacao"] = "boneca: foto tratada não encaixou no conteúdo (conferir)"
    larg_pol, alt_pol = out["caixa"][2] * AMPLIACAO / 25.4, out["caixa"][3] * AMPLIACAO / 25.4  # tamanho impresso
    out["ppi"] = round(min(out["px"][0] / larg_pol, out["px"][1] / alt_pol))
    out["px_para_300ppi"] = f"{math.ceil(larg_pol * 300)}x{math.ceil(alt_pol * 300)}"
    return out


# Fotos sangradas que recebem texto branco. Na boneca o degradê azul-marinho veio "queimado" na imagem e quase
# opaco (~90% em 3/4 da altura): a foto sumia. O original de cada uma foi achado por pontos em comum (ORB, 02/12/2026;
# o dHash não casava por causa do escurecimento) e o degradê é refeito aqui, mais leve, só o necessário para o texto.
# Fólio 77 (Complexo de Atletismo) fica com a imagem da boneca: o original não está em ../IMAGENS.
ESCURECIDAS = {65: "FOTO 38.jpg", 72: "FOTO 169.JPG", 83: "FOTO 50.jpeg", 135: "FOTO 84.jfif", 153: "FOTO 98.jpeg",
               241: "FOTO 162.webp"}
# Sem original em ../IMAGENS: a própria imagem da boneca é clareada (parte do véu azul é desfeita).
CLAREAR_BONECA = {77, 154}
# Fotos de página inteira trocadas a pedido (02/12/2026): Campos dos Goytacazes no fólio 6, IACS no fólio 8.
# Fotos novas enviadas em 03/12/2026 (../IMAGENS): sem tratamento da frente de imagem, entram convertidas para CMYK.
TROCAS = {6: "UFF CAMPOS 1.jpeg", 8: "FACULDADE MEDICINA 2.tif"}
# Quadros em que a foto encosta no alto (o corte passa para baixo): fólio 238, para não cortar rostos (03/12/2026).
ENQUADRAR_NO_TOPO = {238}
AZUL_MARINHO = "#14284b"
LUMINANCIA_MAX = 0.18  # fundo sob o texto branco: contraste >= 4,5:1 (WCAG AA) com luminância relativa <= 0,18
RAMPA_MM = 40.0  # o degradê começa este tanto acima do topo do texto (mm da boneca)


def _luminancia(rgb) -> "np.ndarray":
    import numpy as np
    c = np.asarray(rgb, dtype=float) / 255
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return c @ np.array([0.2126, 0.7152, 0.0722])


def alfa_degrade(y_mm, topo_texto: float, opacidade: float):
    """Opacidade do azul em cada altura (mm da página): 0 em cima, sobe suave (smoothstep) nos RAMPA_MM acima do
    texto e fica em `opacidade` dali para baixo."""
    import numpy as np
    t = np.clip((np.asarray(y_mm, dtype=float) - (topo_texto - RAMPA_MM)) / (RAMPA_MM - 4), 0, 1)
    return opacidade * t * t * (3 - 2 * t)


def opacidade_para_texto(lum_sob_texto, lum_azul: float, minimo: float = 0.35, maximo: float = 0.85) -> float:
    """Menor opacidade do azul que deixa 95% do fundo sob o texto com luminância <= LUMINANCIA_MAX."""
    import numpy as np
    l95 = float(np.percentile(lum_sob_texto, 95))
    if l95 <= LUMINANCIA_MAX:
        return minimo
    return float(np.clip((l95 - LUMINANCIA_MAX) / (l95 - lum_azul), minimo, maximo))


def clarear_boneca(arquivo: Path, topo_texto: float, caixa: list[float], tira: float = 0.30,
                   pasta: Path = RAIZ / "imagens_cmyk" / "clareadas") -> tuple[Path, float]:
    """Desfaz parte do véu azul que a boneca queimou na imagem, quando não há original. O véu é estimado na própria
    imagem: a cor é a média dos 5% de pixels mais escuros da metade de baixo, e a opacidade de cada linha sai do
    pixel mais afastado dessa cor (supondo um realce quase branco na linha). A opacidade cai `tira` pontos, sem
    passar do contraste exigido sob o texto (LUMINANCIA_MAX). Devolve a imagem RGB clareada e a redução usada."""
    import numpy as np
    A = np.asarray(Image.open(arquivo).convert("RGB"), dtype=float)
    baixo = A[A.shape[0] // 2:].reshape(-1, 3)
    lum = baixo @ np.array([0.299, 0.587, 0.114])
    veu = baixo[lum <= np.percentile(lum, 5)].mean(axis=0)
    dist = np.percentile(np.linalg.norm(A - veu, axis=2), 99.5, axis=1)
    a = np.clip(1 - dist / np.linalg.norm(np.array([245.0, 245.0, 245.0]) - veu), 0, 0.95)
    a = np.maximum.accumulate(np.convolve(np.pad(a, 30, mode="edge"), np.ones(61) / 61, "valid"))
    ys = caixa[1] + (np.arange(A.shape[0]) + 0.5) * caixa[3] / A.shape[0]
    for t in np.arange(tira, -0.001, -0.05):
        k = ((1 - np.maximum(a - t, 0)) / (1 - a))[:, None, None]
        R = np.clip(veu + k * (A - veu), 0, 255).astype(np.uint8)
        if np.percentile(_luminancia(R)[ys >= topo_texto - 2], 95) <= LUMINANCIA_MAX:
            break
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"{arquivo.stem}_clareada.png"
    Image.fromarray(R, "RGB").save(destino)
    return destino, float(t)


def cobrir(quadro: list[float], largura_px: int, altura_px: int) -> list[float]:
    """Caixa [x0, y0, larg, alt] (mm) da imagem inteira que cobre o quadro, centrada (object-fit: cover)."""
    qw, qh = quadro[2] - quadro[0], quadro[3] - quadro[1]
    escala = max(qw / largura_px, qh / altura_px)
    w, h = largura_px * escala, altura_px * escala
    return [quadro[0] + (qw - w) / 2, quadro[1] + (qh - h) / 2, w, h]


def escurecer(foto: dict, topo_texto: float, quadro: list[float], pasta: Path = RAIZ / "imagens_cmyk" / "escurecidas",
              nome: str = "") -> tuple[Path, float]:
    """Foto tratada (CMYK) com o degradê azul-marinho mesclado nos pixels, em CMYK (o DesignCraft rasterizaria uma
    transparência em RGB). `foto` é a saída de escolher_foto (caixa da imagem inteira em mm da página)."""
    import numpy as np
    from PIL import ImageCms
    x0, y0, w, h = foto["caixa"]
    with Image.open(foto["caminho"]) as im:
        icc = im.info.get("icc_profile")
        cm = np.asarray(im.convert("CMYK"), dtype=float)
        rgb = ImageCms.profileToProfile(im.convert("CMYK"), ImageCms.ImageCmsProfile(str(PERFIL_CMYK)),
                                        ImageCms.createProfile("sRGB"), outputMode="RGB") if PERFIL_CMYK.exists() else im.convert("RGB")
    alt, larg = cm.shape[:2]
    ys = y0 + (np.arange(alt) + 0.5) * h / alt  # mm da página de cada linha de pixels
    xs = x0 + (np.arange(larg) + 0.5) * w / larg
    visivel_x = (xs >= max(quadro[0], 0)) & (xs <= min(quadro[2], LADO))
    sob_texto = (ys >= topo_texto - 2) & (ys <= min(quadro[3], LADO))
    lum = _luminancia(np.asarray(rgb))[np.ix_(sob_texto, visivel_x)]
    azul = cmyk(AZUL_MARINHO)
    lum_azul = float(_luminancia([[int(AZUL_MARINHO[i:i + 2], 16) for i in (1, 3, 5)]])[0])
    opac = opacidade_para_texto(lum, lum_azul)
    a = alfa_degrade(ys, topo_texto, opac)[:, None, None]
    tinta = np.array([azul["c"], azul["m"], azul["y"], azul["k"]], dtype=float) * 2.55
    saida = (1 - a) * cm + a * tinta
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"{nome or Path(foto['caminho']).stem}.jpg"
    Image.fromarray(np.round(saida).astype(np.uint8), "CMYK").save(destino, "JPEG", quality=95, icc_profile=icc,
                                                                    dpi=(300, 300))
    return destino, opac


def caixa_credito(quadro: list[float], lado: str, com_faixa: bool, com_folio: bool) -> list[float]:
    """Caixa (mm) do crédito, no canto inferior direito da parte visível da foto, longe da faixa lateral,
    da lombada e do fólio."""
    x0, y0, x1, y1 = quadro
    direita = LADO - FAIXA - 2 if lado == "right" and com_faixa else LADO - 6  # 6 mm: lombada ou corte
    fundo = 183.0 if com_folio else LADO - 6
    x1, y1 = min(x1 - 1.5, direita), min(y1 - 1.5, fundo)
    return [max(x0 + 1.5, x1 - 90), y1 - 2.6, x1, y1]


def na_dupla(r: list[float], pos: dict) -> list[float]:
    """Caixa em mm da página -> retângulo em pontos na dupla (spread), sem sangria na lombada."""
    x0, y0, x1, y1 = limitar_lombada(r, pos["lado"])
    return [(pos["ox"] + x0) * PT, y0 * PT, (pos["ox"] + x1) * PT, y1 * PT]


class Script:
    """Passos do .dcs; add() devolve o índice para referências "$N.campo"."""

    def __init__(self) -> None:
        self.passos: list[str] = []

    def add(self, comando: str, **params) -> int:
        self.passos.append(f"{comando} {json.dumps(params, ensure_ascii=False)}")
        return len(self.passos) - 1

    def texto(self) -> str:
        return "\n".join(self.passos) + "\n"


def cli(*args: str, entrada: str | None = None) -> dict:
    r = subprocess.run([str(CLI), *args], input=entrada, capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise SystemExit(f"designcraft-cli falhou: {r.stderr.strip()[-800:]}")
    saida = r.stdout.strip()
    return json.JSONDecoder().raw_decode(saida)[0] if saida.startswith("{") else {"saida": saida}


# ---------------------------------------------------------------- medidas

def entrelinhas(linhas: list[dict]) -> dict:
    """Passo de linha mais comum (pt) por estilo, medido entre linhas do mesmo parágrafo."""
    passos = collections.defaultdict(collections.Counter)
    for a, b in zip(linhas, linhas[1:]):
        if ex.continua(a, b):
            passos[(a["papel"], a["fonte"], a["corpo"], a["cor"])][round((b["y0"] - a["y0"]) * PT, 1)] += 1
    return {k: c.most_common(1)[0][0] for k, c in passos.items()}


def espacos_paragrafo(linhas: list[dict], lead: dict) -> dict:
    """Espaço depois do parágrafo (pt) no texto corrido: passo entre parágrafos menos a entrelinha."""
    passos = collections.defaultdict(collections.Counter)
    for a, b in zip(linhas, linhas[1:]):
        k = (a["papel"], a["fonte"], a["corpo"], a["cor"])
        if (k in lead and a["pagina"] == b["pagina"] and ex.corrido(a) and ex.corrido(b) and not ex.continua(a, b)
                and abs(a["x0"] - b["x0"]) < 1 and lead[k] < (b["y0"] - a["y0"]) * PT < 3.5 * lead[k]):
            passos[k][round((b["y0"] - a["y0"]) * PT - lead[k], 1)] += 1
    return {k: c.most_common(1)[0][0] for k, c in passos.items()}


def entreletras(linhas: list[dict]) -> dict:
    """Entreletra (1/1000 em) dos estilos Libre Franklin, comparando a largura medida com a natural da fonte."""
    amostras = collections.defaultdict(list)
    for l in linhas:
        fam, peso = fonte_dc(l["fonte"])
        ttf = FONTES / f"LibreFranklin-{peso}.ttf"
        # texto corrido fica fora: linha justificada é esticada e pareceria ter entreletra
        if (fam != "Libre Franklin" or not ttf.exists() or len(l["texto"]) < 4 or l["texto"].count(" · ")
                or ex.corrido(l)):
            continue
        natural = ImageFont.truetype(str(ttf), 1000).getlength(l["texto"]) * l["corpo"] / 1000
        medido = (l["x1"] - l["x0"]) * PT0
        amostras[(l["papel"], l["fonte"], l["corpo"], l["cor"])].append((medido - natural) / len(l["texto"]) / l["corpo"] * 1000)
    out = {}
    for k, v in amostras.items():
        t = statistics.median(v)
        if k[0] in ("rotulo", "rodape") or (abs(t) > 15 and len(v) >= 2):  # números grandes vêm apertados
            out[k] = round(t / 5) * 5
    return out


# ---------------------------------------------------------------- montagem

def montar(pags, linhas_por_pag, imagens_por_pag, formas_por_pag, mapa, hifenizadas, com_boneca: bool,
           tratadas: dict) -> tuple[Script, dict]:
    s = Script()
    rel = {"quadros_texto": 0, "imagens": 0, "formas": 0, "caminhos_omitidos": 0, "creditos": 0, "fotos": []}
    creditos = []
    s.add("prefs.set", typographersQuotes=False)
    s.add("selection.set", ids=[])
    s.add("object.stroke", swatch="[None]")  # formas novas sem contorno
    # itens da página-mestre ficam abaixo dos itens da página na mesma camada: fundos e fotos vão numa camada
    # de baixo, para não cobrirem o rodapé, que fica na camada de texto
    s.add("layer.set", id=1, name="Fundos, imagens e formas")
    camada_texto = s.add("layer.new", name="Texto")

    todas = [l for p in pags for l in linhas_por_pag[p["folio"]]]
    cores = ({l["cor"] for l in todas} | {f["cor"] for p in pags for f in formas_por_pag[p["folio"]]}
             | {c for p in pags for c in (p["fundo"], p["cor_capitulo"]) if c})
    for c in sorted(cores):
        s.add("swatch.create", name=cor_nome(c), color=cmyk(c))

    lead, track = entrelinhas(todas), entreletras(todas)
    depois = espacos_paragrafo(todas, lead)
    for k in sorted({(l["papel"], l["fonte"], l["corpo"], l["cor"]) for l in todas}):
        fam, peso = fonte_dc(k[1])
        chars = {"fontFamily": fam, "fontStyle": peso, "size": round(k[2] * AMPLIACAO, 2), "fill": cor_nome(k[3]),
                 "leading": {"kind": "points", "value": lead.get(k, round(k[2] * AMPLIACAO * 1.2, 1))}}
        if track.get(k):
            chars["tracking"] = track[k]
        # a boneca foi composta por navegador: quebra linha a linha e nunca aperta o espaço entre palavras
        para = {"hyphenate": k[0] == "texto" and k[2] >= 9, "composer": "singleLine",
                "wordSpaceMin": 1, "wordSpaceDesired": 1, "wordSpaceMax": 4}
        if depois.get(k):
            para["spaceAfter"] = depois[k]
        s.add("style.paragraph.create", name=estilo_nome(*k), chars=chars, para=para)

    # páginas-mestre (fólio automático, U+E000). Capítulos: faixa lateral da cor do bloco com o nome do
    # capítulo e rodapé só com o fólio, uma mestre por capítulo e cor do fólio (ou sem fólio, nas fotos
    # sangradas). Pré-textuais: rodapé da boneca, com título corrente e fólio.
    mestres: dict[tuple, dict] = {}
    for p in pags:
        rod = [l for l in linhas_por_pag[p["folio"]] if l["papel"] == "rodape"]
        fol = next((l for l in rod if l["texto"].isdigit()), None)
        tit = next((l for l in rod if not l["texto"].isdigit()), None)
        if p["cor_capitulo"] and p["modelo"] != "em-branco":
            chave = ("faixa", p["capitulo"], fol["cor"] if fol else None)
        elif fol and tit:
            chave = ("rodape", tit["texto"], fol["cor"], tit["cor"])
        else:
            p["mestre"] = None
            continue
        m = mestres.setdefault(chave, {"lados": {}, "paginas": [], "cor": p["cor_capitulo"]})
        m["paginas"].append(p["indice"])
        m["lados"].setdefault(mapa[p["folio"]]["lado"], (fol, tit))
        p["mestre"] = chave
    if any(c[0] == "faixa" for c in mestres):
        s.add("style.paragraph.create", name=ESTILO_FAIXA, para={"align": "center"},
              chars={"fontFamily": "Libre Franklin", "fontStyle": "SemiBold", "size": round(8.5 * AMPLIACAO, 2), "tracking": 200,
                     "fill": "[Paper]", "leading": {"kind": "points", "value": round(10 * AMPLIACAO, 2)}})
    estilos_folio: set[str] = set()
    for i, (chave, m) in enumerate(mestres.items(), 1):
        if chave[0] == "faixa":
            _, capitulo, cor_fol = chave
            m["prefixo"] = f"R{i}"
            variante = "sem fólio" if not cor_fol else f"fólio {cor_nome(cor_fol).lower()}"
            s.add("layout.parents.new", prefix=m["prefixo"], name=f"{capitulo[:30]} · {variante}")
            faixa_lateral(s, i, capitulo, m["cor"])
            if cor_fol:
                st = f"Fólio isolado · {cor_nome(cor_fol)}"
                if st not in estilos_folio:
                    estilos_folio.add(st)
                    s.add("style.paragraph.create", name=st, chars={"fontFamily": "Source Serif 4", "fontStyle": "SemiBold",
                                                                    "size": round(8.98 * AMPLIACAO, 2), "tracking": 0, "fill": cor_nome(cor_fol)})
                y0 = next(iter(m["lados"].values()))[0]["y0"]
                folio_isolado(s, i, st, y0)
            continue
        _, titulo, cor_fol, _ = chave
        st_f = f"Fólio · {cor_nome(cor_fol)}"
        if st_f not in estilos_folio:
            estilos_folio.add(st_f)
            s.add("style.character.create", name=st_f, chars={"fontFamily": "Source Serif 4", "fontStyle": "SemiBold",
                                                             "size": round(8.98 * AMPLIACAO, 2), "tracking": 0, "fill": cor_nome(cor_fol)})
        pm = s.add("layout.parents.new", prefix=f"R{i}", name=titulo[:40])
        m["prefixo"] = f"R{i}"
        for lado, (fol, tit) in m["lados"].items():
            vao = max(1, round((tit["x0"] - fol["x1"] if lado == "left" else fol["x0"] - tit["x1"]) * PT0 / (0.5 * tit["corpo"])))
            sep = " " * vao
            texto = "" + sep + titulo if lado == "left" else titulo + sep + ""
            borda = max(fol["x1"], tit["x1"])
            ox = 0 if lado == "left" else LADO
            rect = [(ox + borda - 120) * PT, fol["y0"] * PT, (ox + borda + 0.3) * PT, (max(fol["y1"], tit["y1"]) + 2) * PT]
            q = s.add("frame.create", spread={"kind": "parent", "index": i}, rect=rect, content="text", text=texto)
            s.add("selection.set", ids=[f"${q}.id"])
            s.add("style.paragraph.apply", name=estilo_nome("rodape", tit["fonte"], tit["corpo"], tit["cor"]))
            s.add("type.para", attrs={"align": "right"})
            inicio = 0 if lado == "left" else len((titulo + sep).encode())
            s.add("text.select", story=f"${q}.story", anchor=inicio, focus=inicio + 3)
            s.add("style.character.apply", name=st_f)
    for m in mestres.values():
        s.add("layout.pages.applyParent", pages=m["paginas"], parent=m["prefixo"])
    sem = [p["indice"] for p in pags if not p["mestre"]]
    if sem:
        s.add("layout.pages.applyParent", pages=sem, parent=None)

    s.add("layer.activate", id=1)
    for p in pags:
        pos = mapa[p["folio"]]
        sp = pos["spread"]

        def ret(r):
            return na_dupla(r, pos)

        def forma(f):
            if f["tipo"] == "caminho":
                rel["caminhos_omitidos"] += 1
                return
            x0, y0, x1, y1 = (float(f[k]) for k in ("x0", "y0", "x1", "y1"))
            if f["tipo"] == "traco":  # linha: vira um retângulo da espessura do traço
                e = max(float(f["espessura"]), 0.25) / PT0
                y0, y1 = (y0 - e / 2, y1 + e / 2) if y1 - y0 < e else (y0, y1)
                x0, x1 = (x0 - e / 2, x1 + e / 2) if x1 - x0 < e else (x0, x1)
            q = s.add("frame.create", spread=sp, rect=ret([x0, y0, x1, y1]), shape="rectangle", content="unassigned")
            s.add("object.fill", swatch=cor_nome(f["cor"]), ids=[f"${q}.id"])
            if float(f["opacidade"]) < 1:
                s.add("object.opacity", opacity=float(f["opacidade"]), ids=[f"${q}.id"])
            rel["formas"] += 1

        if p["fundo"]:
            q = s.add("frame.create", spread=sp, rect=ret([-SANGRIA, -SANGRIA, LADO + SANGRIA, LADO + SANGRIA]),
                      shape="rectangle", content="unassigned")
            s.add("object.fill", swatch=cor_nome(p["fundo"]), ids=[f"${q}.id"])
        quadros = [[float(im[f"quadro_{k}_mm"]) for k in ("x0", "y0", "x1", "y1")] for im in imagens_por_pag[p["folio"]]]

        def sobre_imagem(f):  # fio ou selo pequeno desenhado por cima de uma foto
            fx0, fy0, fx1, fy1 = (float(f[k]) for k in ("x0", "y0", "x1", "y1"))
            return any(q[0] - 0.5 <= fx0 and fx1 <= q[2] + 0.5 and q[1] - 0.5 <= fy0 and fy1 <= q[3] + 0.5
                       and (fx1 - fx0) * (fy1 - fy0) < 0.5 * (q[2] - q[0]) * (q[3] - q[1]) for q in quadros)

        fs = formas_por_pag[p["folio"]]
        for f in fs:
            if not sobre_imagem(f):
                forma(f)
        for im, q4 in zip(imagens_por_pag[p["folio"]], quadros):
            f = escolher_foto(im, tratadas)
            if p["folio"] in TROCAS:
                nome = TROCAS[p["folio"]]
                if nome in tratadas:
                    t = tratadas[nome]
                else:  # foto nova, sem tratamento: o original, convertido para CMYK
                    original = RAIZ.parent / "IMAGENS" / nome
                    with Image.open(original) as o:
                        t = {"caminho": imagem_cmyk(original), "w": o.width, "h": o.height, "autor": ""}
                caixa = cobrir(q4, t["w"], t["h"])
                f = {"caminho": t["caminho"], "caixa": caixa, "da_boneca": False, "autor": t["autor"],
                     "situacao": f"trocada a pedido por {TROCAS[p['folio']]}",
                     "ppi": round(t["w"] / (caixa[2] * AMPLIACAO / 25.4)),
                     "px_para_300ppi": f"{math.ceil(caixa[2] * AMPLIACAO / 25.4 * 300)}x{math.ceil(caixa[3] * AMPLIACAO / 25.4 * 300)}"}
            if p["folio"] in ENQUADRAR_NO_TOPO:
                f["caixa"] = [f["caixa"][0], q4[1], f["caixa"][2], f["caixa"][3]]
                f["situacao"] += "; encostada no alto do quadro"
            if p["folio"] in CLAREAR_BONECA:
                topo = min(l["y0"] for l in linhas_por_pag[p["folio"]] if l["papel"] != "rodape")
                f["caminho"], reducao = clarear_boneca(f["caminho"], topo, f["caixa"])
                f["situacao"] = f"boneca clareada (véu azul {reducao:.0%} mais leve)"
            if p["folio"] in ESCURECIDAS and tratadas:  # degradê refeito mais leve sobre o original
                g_ = escolher_foto({**im, "origem": ESCURECIDAS[p["folio"]], "confianca": "alta"}, tratadas)
                if not g_["da_boneca"]:
                    topo = min(l["y0"] for l in linhas_por_pag[p["folio"]] if l["papel"] != "rodape")
                    g_["caminho"], opac = escurecer(g_, topo, q4, nome=f"pag{p['folio']:03d}")
                    g_["situacao"] = f"original com degradê refeito ({opac:.0%} sob o texto)"
                    f = g_
            caminho = imagem_cmyk(f["caminho"]) if f["da_boneca"] else f["caminho"]  # boneca (RGB) vira CMYK
            q = s.add("frame.create", spread=sp, rect=ret(q4), content="graphic")
            s.add("file.place", path=caminho.as_posix(), frame=f"${q}.id")
            # a imagem inteira na posição e escala da boneca; o quadro recorta (x/y em coordenadas da dupla)
            x0, y0, w, h = f["caixa"]
            s.add("transform.set", content=True, ids=[f"${q}.id"], ref=0, x=(pos["ox"] + x0) * PT, y=y0 * PT,
                  width=w * PT, height=h * PT)
            rel["imagens"] += 1
            rel["fotos"].append({"folio": p["folio"], "quadro": im["arquivo"], "origem": im["origem"],
                                 "arquivo_usado": caminho.name, **{k: f[k] for k in ("situacao", "autor", "ppi", "px_para_300ppi")}})
            if f["autor"]:
                creditos.append((p, pos, q4, f["autor"], f["caixa"], RAIZ / "imagens" / im["arquivo"]))
        for f in fs:
            if sobre_imagem(f):
                forma(f)

    s.add("layer.activate", id=f"${camada_texto}.id")
    # revisão humana: as alterações do revisor entram no texto de cada cadeia antes de compor
    por_pagina = {p["folio"]: cadeias(blocos(linhas_por_pag[p["folio"]], hifenizadas)) for p in pags}
    originais = [texto_cadeia([b for col in c for b in col], hifenizadas) for p in pags for c in por_pagina[p["folio"]]]
    revisados, rel["revisao"] = revisao.aplicar(originais, revisao.carregar())
    folio_da_cadeia = [p["folio"] for p in pags for _ in por_pagina[p["folio"]]]
    revisados, manuais = revisao.aplicar_ajustes(revisados, folios=folio_da_cadeia)
    rel["revisao"] += manuais
    for linha in rel["revisao"]:
        linha["folio"] = folio_da_cadeia[linha["cadeia"]] if linha["cadeia"] != "" else ""
    excecoes = excecoes_hifenizacao(revisados)
    for palavra in excecoes:  # hifenização pt-BR (padrões do LibreOffice) no lugar da do DesignCraft
        s.add("hyphenation.addException", word=palavra)
    rel["excecoes_hifenizacao"] = len(excecoes)
    textos_revisados = iter(revisados)
    estilos_italico: set[str] = set()
    for p in pags:
        pos = mapa[p["folio"]]
        impar = p["folio"] % 2 == 1
        for cadeia in por_pagina[p["folio"]]:
            bs = [b for col in cadeia for b in col]
            texto_revisado = next(textos_revisados)
            ids = []
            for i, col in enumerate(cadeia):
                caixa = caixa_texto({"linhas": [l for b in col for l in b["linhas"]]}, impar)
                if i < len(cadeia) - 1:  # coluna cheia: o que não couber passa para a seguinte, como na boneca
                    ultima = col[-1]["linhas"][-1]  # folga menor que uma entrelinha: não cabe linha a mais
                    caixa[3] = ultima["y1"] + 0.6 * ultima["corpo"] * ex.PT_MM
                    if p["folio"] in APERTO:  # texto a mais: a coluna aproveita a mancha até o pé
                        caixa[3] = max(caixa[3], FUNDO_MANCHA)
                if i == 0:
                    q = s.add("frame.create", spread=pos["spread"], rect=na_dupla(caixa, pos), content="text",
                              text=texto_revisado)
                    ids.append(f"${q}.id")
                else:
                    q = s.add("text.thread", spread=pos["spread"], rect=na_dupla(caixa, pos), **{"from": ids[-1]})
                    ids.append(f"${q}.to")
                rel["quadros_texto"] += 1
            s.add("selection.set", ids=ids)
            s.add("style.paragraph.apply", name=estilo_nome(*bs[0]["estilo"]))
            it = estilo_italico(bs[0]["estilo"][1])
            for a, b_ in (italicos(texto_revisado) if it else []):
                nome_it = f"Itálico · {it[0]} {it[1]}"
                if nome_it not in estilos_italico:
                    estilos_italico.add(nome_it)
                    s.add("style.character.create", name=nome_it, chars={"fontFamily": it[0], "fontStyle": it[1]})
                s.add("text.select", story=f"{ids[0][:-3]}.story", anchor=a, focus=b_)
                s.add("style.character.apply", name=nome_it)
                rel["italicos"] = rel.get("italicos", 0) + 1
            s.add("selection.set", ids=ids)
            longos = [b["alinhamento"] for b in bs if len(b["linhas"]) > 2] or [b["alinhamento"] for b in bs]
            alinhamento = collections.Counter(longos).most_common(1)[0][0]
            if alinhamento != "left":
                s.add("type.para", attrs={"align": alinhamento})
            if p["folio"] in APERTO and ex.corrido(bs[0]["linhas"][0]):
                entreletra, menos = APERTO[p["folio"]]
                attrs = {"tracking": entreletra}
                if menos:
                    base = lead.get(bs[0]["estilo"], round(bs[0]["estilo"][2] * AMPLIACAO * 1.2, 1))
                    attrs["leading"] = {"kind": "points", "value": round(base - menos, 2)}
                s.add("type.char", attrs=attrs)
                rel["apertos"] = rel.get("apertos", 0) + 1
            # o último quadro acompanha o texto: nunca sobra texto escondido se a composição sair mais longa
            uma_linha = len(bs) == 1 and len(bs[0]["linhas"]) == 1
            opcoes = {"autoSize": "heightAndWidth", "noLineBreaks": True} if uma_linha else {"autoSize": "heightOnly"}
            s.add("object.textFrameOptions", ids=[ids[-1]], autoSizeReference="topLeft", **opcoes)

    # créditos das fotos de autor conhecido, na camada de texto (por cima da foto)
    if creditos:  # branco sobre foto escura, grafite sobre foto clara
        for sufixo, cor in (("claro", "[Paper]"), ("escuro", cor_nome("#26303b"))):
            s.add("style.paragraph.create", name=f"{ESTILO_CREDITO} · {sufixo}", para={"align": "right"},
                  chars={"fontFamily": "Libre Franklin", "fontStyle": "Regular", "size": round(4.5 * AMPLIACAO, 2), "tracking": 20,
                         "fill": cor, "leading": {"kind": "points", "value": round(5.5 * AMPLIACAO, 2)}})
    for p, pos, q4, autor, caixa_img, arquivo in creditos:
        rect = caixa_credito(q4, pos["lado"], bool(p["cor_capitulo"]) and p["modelo"] != "em-branco",
                             any(l["papel"] == "rodape" and l["texto"].isdigit() for l in linhas_por_pag[p["folio"]]))
        texto = f"Foto: {nome_proprio(autor)}"
        q = s.add("frame.create", spread=pos["spread"], rect=na_dupla(rect, pos), content="text", text=texto)
        s.add("selection.set", ids=[f"${q}.id"])
        s.add("style.paragraph.apply", name=f"{ESTILO_CREDITO} · {'escuro' if fundo_claro(arquivo, caixa_img, rect, texto) else 'claro'}")
        rel["creditos"] += 1

    if com_boneca:
        camada = s.add("layer.new", name="Boneca (referência)")
        for p in pags:
            pos = mapa[p["folio"]]
            q = s.add("frame.create", spread=pos["spread"], rect=[pos["ox"] * PT, 0, (pos["ox"] + LADO) * PT, LADO * PT], content="graphic")
            s.add("file.place", path=(RAIZ / "previews" / f"pag{p['folio']:03d}.jpg").as_posix(), frame=f"${q}.id")
            s.add("object.fit", mode="fitContentToFrame", ids=[f"${q}.id"])
        # no topo, oculta e sem impressão: ligar a camada mostra a página da boneca no lugar da remontada
        s.add("layer.set", id=f"${camada}.id", printable=False, visible=False, locked=True)
        s.add("layer.move", id=f"${camada}.id", to=0)
        s.add("layer.activate", id=1)
    s.add("selection.set", ids=[])
    return s, rel


def carregar(folios: set[int] | None):
    def ler(nome):
        with (RAIZ / "dados" / nome).open(encoding="utf-8-sig") as f:
            return list(csv.DictReader(f, delimiter=";"))
    todas = ler("paginas.csv")
    # cor de cada capítulo: o fundo da sua abertura (antes do filtro, para valer também num trecho do livro)
    cores = {r["capitulo"]: r["fundo"] for r in todas if r["modelo"] == "abertura-de-capitulo"}
    pags = [{"folio": int(r["folio"]), "fundo": r["fundo"] or None, "capitulo": r["capitulo"], "modelo": r["modelo"],
             "cor_capitulo": cores.get(r["capitulo"])} for r in todas]
    pags = [p for p in pags if (not folios or p["folio"] in folios) and p["folio"] not in EXCLUIR_FOLIOS]
    for i, p in enumerate(pags):
        p["indice"] = i
    linhas = collections.defaultdict(list)
    with (RAIZ / "dados" / "linhas.jsonl").open(encoding="utf-8") as f:
        for l in map(json.loads, f):
            if l["doc"] == "miolo":
                linhas[l["folio"]].append(l)
    imagens, formas = collections.defaultdict(list), collections.defaultdict(list)
    for r in ler("imagens.csv"):
        if r["doc"] == "miolo":
            imagens[int(r["folio"])].append(r)
    for r in ler("formas.csv"):
        if r["doc"] == "miolo":
            formas[int(r["folio"])].append(r)
    deslocar_impares(linhas, imagens, formas)
    return pags, linhas, imagens, formas


def deslocar_impares(linhas: dict, imagens: dict, formas: dict, d: float = DESLOCAMENTO_IMPAR) -> None:
    """Desloca para a lombada (x − d) tudo o que não sangra nas páginas ímpares: linhas, imagens e formas que não
    encostam em nenhuma borda lateral. O que sangra fica onde está."""
    def solto(x0: float, x1: float) -> bool:
        return x0 > 1 and x1 < LADO - 1
    for folio, ls in linhas.items():
        if folio % 2:
            for l in ls:
                l["x0"], l["x1"] = l["x0"] - d, l["x1"] - d
    for folio, ims in imagens.items():
        if folio % 2:
            for im in ims:
                if solto(float(im["quadro_x0_mm"]), float(im["quadro_x1_mm"])):
                    for k in ("x0_mm", "quadro_x0_mm", "quadro_x1_mm"):
                        im[k] = str(round(float(im[k]) - d, 2))
    for folio, fs in formas.items():
        if folio % 2:
            for f in fs:
                if solto(float(f["x0"]), float(f["x1"])):
                    f["x0"], f["x1"] = str(round(float(f["x0"]) - d, 2)), str(round(float(f["x1"]) - d, 2))


def semente(pags: list[dict]) -> dict:
    """Cria o documento vazio e devolve, por fólio, a dupla, o deslocamento x (mm) e o lado da página."""
    s = Script()
    s.add("file.new", width=LADO * PT, height=LADO * PT, pages=len(pags), startPage=pags[0]["folio"], facingPages=True,
          columns=2, gutter=7 * PT, margins={"top": 27 * PT, "bottom": 17 * PT, "inside": 19.2 * PT, "outside": 17.8 * PT},
          bleed=SANGRIA * PT, intent="print", title="Da crise à excelência")
    s.add("document.inspect")
    res = cli("script", "-", "--save", str(DC / "semente.designcraft"), entrada=s.texto())
    mapa = {}
    for sp in res["results"][1]["spreads"]:
        for pg in sp["pages"]:
            mapa[int(pg["name"])] = {"spread": sp["index"], "ox": round(pg["bounds"][0] / PT, 3), "lado": pg["side"]}
    return mapa


def exportar_cmyk(livro: str, n_paginas: int, destino: Path, lote: int = 30) -> Path:
    """PDF para a gráfica: PDF/X-4 com OutputIntent FOGRA39, conteúdo todo em CMYK (cores, fotos tratadas e
    imagens da boneca convertidas), sangria e marcas. X-4, não X-1a: o achatador de transparência do DesignCraft
    0.21.1 falha (Limit(TooLargeFloat) no fólio 24, limite de 512 MB por vez) e o X-4 dispensa achatar.
    Exporta em partes e junta sem recomprimir as fotos; o catálogo da primeira parte vale para o arquivo todo."""
    partes = []
    for ini in range(1, n_paginas + 1, lote):
        parte = destino.with_name(f"_parte_{ini:03d}.pdf")
        s = Script()
        s.add("file.exportPdf", path=parte.as_posix(), pages=f"{ini}-{min(ini + lote - 1, n_paginas)}", standard="x4",
              bleed=True, marks=True, title="Da crise à excelência")
        cli("script", "-", "--in", livro, entrada=s.texto())
        partes.append(parte)
    livro_pdf = ex.fitz.open(partes[0])
    for parte in partes[1:]:
        with ex.fitz.open(parte) as d:
            livro_pdf.insert_pdf(d)
    livro_pdf.save(destino)
    livro_pdf.close()
    for parte in partes:
        parte.unlink()
    return destino


def fora_de_cmyk(pdf: Path) -> list[str]:
    """O que no PDF ainda está em RGB: perfis ICC de 3 canais, DeviceRGB/CalRGB ou operadores rg/RG."""
    import re
    achados = []
    with ex.fitz.open(pdf) as d:
        for x in range(1, d.xref_length()):
            o = d.xref_object(x)
            if re.search(r"/DeviceRGB\b|/CalRGB\b", o) or (re.search(r"/N 3\b", o) and "/Range" in o):
                achados.append(f"objeto {x} em RGB")
        for pg in d:
            if re.search(rb"\b(rg|RG)\b", pg.read_contents()):
                achados.append(f"cor RGB no conteúdo da página {pg.number + 1}")
    return achados


def provas(pags: list[dict]) -> list[dict]:
    """PDF e PNG de cada página, e a diferença média de cada uma contra a boneca (0 = idêntica)."""
    pasta = RAIZ / "provas"
    pasta.mkdir(exist_ok=True)
    livro = str(DC / "livro.designcraft")
    s = Script()
    pdf = exportar_cmyk(livro, len(pags), pasta / "livro_impressao_cmyk.pdf")
    s.add("preflight.run", minPpi=240)
    s.add("document.inspect")
    res = cli("script", "-", "--in", livro, entrada=s.texto())
    validacao = subprocess.run([str(CLI), "validate-pdf", str(pdf), "--standard", "x4"], capture_output=True,
                               text=True, encoding="utf-8")
    print("validate-pdf x4:", "ok" if validacao.returncode == 0 else "FALHOU",
          (validacao.stdout + validacao.stderr).strip()[-600:])
    print("cores fora de CMYK no PDF:", fora_de_cmyk(pdf) or "nenhuma")
    excesso = [st for st in res["results"][1].get("stories", []) if st.get("overset")]
    linhas = []
    for p in pags:
        png = pasta / f"pag{p['folio']:03d}.png"
        cli("run", "--in", livro, "--page", str(p["indice"]), "--scale", f"{100 / 72:.4f}", "--export", str(png))
        a = Image.open(png)
        s_px = round(SANGRIA * PT * 100 / 72)  # o PNG inclui a sangria; a boneca, não
        a = a.crop((s_px, s_px, a.width - s_px, a.height - s_px))
        a.save(png)
        a = a.convert("L").resize((200, 200))
        b = Image.open(RAIZ / "previews" / f"pag{p['folio']:03d}.jpg").convert("L").resize((200, 200))
        for im in (a, b):  # 1 px = 1 mm; faixa lateral e rodapé mudaram de propósito: ficam fora da conta
            if p["folio"] % 2 == 1:
                im.paste(0, (199 - round(FAIXA), 0, 200, 200))
            im.paste(0, (0, 184, 200, 200))
        dif = ImageStat.Stat(ImageChops.difference(a, b)).mean[0] / 255
        linhas.append({"folio": p["folio"], "diferenca": round(dif, 4)})
    ex.gravar_csv(pasta / "comparacao.csv", linhas)
    # as prévias da camada Boneca (100 dpi, sem impressão) também aparecem como baixa resolução: ficam à parte
    avisos = collections.Counter(i["kind"] + (" (prévia da Boneca)" if "previews" in str(i) else "")
                                 for i in res["results"][0].get("issues", []))
    print(f"preflight: {dict(avisos)}; quadros com texto excedente: {len(excesso)}")
    return linhas


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--folios", help="intervalo de fólios, ex.: 24-25 (padrão: o livro todo)")
    ap.add_argument("--sem-boneca", action="store_true", help="não põe a camada de referência")
    ap.add_argument("--sem-provas", action="store_true")
    ap.add_argument("--so-provas", action="store_true",
                    help="refaz só o PDF de impressão e as provas do livro.designcraft já gerado")
    ap.add_argument("--fotos-da-boneca", action="store_true",
                    help="usa as imagens da boneca em vez das tratadas de ../SAIDA_CMYK")
    a = ap.parse_args()
    if not CLI.exists():
        raise SystemExit(f"designcraft-cli não encontrado em {CLI}")
    folios = None
    if a.folios:
        i, _, f = a.folios.partition("-")
        folios = set(range(int(i), int(f or i) + 1))

    pags, linhas, imagens, formas = carregar(folios)
    if a.so_provas:
        piores = sorted(provas(pags), key=lambda r: -r["diferenca"])[:8]
        print("páginas mais diferentes da boneca:", piores)
        return 0
    hif = ex.vocabulario_hifenizado([{"linhas": ls} for ls in linhas.values()])
    mapa = semente(pags)
    tratadas = {} if a.fotos_da_boneca else fotos_tratadas()
    script, rel = montar(pags, linhas, imagens, formas, mapa, hif, not a.sem_boneca, tratadas)
    (DC / "livro.dcs").write_text(script.texto(), encoding="utf-8")
    fotos = rel.pop("fotos")
    rev = rel.pop("revisao")
    ex.gravar_csv(RAIZ / "provas" / "revisao_aplicada.csv", rev)
    ex.gravar_csv(RAIZ / "provas" / "fotos.csv", fotos)
    print("revisão:", dict(collections.Counter(r["situacao"] for r in rev)))
    print(f"script: {len(script.passos)} passos; {rel}; fotos:",
          dict(collections.Counter(f["situacao"] for f in fotos)))
    cli("script", str(DC / "livro.dcs"), "--in", str(DC / "semente.designcraft"), "--save", str(DC / "livro.designcraft"))
    print("salvo:", DC / "livro.designcraft")
    if not a.sem_provas:
        piores = sorted(provas(pags), key=lambda r: -r["diferenca"])[:8]
        print("páginas mais diferentes da boneca:", piores)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
