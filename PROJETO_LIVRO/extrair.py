#!/usr/bin/env python3
"""Engenharia reversa da boneca do livro da UFF.

Lê os PDFs (miolo e capas) sem alterá-los e gera:
  textos/   Markdown por capítulo, com marcação de página e de imagem
  imagens/  imagens embutidas, exatamente como estão no PDF
  dados/    linhas.jsonl (cada linha de texto: caixa em mm, fonte, corpo, cor, papel),
            paginas.csv, imagens.csv (com resolução efetiva e arquivo de origem), estilos.csv
  design/tokens.json  formato, grade, paleta, estilos, capítulos e alertas medidos
  previews/ uma JPEG por página e folhas de miniaturas

Uso: python extrair.py [--paginas 22-23] [--sem-previews]
"""
from __future__ import annotations

import argparse
import collections
import csv
import io
import json
import re
import statistics
import unicodedata
from pathlib import Path

import fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageOps

PT_MM = 25.4 / 72
ESCALA = 0.998  # os corpos saem 0,2% abaixo do nominal no PDF (10 pt -> 9,98)
RAIZ = Path(__file__).resolve().parent
LIVRO = RAIZ.parent
PDFS = {
    "miolo": "03_miolo_200x200.pdf",
    "capa_externa": "01_capa_aberta_externa_415x200.pdf",
    "capa_interna": "02_capa_aberta_interna_415x200.pdf",
}
FIM_FRASE = tuple('.!?:;"”»)')
EXT_FOTOS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".heic", ".heif"}


def mm(v: float) -> float:
    return round(v * PT_MM, 1)


def hexcor(rgb) -> str:
    if isinstance(rgb, int):
        return "#%06x" % rgb
    if len(rgb) == 1:
        rgb = rgb * 3
    return "#%02x%02x%02x" % tuple(round(c * 255) for c in rgb[:3])


def espacado(t: str) -> bool:
    """Texto composto com entreletra largo, que o PDF devolve como 'C A P Í T U L O  0 2'."""
    toks = t.split()  # pares com kerning ("XT", "LT", "STÃO") vêm grudados
    # ponytail: neste livro só versal leva entreletra; versal comum com muitas palavras de uma letra seria falso positivo
    return len(toks) >= 4 and t == t.upper() and sum(len(x) == 1 for x in toks) / len(toks) >= 0.5


def desespacar(t: str) -> str:
    if not espacado(t):
        return t
    return " ".join(p.replace(" ", "") for p in re.split(r"\s{2,}", t.strip()))


def papel(fonte: str, corpo: float, y_mm: float, bruto: str, com_rodape: bool = True) -> str:
    """Papel editorial de uma linha, deduzido de fonte, corpo e posição."""
    serif = "Serif" in fonte
    if com_rodape and y_mm > 184 and corpo < 9.2:
        return "rodape"
    if espacado(bruto):
        return "rotulo"
    if serif and "Light" in fonte and corpo >= 40:
        return "numero-capitulo"
    if serif and corpo >= 26:
        return "titulo-capitulo"
    if "Italic" in fonte:
        return "citacao"
    if serif and corpo >= 14:
        return "titulo"
    if serif and "SemiBold" in fonte and corpo >= 10.4:
        return "subtitulo"
    if not serif and "Bold" in fonte and corpo >= 12:
        return "numero-destaque"
    return "texto"


def juntar(a: str, b: str, hifenizadas: set[str]) -> str:
    """Une duas linhas, desfazendo a hifenização de fim de linha."""
    if a.endswith("-") and len(a) > 1 and a[-2].isalpha() and b[:1].islower():
        inicio = re.split(r"\s", a)[-1][:-1]
        fim = re.split(r"[\s,.;:!?)]", b)[0]
        # ponytail: decide pelo vocabulário do próprio livro; palavra composta que só aparece quebrada perde o hífen
        if f"{inicio}-{fim}".lower() in hifenizadas:
            return a + b
        return a[:-1] + b
    return f"{a} {b}"


def ppi(px_w: int, px_h: int, rect: fitz.Rect, girada: bool) -> int:
    larg, alt = (rect.height, rect.width) if girada else (rect.width, rect.height)
    if larg <= 0 or alt <= 0:
        return 0
    return round(min(px_w / (larg / 72), px_h / (alt / 72)))


