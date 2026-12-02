"""PDF leve para avaliação na tela: capa aberta externa, miolo em páginas duplas (como o livro aberto) e capa
interna, em JPEG de baixa resolução, a partir dos PDFs de impressão em provas/. Não serve para imprimir."""
import io
import sys
from pathlib import Path

import fitz
from PIL import Image

PROVAS = Path(__file__).resolve().parent / "provas"
DPI = 110


def pagina(doc: fitz.Document, i: int) -> Image.Image:
    p = doc[i]
    pix = p.get_pixmap(dpi=DPI, clip=p.trimbox, colorspace=fitz.csRGB)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def juntar(saida: fitz.Document, im: Image.Image) -> None:
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=72)
    pg = saida.new_page(width=im.width * 72 / DPI, height=im.height * 72 / DPI)
    pg.insert_image(pg.rect, stream=buf.getvalue())


def main(destino: Path = PROVAS / "livro_para_avaliacao.pdf") -> Path:
    saida = fitz.open()
    with fitz.open(PROVAS / "capa_externa_cmyk.pdf") as c:
        juntar(saida, pagina(c, 0))
    with fitz.open(PROVAS / "livro_impressao_cmyk.pdf") as m:
        n = len(m)
        primeira = pagina(m, 0)  # fólio 3: página da direita, sozinha
        branco = Image.new("RGB", primeira.size, "white")
        duplas = [(None, 0)] + [(i, i + 1 if i + 1 < n else None) for i in range(1, n, 2)]
        for esq, dir_ in duplas:
            a = pagina(m, esq) if esq is not None else branco
            b = pagina(m, dir_) if dir_ is not None else branco
            d = Image.new("RGB", (a.width + b.width, a.height), "white")
            d.paste(a, (0, 0)); d.paste(b, (a.width, 0))
            juntar(saida, d)
    with fitz.open(PROVAS / "capa_interna_cmyk.pdf") as c:
        juntar(saida, pagina(c, 0))
    saida.set_metadata({"title": "Da crise à excelência — PDF para avaliação (não imprimir)"})
    saida.save(destino, garbage=3, deflate=True)
    return destino


if __name__ == "__main__":
    d = main(*(Path(a) for a in sys.argv[1:]))
    print(d, round(d.stat().st_size / 1e6, 1), "MB")
