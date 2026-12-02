import sys
from pathlib import Path

import fitz
import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import extrair as ex  # noqa: E402

PDF = ex.LIVRO / ex.PDFS["miolo"]


def linha(texto, x0, y0, pagina=1, papel="texto", corpo=9.98, fonte="LibreFranklinThin-Light", x1=None):
    return {"pagina": pagina, "x0": x0, "y0": y0, "x1": x1 or x0 + 75, "y1": y0 + 4,
            "papel": papel, "corpo": corpo, "fonte": fonte, "texto": texto}


def pagina(n, *linhas):
    return {"pdf": n, "folio": n + 2, "modelo": "texto", "imagens": [], "linhas": list(linhas)}


def textos(itens):
    return [i["texto"] for i in itens if i["tipo"] == "par"]


def test_desespacar_versal_espacada():
    assert ex.desespacar("C A P Í T U L O  0 2") == "CAPÍTULO 02"
    assert ex.desespacar("DA  C R I S E  À  E XC E L Ê N C I A") == "DA CRISE À EXCELÊNCIA"
    assert ex.desespacar("E XT E N SÃO") == "EXTENSÃO"
    assert ex.desespacar("C U LT U RA") == "CULTURA"
    assert ex.desespacar("G E STÃO  &  G OV E R N A N ÇA") == "GESTÃO & GOVERNANÇA"
    assert ex.desespacar("A UFF é a maior de todas") == "A UFF é a maior de todas"
    assert ex.desespacar("e a UFF é a casa") == "e a UFF é a casa"


def test_papel_por_fonte_corpo_e_posicao():
    assert ex.papel("SourceSerif4-SemiBold", 30.93, 50, "GESTÃO") == "titulo-capitulo"
    assert ex.papel("SourceSerif4-Light", 63.87, 30, "01") == "numero-capitulo"
    assert ex.papel("SourceSerif4-SemiBold", 14.97, 30, "Título") == "titulo"
    assert ex.papel("SourceSerif4-SemiBold", 10.97, 30, "Reitor") == "subtitulo"
    assert ex.papel("SourceSerif4-Italic", 11.98, 90, "citação") == "citacao"
    assert ex.papel("LibreFranklinThin-Bold", 24.95, 100, "R$ 52,8 milhões") == "numero-destaque"
    assert ex.papel("LibreFranklinThin-Light", 9.98, 60, "texto") == "texto"
    assert ex.papel("SourceSerif4-SemiBold", 8.98, 186.5, "24") == "rodape"
    assert ex.papel("SourceSerif4-SemiBold", 8.98, 186.5, "24", com_rodape=False) == "texto"
    assert ex.papel("LibreFranklinThin-SemiBold", 6.78, 20, "F I C H A  T É C N I C A") == "rotulo"


def test_juntar_desfaz_hifenizacao_respeitando_compostas():
    assert ex.juntar("o orça-", "mento integral", set()) == "o orçamento integral"
    assert ex.juntar("os pró-", "reitores e", {"pró-reitores"}) == "os pró-reitores e"
    assert ex.juntar("restaram R$", "6,85 milhões", set()) == "restaram R$ 6,85 milhões"


def test_ppi_efetivo_considera_rotacao():
    r = fitz.Rect(0, 0, 72, 144)  # 1 × 2 polegadas
    assert ex.ppi(300, 600, r, False) == 300
    assert ex.ppi(600, 300, r, True) == 300
    assert ex.ppi(100, 600, r, False) == 100
    assert ex.qualidade(300) == "ok" and ex.qualidade(200) == "baixa" and ex.qualidade(90) == "critica"


def test_dhash_reconhece_a_mesma_foto_reduzida_e_separa_outra():
    a = Image.new("RGB", (400, 300), "white")
    ImageDraw.Draw(a).rectangle((40, 40, 200, 260), fill="black")
    b = Image.new("RGB", (400, 300), "white")
    ImageDraw.Draw(b).ellipse((150, 20, 390, 200), fill="navy")
    assert ex.distancia(ex.dhash(a), ex.dhash(a.resize((100, 75)))) <= 4
    assert ex.distancia(ex.dhash(a), ex.dhash(b)) > 16


