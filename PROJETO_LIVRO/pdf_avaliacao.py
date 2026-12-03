"""PDFs leves para avaliação na tela, a partir dos PDFs de impressão em provas/ (não servem para imprimir):

- provas/avaliacao_capa.pdf: o revestimento da capa dura aberto (com a dobra, como sai da gráfica) e, em seguida,
  a 1ª e a 4ª capa como ficam no livro fechado (só a área do papelão);
- provas/avaliacao_miolo.pdf: o miolo em páginas duplas, como o livro aberto (a primeira página, à direita, sozinha).
"""
import io
from pathlib import Path

import fitz
from PIL import Image

import capa

PROVAS = Path(__file__).resolve().parent / "provas"
DPI = 110


def render(p: fitz.Page, clip: fitz.Rect) -> Image.Image:
    pix = p.get_pixmap(dpi=DPI, clip=clip, colorspace=fitz.csRGB)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def juntar(saida: fitz.Document, im: Image.Image) -> None:
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=72)
    pg = saida.new_page(width=im.width * 72 / DPI, height=im.height * 72 / DPI)
    pg.insert_image(pg.rect, stream=buf.getvalue())


def pdf_capa(destino: Path = PROVAS / "avaliacao_capa.pdf") -> Path:
    saida = fitz.open()
    mm = 72 / 25.4
    with fitz.open(PROVAS / "capa_externa_cmyk.pdf") as c:
        p = c[0]
        juntar(saida, render(p, p.bleedbox))  # revestimento inteiro, com a dobra
        t = p.trimbox  # tábuas + lombada
        primeira = fitz.Rect(t.x0 + (capa.PAINEL + capa.LOMBADA) * mm, t.y0, t.x1, t.y1)
        quarta = fitz.Rect(t.x0, t.y0, t.x0 + capa.PAINEL * mm, t.y1)
        juntar(saida, render(p, primeira))
        juntar(saida, render(p, quarta))
    saida.set_metadata({"title": "Da crise à excelência — capa para avaliação (não imprimir)"})
    saida.save(destino, garbage=3, deflate=True)
    return destino


def pdf_miolo(destino: Path = PROVAS / "avaliacao_miolo.pdf") -> Path:
    saida = fitz.open()
    with fitz.open(PROVAS / "livro_impressao_cmyk.pdf") as m:
        n = len(m)
        pag = lambda i: render(m[i], m[i].trimbox)
        primeira = pag(0)
        branco = Image.new("RGB", primeira.size, "white")
        duplas = [(None, 0)] + [(i, i + 1 if i + 1 < n else None) for i in range(1, n, 2)]
        for esq, dir_ in duplas:
            a = pag(esq) if esq is not None else branco
            b = pag(dir_) if dir_ is not None else branco
            d = Image.new("RGB", (a.width + b.width, a.height), "white")
            d.paste(a, (0, 0)); d.paste(b, (a.width, 0))
            juntar(saida, d)
    saida.set_metadata({"title": "Da crise à excelência — miolo para avaliação (não imprimir)"})
    saida.save(destino, garbage=3, deflate=True)
    return destino


if __name__ == "__main__":
    for d in (pdf_capa(), pdf_miolo()):
        print(d, round(d.stat().st_size / 1e6, 1), "MB")