def dhash(im: Image.Image) -> int:
    g = im.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    p = g.load()
    v = 0
    for y in range(8):
        for x in range(8):
            v = v << 1 | (p[x, y] > p[x + 1, y])
    return v


def distancia(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def slug(t: str) -> str:
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


def unir_pedaco(linhas: list[dict], item: dict) -> bool:
    """O MuPDF parte em várias "linhas" uma linha justificada de espaços muito largos. Junta o pedaço à
    linha anterior da mesma linha de base, mesma fonte e vão menor que 1,5 corpo (a medianiz, 7 mm, é maior:
    colunas vizinhas nunca se juntam). Devolve True se juntou."""
    for ant in reversed(linhas[-12:]):
        if (abs(ant["y0"] - item["y0"]) < 0.3 and (ant["fonte"], ant["corpo"], ant["cor"]) == (item["fonte"], item["corpo"], item["cor"])
                and 0 <= item["x0"] - ant["x1"] < 1.5 * item["corpo"] * PT_MM):
            ant["texto"] += " " + item["texto"]
            ant["x1"], ant["y1"] = item["x1"], max(ant["y1"], item["y1"])
            return True
    return False


def quadro_visivel(r: fitz.Rect, recortes: list[fitz.Rect]) -> fitz.Rect:
    """Parte visível da imagem r: o recorte (clip) no padrão object-fit: cover, que coincide com a imagem
    num eixo e fica contido nela no outro; havendo vários, o mais centrado na imagem. Recortes de texto,
    da página ou da foto vizinha numa grade não passam."""
    def eixo(c0, c1, r0, r1) -> str | None:
        if abs(c0 - r0) < 1.5 and abs(c1 - r1) < 1.5:
            return "igual"
        return "contido" if c0 >= r0 - 1.5 and c1 <= r1 + 1.5 else None

    def encaixa(c: fitz.Rect) -> bool:
        ex, ey = eixo(c.x0, c.x1, r.x0, r.x1), eixo(c.y0, c.y1, r.y0, r.y1)
        return bool(ex and ey and "igual" in (ex, ey))

    def descentrado(c: fitz.Rect) -> float:
        return abs((c.x0 + c.x1) - (r.x0 + r.x1)) + abs((c.y0 + c.y1) - (r.y0 + r.y1))
    candidatos = [c for c in recortes if encaixa(c)]
    return (min(candidatos, key=lambda c: (descentrado(c), c.width * c.height)) & r) if candidatos else fitz.Rect(r)


# ---------------------------------------------------------------- leitura do PDF

def ler_pagina(pg: fitz.Page, n: int, com_rodape: bool) -> dict:
    t = pg.trimbox
    nomes = [f[3].split("+", 1)[-1] for f in pg.get_fonts()]

    linhas, substituidos = [], []
    flags = fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES
    for bi, b in enumerate(pg.get_text("dict", flags=flags)["blocks"]):
        for li in b.get("lines", []):
            spans = [s for s in li["spans"] if s["text"].strip()]
            if not spans:
                continue
            substituidos += [s["text"].strip() for s in spans if "Liberation" in s["font"]]  # glifo ausente na fonte do projeto
            dom = max(spans, key=lambda s: len(s["text"]))
            fonte = next((x for x in nomes if x.startswith(dom["font"])), dom["font"])
            bruto, fim = "", None
            for s in li["spans"]:  # vão horizontal grande na mesma linha = outra coluna (tabela, legenda + valor)
                bruto += (" · " if fim is not None and s["bbox"][0] - fim > 12 else "") + s["text"]
                fim = s["bbox"][2]
            r = fitz.Rect(li["bbox"])
            y_mm = mm(r.y0 - t.y0)
            item = {
                "pagina": n, "bloco": bi,
                "x0": mm(r.x0 - t.x0), "y0": y_mm, "x1": mm(r.x1 - t.x0), "y1": mm(r.y1 - t.y0),
                "fonte": fonte, "corpo": round(dom["size"], 2), "cor": hexcor(dom["color"]),
                "papel": papel(fonte, dom["size"], y_mm, bruto, com_rodape),
                "texto": desespacar(bruto).strip(),
            }
            if not unir_pedaco(linhas, item):
                linhas.append(item)

    area_t = t.width * t.height
    sangria = pg.bleedbox
    caixa = lambda r: {"x0": mm(r.x0 - t.x0), "y0": mm(r.y0 - t.y0), "x1": mm(r.x1 - t.x0), "y1": mm(r.y1 - t.y0)}

    fundo, areas, formas, recortes = None, collections.Counter(), [], []
    for dr in pg.get_drawings(extended=True):
        if dr["type"] == "clip":
            recortes.append(fitz.Rect(dr["scissor"]))
            continue
        if dr["type"] not in ("f", "s", "fs"):
            continue
        r = dr["rect"] & sangria
        if r.is_empty:
            continue  # marcas de corte, fora da sangria
        preenchida = dr["type"] != "s" and dr.get("fill")
        cor = hexcor(dr["fill"] if preenchida else dr.get("color") or (0,))
        if preenchida:
            areas[cor] += (r & t).width * (r & t).height / area_t
            if r.width * r.height >= 0.95 * area_t:
                fundo = cor  # o último retângulo de página inteira é o que aparece
                continue
        so_retangulos = all(it[0] in ("re", "qu") for it in dr["items"])
        formas.append({**caixa(r), "tipo": ("retangulo" if so_retangulos else "caminho") if preenchida else "traco",
                       "cor": cor, "opacidade": round(dr.get("fill_opacity") or dr.get("stroke_opacity") or 1, 2),
                       "espessura": round(dr.get("width") or 0, 2)})

    imagens, cobertura = [], 0.0
    for k, info in enumerate(pg.get_image_info(xrefs=True), 1):
        if info["xref"] <= 0:
            continue
        r = fitz.Rect(info["bbox"])
        a, b = info["transform"][:2]
        girada = abs(b) > abs(a)
        visivel = quadro_visivel(r, recortes) & sangria
        cobertura += (visivel & t).width * (visivel & t).height / area_t if not visivel.is_empty else 0
        imagens.append({
            "ordem": k, "xref": info["xref"], "px_w": info["width"], "px_h": info["height"],
            **caixa(r), "visivel": caixa(visivel),
            "larg_mm": mm(r.width), "alt_mm": mm(r.height),
            "sangrada": visivel.x0 < t.x0 - 1 or visivel.y0 < t.y0 - 1 or visivel.x1 > t.x1 + 1 or visivel.y1 > t.y1 + 1,
            "ppi": ppi(info["width"], info["height"], r, girada),
        })
    return {"pdf": n, "linhas": linhas, "imagens": imagens, "substituidos": substituidos, "formas": formas,
            "cobertura": round(min(cobertura, 1.0), 2), "fundo": fundo, "areas": areas, "fontes": nomes}


def ler_pdf(caminho: Path, paginas=None, com_rodape: bool = True) -> tuple[fitz.Document, list[dict]]:
    doc = fitz.open(caminho)
    nums = paginas or range(1, doc.page_count + 1)
    return doc, [ler_pagina(doc[n - 1], n, com_rodape) for n in nums]


# ---------------------------------------------------------------- estrutura

def estruturar(pags: list[dict]) -> None:
    """Preenche fólio, capítulo (pelo título corrente do rodapé) e modelo de página."""
    difs = []
    for p in pags:
        rod = [l["texto"] for l in p["linhas"] if l["papel"] == "rodape"]
        num = next((int(x) for x in rod if x.isdigit()), None)
        p["corrente"] = next((x for x in rod if not x.isdigit()), None)
        if num:
            difs.append(num - p["pdf"])
    desloc = statistics.mode(difs) if difs else 0
    capitulo = "PRÉ-TEXTUAIS"  # até a primeira abertura; o título corrente ali é o do livro
    aberto = False
    for p in pags:
        p["folio"] = p["pdf"] + desloc
        p["modelo"] = modelo(p)
        aberto = aberto or p["modelo"] == "abertura-de-capitulo"
        if aberto and p["corrente"]:
            capitulo = p["corrente"]
        p["capitulo"] = capitulo


def modelo(p: dict) -> str:
    papeis = {l["papel"] for l in p["linhas"]}
    chars = sum(len(l["texto"]) for l in p["linhas"] if l["papel"] != "rodape")
    if "titulo-capitulo" in papeis:
        return "abertura-de-capitulo"
    if p["cobertura"] >= 0.85 and chars < 400:
        return "foto-de-pagina-inteira"
    if not chars and not p["imagens"]:
        return "em-branco"
    nome = "texto-com-imagem" if p["imagens"] else "texto"
    if "numero-destaque" in papeis:
        nome += "+destaques"
    return nome


def vocabulario_hifenizado(pags: list[dict]) -> set[str]:
    return {w.lower().strip(".,;:!?()\"'”“") for p in pags for l in p["linhas"]
            for w in l["texto"].split() if re.search(r"\w-\w", w)}


def continua(ant: dict, l: dict) -> bool:
    """A linha l é a próxima linha do mesmo parágrafo que terminou na linha ant (mesma coluna, entrelinha curta).

    No corpo do livro o passo entre linhas é 1,42–1,51 corpo e entre parágrafos 2,24 ou mais; o corte é 1,9.
    """
    return (ant["pagina"] == l["pagina"] and ant["papel"] == l["papel"] and ant["fonte"] == l["fonte"]
            and abs(ant["corpo"] - l["corpo"]) < 0.5 and abs(ant["x0"] - l["x0"]) < 3
            and 0 < l["y0"] - ant["y0"] <= 1.9 * l["corpo"] * PT_MM)


def corrido(l: dict) -> bool:
    """Texto corrido (corpo ~10 pt), o único que pode continuar em outra coluna ou página."""
    return l["papel"] == "texto" and l["corpo"] >= 9


def mesma_linha(ant: dict, l: dict) -> bool:
    """l está na mesma linha de base de ant, à direita dela (outra coluna da mesma linha)."""
    return (ant["pagina"] == l["pagina"] and "numero-destaque" not in (ant["papel"], l["papel"])
            and abs(ant["y0"] - l["y0"]) < 0.8 and l["x0"] >= ant["x1"] - 0.5)


def paragrafos(pags: list[dict], hifenizadas: set[str]) -> list[dict]:
    """Marcas de página e parágrafos; reúne o parágrafo que o PDF quebra entre blocos, colunas ou páginas."""
    itens, atual, ultimo_texto = [], None, None
    for p in pags:
        itens.append({"tipo": "pagina", "p": p})
        for l in p["linhas"]:
            if l["papel"] == "rodape":
                continue
            if atual and mesma_linha(atual["ultima"], l):  # célula seguinte de tabela, sumário ou lista
                atual["texto"] += " · " + l["texto"]
                atual["ultima"] = l
                continue
            if atual and continua(atual["ultima"], l):
                destino = atual
            elif (corrido(l) and ultimo_texto and not ultimo_texto["texto"].endswith(FIM_FRASE)
                    and l["texto"][:1].islower()):
                destino = ultimo_texto  # parágrafo que segue na coluna ou página seguinte
            else:
                atual = {"tipo": "par", "papel": l["papel"], "texto": l["texto"], "ultima": l}
                itens.append(atual)
                ultimo_texto = atual if corrido(l) else None
                continue
            destino["texto"] = juntar(destino["texto"], l["texto"], hifenizadas)
            destino["ultima"] = l
            atual = destino
    return itens


MARCAS = {"titulo-capitulo": "# ", "titulo": "## ", "subtitulo": "### ", "rotulo": "#### ",
          "numero-capitulo": "#### ", "citacao": "> "}


def markdown(itens: list[dict], titulo: str) -> str:
    out = [f"<!-- {titulo} — extraído de PDF por extrair.py; revise antes de usar como original -->"]
    for it in itens:
        if it["tipo"] == "pagina":
            p = it["p"]
            rot = f"página {p['folio']} (pdf {p['pdf']})" if p.get("folio") else f"pdf {p['pdf']}"
            out.append(f"\n<!-- {rot} · {p.get('modelo', '')} -->")
            for im in p["imagens"]:
                arq = im.get("arquivo", f"xref{im['xref']}")  # sem nome enquanto as imagens não foram gravadas
                out.append(f"![{arq}](../imagens/{arq})")
        elif it["papel"] == "numero-destaque":
            out.append(f"\n**{it['texto']}**")
        else:
            out.append("\n" + MARCAS.get(it["papel"], "") + it["texto"])
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- imagens

def abrir_reduzida(dado) -> Image.Image:
    im = Image.open(dado)
    im.draft("RGB", (512, 512))
    return ImageOps.exif_transpose(im)


def indexar_origens(pasta: Path) -> list[dict]:
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
    except ImportError:
        pass
    origens = []
    for arq in sorted(pasta.iterdir()) if pasta.is_dir() else []:
        if arq.suffix.lower() not in EXT_FOTOS:
            continue
        try:
            with Image.open(arq) as bruta:
                tam = ImageOps.exif_transpose(bruta).size if bruta.getexif().get(274, 1) in (5, 6, 7, 8) else bruta.size
            origens.append({"arquivo": arq.name, "hash": dhash(abrir_reduzida(arq)), "w": tam[0], "h": tam[1]})
        except Exception as e:
            print(f"  aviso: não abri {arq.name}: {e}")
    return origens


def salvar_imagens(doc: fitz.Document, pags: list[dict], destino: Path, prefixo: str,
                   origens: list[dict]) -> None:
    destino.mkdir(parents=True, exist_ok=True)
    salvos: dict[int, dict] = {}
    for p in pags:
        for im in p["imagens"]:
            if im["xref"] not in salvos:
                info = doc.extract_image(im["xref"])
                base = f"pag{p['folio']:03d}" if p.get("folio") else prefixo
                arq = f"{base}_{im['ordem']}.{info['ext']}"
                (destino / arq).write_bytes(info["image"])
                reg = {"arquivo": arq, "cor": info.get("cs-name", ""), "origem": "", "dist": "", "confianca": ""}
                if origens:
                    try:
                        pdf_im = abrir_reduzida(io.BytesIO(info["image"]))
                        hs = [dhash(pdf_im.rotate(g, expand=True)) for g in (0, 90, 180, 270)]
                        d, i = min((min(distancia(h, o["hash"]) for h in hs), i) for i, o in enumerate(origens))
                        o = origens[i]
                    except Exception:  # imagem que o Pillow não decodifica fica sem origem
                        d, o = 99, None
                    if o and d <= 16:
                        reg.update(origem=o["arquivo"], dist=d, confianca="alta" if d <= 10 else "baixa",
                                   origem_w=o["w"], origem_h=o["h"])
                salvos[im["xref"]] = reg
            reg = salvos[im["xref"]]
            im.update({k: v for k, v in reg.items()})
            if reg.get("origem_w"):
                larg_pol = im["larg_mm"] / 25.4
                alt_pol = im["alt_mm"] / 25.4
                im["ppi_origem"] = round(min(reg["origem_w"] / larg_pol, reg["origem_h"] / alt_pol)) if larg_pol else 0


def qualidade(v: int) -> str:
    return "ok" if v >= 240 else "baixa" if v >= 150 else "critica"


# ---------------------------------------------------------------- gravação

def gravar_csv(caminho: Path, linhas: list[dict]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", newline="", encoding="utf-8-sig") as f:
        if not linhas:
            return
        w = csv.DictWriter(f, fieldnames=list(linhas[0]), delimiter=";")
        w.writeheader()
        w.writerows(linhas)


def moda(vals, n=4):
    return [v for v, _ in collections.Counter(vals).most_common(n)]


def tokens(pags: list[dict]) -> dict:
    folio = {p["pdf"]: p["folio"] for p in pags}
    corpo = [l for p in pags for l in p["linhas"] if l["papel"] == "texto" and 9.9 < l["corpo"] < 10.1]
    impar = [l for l in corpo if folio[l["pagina"]] % 2]
    par = [l for l in corpo if not folio[l["pagina"]] % 2]
    paleta = collections.Counter()
    for p in pags:
        paleta.update(p["areas"])
    estilos = collections.Counter()
    exemplo = {}
    for p in pags:
        for l in p["linhas"]:
            k = (l["papel"], l["fonte"], round(l["corpo"] / ESCALA, 1), l["cor"])
            estilos[k] += len(l["texto"])
            exemplo.setdefault(k, p["folio"])
    caps = []
    for p in pags:
        if not caps or caps[-1]["nome"] != p["capitulo"]:
            caps.append({"nome": p["capitulo"], "folio_inicial": p["folio"], "cor_abertura": None})
        caps[-1]["folio_final"] = p["folio"]
        if p["modelo"] == "abertura-de-capitulo":
            caps[-1]["cor_abertura"] = p["fundo"]
    fontes = collections.Counter(f for p in pags for f in set(p["fontes"]))
    return {
        "formato": {},  # preenchido em main()
        "grade_medida": {
            "corpo_x0_paginas_impares_mm": moda([l["x0"] for l in impar]),
            "corpo_x1_paginas_impares_mm": moda([l["x1"] for l in impar]),
            "corpo_x0_paginas_pares_mm": moda([l["x0"] for l in par]),
            "corpo_x1_paginas_pares_mm": moda([l["x1"] for l in par]),
            "topo_texto_mm_p5": round(statistics.quantiles([l["y0"] for l in corpo], n=20)[0], 1) if len(corpo) > 20 else None,
            "pe_texto_mm_p95": round(statistics.quantiles([l["y1"] for l in corpo], n=20)[-1], 1) if len(corpo) > 20 else None,
        },
        "paleta_por_area": [{"cor": c, "paginas_equivalentes": round(a, 1)} for c, a in paleta.most_common(16)],
        "estilos": [{"papel": k[0], "fonte": k[1], "corpo_pt": k[2], "cor": k[3], "caracteres": v, "exemplo_pagina": exemplo[k]}
                    for k, v in estilos.most_common() if v >= 20],
        "capitulos": caps,
        "fontes": dict(fontes.most_common()),
        "alertas": {
            "glifos_em_fonte_substituta": [{"folio": p["folio"], "caracteres": "".join(sorted(set(p["substituidos"])))}
                                           for p in pags if p["substituidos"]],
            "imagens_criticas_<150ppi": sum(1 for p in pags for im in p["imagens"] if im["ppi"] < 150),
            "imagens_baixas_150a239ppi": sum(1 for p in pags for im in p["imagens"] if 150 <= im["ppi"] < 240),
        },
    }


def folhas(doc: fitz.Document, pags: list[dict], destino: Path) -> None:
    destino.mkdir(parents=True, exist_ok=True)
    larg, cols, lins = 150, 8, 6
    miniaturas = []
    for p in pags:
        pg = doc[p["pdf"] - 1]
        pix = pg.get_pixmap(clip=pg.trimbox, dpi=100)
        im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        im.save(destino / f"pag{p['folio']:03d}.jpg", quality=80)
        miniaturas.append((p["folio"], im.resize((larg, round(larg * im.height / im.width)))))
    por = cols * lins
    for s in range(0, len(miniaturas), por):
        lote = miniaturas[s:s + por]
        folha = Image.new("RGB", (cols * (larg + 6), lins * (larg + 18)), "white")
        dr = ImageDraw.Draw(folha)
        for i, (folio, im) in enumerate(lote):
            x, y = (i % cols) * (larg + 6), (i // cols) * (larg + 18)
            folha.paste(im, (x, y + 14))
            dr.text((x + 2, y + 1), str(folio), fill="red")
        folha.save(destino / f"folha_{lote[0][0]:03d}-{lote[-1][0]:03d}.png")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pasta-pdf", type=Path, default=LIVRO)
    ap.add_argument("--imagens-origem", type=Path, default=LIVRO / "IMAGENS")
    ap.add_argument("--saida", type=Path, default=RAIZ)
    ap.add_argument("--paginas", help="intervalo de páginas do PDF do miolo, ex.: 22-23")
    ap.add_argument("--sem-previews", action="store_true")
    a = ap.parse_args()

    print("indexando originais em", a.imagens_origem)
    origens = indexar_origens(a.imagens_origem)
    paginas = None
    if a.paginas:
        i, _, f = a.paginas.partition("-")
        paginas = range(int(i), int(f or i) + 1)

    doc, pags = ler_pdf(a.pasta_pdf / PDFS["miolo"], paginas)
    estruturar(pags)
    salvar_imagens(doc, pags, a.saida / "imagens", "miolo", origens)

    hif = vocabulario_hifenizado(pags)
    textos, dados = a.saida / "textos", a.saida / "dados"
    textos.mkdir(parents=True, exist_ok=True)
    dados.mkdir(parents=True, exist_ok=True)
    ordem = list(dict.fromkeys(p["capitulo"] for p in pags))
    for i, cap in enumerate(ordem):
        sel = [p for p in pags if p["capitulo"] == cap]
        (textos / f"{i:02d}_{slug(cap)}.md").write_text(markdown(paragrafos(sel, hif), cap), encoding="utf-8")

    capas = []
    for nome in ("capa_externa", "capa_interna"):
        cdoc, cpags = ler_pdf(a.pasta_pdf / PDFS[nome], com_rodape=False)
        for p in cpags:
            p.update(folio=None, capitulo=nome, modelo="capa")
        salvar_imagens(cdoc, cpags, a.saida / "imagens", nome, origens)
        (textos / f"{nome}.md").write_text(markdown(paragrafos(cpags, hif), nome.replace("_", " ")), encoding="utf-8")
        capas += [(nome, p) for p in cpags]

    with (dados / "linhas.jsonl").open("w", encoding="utf-8") as f:
        for doc_nome, p in [("miolo", p) for p in pags] + capas:
            for l in p["linhas"]:
                f.write(json.dumps({"doc": doc_nome, "folio": p["folio"], **l}, ensure_ascii=False) + "\n")
    gravar_csv(dados / "paginas.csv", [{
        "pdf": p["pdf"], "folio": p["folio"], "capitulo": p["capitulo"], "modelo": p["modelo"],
        "fundo": p["fundo"] or "", "imagens": len(p["imagens"]), "cobertura_imagem": p["cobertura"],
        "caracteres": sum(len(l["texto"]) for l in p["linhas"] if l["papel"] != "rodape"),
    } for p in pags])
    gravar_csv(dados / "imagens.csv", [{
        "doc": doc_nome, "folio": p["folio"] or "", "pdf": p["pdf"], "ordem": im["ordem"], "arquivo": im["arquivo"],
        "px_w": im["px_w"], "px_h": im["px_h"], "x0_mm": im["x0"], "y0_mm": im["y0"],
        "larg_mm": im["larg_mm"], "alt_mm": im["alt_mm"],
        **{f"quadro_{k}_mm": v for k, v in im["visivel"].items()}, "sangrada": im["sangrada"],
        "ppi_no_pdf": im["ppi"], "qualidade": qualidade(im["ppi"]), "cor": im["cor"],
        "origem": im["origem"], "dist_hash": im["dist"], "confianca": im["confianca"],
        "ppi_se_usar_origem": im.get("ppi_origem", ""),
    } for doc_nome, p in [("miolo", p) for p in pags] + capas for im in p["imagens"]])
    gravar_csv(dados / "formas.csv", [{"doc": doc_nome, "folio": p["folio"] or "", "pdf": p["pdf"], **f}
                                      for doc_nome, p in [("miolo", p) for p in pags] + capas for f in p["formas"]])
    tk = tokens(pags)
    pg0 = doc[0]
    tk["formato"] = {
        "refile_mm": [mm(pg0.trimbox.width), mm(pg0.trimbox.height)],
        "sangria_mm": mm(pg0.trimbox.x0 - pg0.bleedbox.x0),
        "area_de_marcas_mm": mm(pg0.trimbox.x0 - pg0.mediabox.x0),
        "paginas_pdf": doc.page_count,
        "folio_da_primeira_pagina": pags[0]["folio"],
    }
    gravar_csv(dados / "estilos.csv", tk["estilos"])
    (a.saida / "design").mkdir(parents=True, exist_ok=True)
    (a.saida / "design" / "tokens.json").write_text(json.dumps(tk, ensure_ascii=False, indent=2), encoding="utf-8")

    if not a.sem_previews:
        folhas(doc, pags, a.saida / "previews")
    print(f"ok: {len(pags)} páginas, {sum(len(p['imagens']) for p in pags)} imagens, {len(ordem)} capítulos")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