def test_paragrafos_reune_linhas_colunas_e_paginas():
    p1 = pagina(1,
                linha("A universidade abriu as", 19, 30), linha("contas à comunidade e", 19, 34.4),
                linha("Novo parágrafo sem", 19, 42), linha("continua na outra coluna", 104, 30))
    p2 = pagina(2, linha("e termina na outra página.", 18, 30))
    assert textos(ex.paragrafos([p1, p2], set())) == [
        "A universidade abriu as contas à comunidade e",
        "Novo parágrafo sem continua na outra coluna e termina na outra página.",
    ]


def test_paragrafos_titulo_grande_em_duas_linhas():
    t = dict(papel="titulo-capitulo", corpo=34, fonte="SourceSerif4-SemiBold")
    p = pagina(1, linha("Da crise", 150, 80, **t), linha("à excelência", 150, 87, **t))
    assert textos(ex.paragrafos([p], set())) == ["Da crise à excelência"]


def test_paragrafos_tabela_vira_linha_com_celulas():
    p = pagina(1,
               linha("Orçamento global", 19, 50, corpo=7.58, x1=45), linha("R$ 1,97 bi", 160, 50, corpo=7.58),
               linha("serviços terceirizados", 23, 56, corpo=7.58, x1=50), linha("R$ 9 mi/mês", 160, 56, corpo=7.58))
    assert textos(ex.paragrafos([p], set())) == ["Orçamento global · R$ 1,97 bi", "serviços terceirizados · R$ 9 mi/mês"]


def test_quadro_visivel_so_aceita_recorte_de_object_fit_cover():
    foto = fitz.Rect(-10, 126, 571, 515)              # mais larga que o quadro (cover)
    quadro = fitz.Rect(50, 126, 512, 515)             # coincide no eixo y, corta no x
    caixa_texto = fitz.Rect(53, 50, 516, 514)         # recorte de um bloco de texto por cima
    pagina = fitz.Rect(-9, -9, 576, 576)
    assert ex.quadro_visivel(foto, [pagina, caixa_texto, quadro]) == quadro
    sangrada = fitz.Rect(-9, -9, 576, 576)
    assert ex.quadro_visivel(sangrada, [caixa_texto]) == sangrada
    # grade de duas fotos: o recorte da foto da esquerda não serve para a da direita
    esq, dir_ = fitz.Rect(-122, -9, 396, 283), fitz.Rect(234, -9, 623, 283)
    q_esq, q_dir = fitz.Rect(-9, -9, 283, 283), fitz.Rect(286, -9, 571, 283)
    assert ex.quadro_visivel(esq, [q_esq, q_dir]) == q_esq
    assert ex.quadro_visivel(dir_, [q_esq, q_dir]) == q_dir


def test_unir_pedaco_de_linha_justificada_mas_nao_colunas():
    base = dict(pagina=1, y0=112.2, y1=115.8, fonte="LibreFranklinThin-Light", corpo=9.98, cor="#26303b", papel="texto")
    linhas = [{**base, "x0": 102.6, "x1": 107.0, "texto": "No"}]
    assert ex.unir_pedaco(linhas, {**base, "x0": 111.0, "x1": 123.0, "texto": "sentido"})
    assert linhas[0]["texto"] == "No sentido" and linhas[0]["x1"] == 123.0
    col1 = [{**base, "x0": 19.0, "x1": 97.0, "texto": "fim da coluna 1"}]
    assert not ex.unir_pedaco(col1, {**base, "x0": 104.0, "x1": 182.0, "texto": "coluna 2"})


def test_slug():
    assert ex.slug("GESTÃO & GOVERNANÇA") == "gestao-governanca"


@pytest.mark.skipif(not PDF.exists(), reason="PDF do miolo ausente")
def test_pdf_real_capitulo_1():
    _, pags = ex.ler_pdf(PDF, range(17, 24))
    ex.estruturar(pags)
    p24 = next(p for p in pags if p["pdf"] == 22)
    assert p24["folio"] == 24
    assert p24["capitulo"] == "GESTÃO & GOVERNANÇA"
    assert pags[0]["modelo"] == "abertura-de-capitulo"
    assert any(l["papel"] == "titulo" and l["texto"].startswith("A aritmética") for l in p24["linhas"])
    md = ex.markdown(ex.paragrafos(pags, set()), "teste")
    assert "Orçamento global · R$ 1,97 bi" in md
    assert "restaram R$ 6,85 milhões mensais" in md
    assert "# GESTÃO & GOVERNANÇA" in md
