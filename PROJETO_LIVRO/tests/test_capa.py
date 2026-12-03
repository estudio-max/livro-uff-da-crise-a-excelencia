import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import capa as c  # noqa: E402
capa = c


A, P, L, S = c.AMP, c.PAINEL, c.LOMBADA, c.SANGRIA


@pytest.mark.parametrize("x, esperado", [(0, 0), (100, 100 * A), (200, P), (207.5, P + L / 2), (215, P + L),
                                         (415, 2 * P + L)])
def test_mapear_x_nas_tres_zonas_e_nas_bordas(x, esperado):
    assert c.mapear_x(x) == pytest.approx(esperado)


def test_mapear_x_com_zona_estende_a_formula_do_painel():
    assert c.mapear_x(212, "dir") == pytest.approx(P + L - 3 * A)
    assert c.mapear_x(203, "esq") == pytest.approx(203 * A)


def test_quadro_da_imagem_nao_passa_da_lombada_nem_da_dobra():
    esq = c.recortar_quadro(c.mapear_caixa([-30, -30, 202.7, 230], "esq"), "esq")
    assert esq == pytest.approx([-S, -S, P, P + S])
    dir_ = c.recortar_quadro(c.mapear_caixa([212, -30, 440, 230], "dir"), "dir")
    assert dir_ == pytest.approx([P + L, -S, 2 * P + L + S, P + S])


def test_ultimo_retangulo_de_cada_area():
    def r(x0, x1, cor):
        return {"x0": x0, "y0": -3, "x1": x1, "y1": 203, "cor": cor}
    formas = [r(-3, 203, "#9aa3ac"), r(-3, 202.7, "#f7f4ee"), r(-3, 202.7, "#14284b"), r(212, 418, "#9aa3ac"),
              r(212, 417.7, "#14284b"), r(232, 245, "#5e3a87")]
    assert [f["cor"] for f in c.ultimos_retangulos(formas)] == ["#14284b", "#14284b", "#5e3a87"]


def test_trecho_serifado_da_lombada_em_bytes_utf8():
    assert c.deslocamento_utf8(c.TEXTO_LOMBADA, c.TITULO_LOMBADA) == (0, 23)  # 21 letras, 2 acentuadas
    assert c.deslocamento_utf8("á Da crise", "Da crise") == (3, 11)


def test_titulo_cresce_para_cima_e_fio_acompanha():
    linhas = [{"papel": "titulo-capitulo", "x0": 234.0, "x1": 284.8, "y0": 118.1, "y1": 136.4, "corpo": 37.92},
              {"papel": "titulo-capitulo", "x0": 234.0, "x1": 311.2, "y0": 132.3, "y1": 150.7, "corpo": 37.92},
              {"papel": "texto", "x0": 234.0, "x1": 301.7, "y0": 153.9, "y1": 158.5, "corpo": 10.58}]
    formas = [{"x0": "233.9", "x1": "264.0", "y0": "112.7", "y1": "114.5"}]
    capa.ampliar_titulo(linhas, formas, fator=1.3)
    assert linhas[1]["y1"] == pytest.approx(150.7) and linhas[0]["corpo"] == pytest.approx(49.3, abs=0.01)
    assert linhas[0]["y0"] == pytest.approx(150.7 - (150.7 - 118.1) * 1.3)
    assert linhas[2]["y0"] == 153.9  # subtítulo não mexe
    assert float(formas[0]["y1"]) == pytest.approx(114.5 - (150.7 - 118.1) * 0.3)


def test_faixa_da_4capa_no_pe_do_painel_esquerdo():
    x0, y0, x1, y1 = capa.faixa_4capa(2048, 988)
    assert x0 == -capa.SANGRIA and x1 == capa.PAINEL
    assert y1 == capa.ALTURA + capa.SANGRIA and (y1 - y0) == pytest.approx((x1 - x0) * 988 / 2048)


def test_revestimento_528_por_270_do_orcamento():
    assert capa.LARGURA + 2 * capa.SANGRIA == pytest.approx(528) and capa.ALTURA + 2 * capa.SANGRIA == pytest.approx(270)
    assert capa.LOMBADA == pytest.approx(18 + 2 * 2.5)


def test_foto_do_painel_cobre_a_quina_do_papelao():
    x0, y0, x1, y1 = capa.cobrir_painel([-3.6, -3.6, 238.2, 238.2], "esq", d=8)
    assert x0 <= -8 and y0 <= -8 and y1 >= capa.ALTURA + 8 and x1 >= capa.PAINEL
    assert (x1 - x0) == pytest.approx(y1 - y0)  # sem distorcer
