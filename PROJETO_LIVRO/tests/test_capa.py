import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import capa as c  # noqa: E402


@pytest.mark.parametrize("x, esperado", [(0, 0), (100, 115), (200, 230), (207.5, 237.5), (215, 245), (415, 475)])
def test_mapear_x_nas_tres_zonas_e_nas_bordas(x, esperado):
    assert c.mapear_x(x) == pytest.approx(esperado)


def test_mapear_x_com_zona_estende_a_formula_do_painel():
    assert c.mapear_x(212, "dir") == pytest.approx(245 - 3 * 1.15)
    assert c.mapear_x(203, "esq") == pytest.approx(203 * 1.15)


def test_quadro_da_imagem_nao_passa_da_lombada_nem_da_sangria():
    esq = c.recortar_quadro(c.mapear_caixa([-3, -3, 202.7, 202.7], "esq"), "esq")
    assert esq == pytest.approx([-3, -3, 230, 233])
    dir_ = c.recortar_quadro(c.mapear_caixa([212, -3, 417.7, 202.7], "dir"), "dir")
    assert dir_ == pytest.approx([245, -3, 478, 233])


def test_ultimo_retangulo_de_cada_area():
    def r(x0, x1, cor):
        return {"x0": x0, "y0": -3, "x1": x1, "y1": 203, "cor": cor}
    formas = [r(-3, 203, "#9aa3ac"), r(-3, 202.7, "#f7f4ee"), r(-3, 202.7, "#14284b"), r(212, 418, "#9aa3ac"),
              r(212, 417.7, "#14284b"), r(232, 245, "#5e3a87")]
    assert [f["cor"] for f in c.ultimos_retangulos(formas)] == ["#14284b", "#14284b", "#5e3a87"]


def test_trecho_serifado_da_lombada_em_bytes_utf8():
    assert c.deslocamento_utf8(c.TEXTO_LOMBADA, c.TITULO_LOMBADA) == (0, 23)  # 21 letras, 2 acentuadas
    assert c.deslocamento_utf8("á Da crise", "Da crise") == (3, 11)
