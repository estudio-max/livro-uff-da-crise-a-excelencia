import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gerar_designcraft as g  # noqa: E402


def l(x0, y0, x1, texto="linha", papel="texto", corpo=9.98, fonte="LibreFranklinThin-Light", cor="#26303b"):
    return {"pagina": 1, "x0": x0, "y0": y0, "x1": x1, "y1": y0 + 3.6, "texto": texto,
            "papel": papel, "corpo": corpo, "fonte": fonte, "cor": cor}


def test_fonte_dc_separa_familia_e_peso():
    assert g.fonte_dc("LibreFranklinThin-SemiBold") == ("Libre Franklin", "SemiBold")
    assert g.fonte_dc("SourceSerif4-Italic") == ("Source Serif 4", "Italic")
    assert g.fonte_dc("LiberationSerif") == ("Liberation Serif", "Regular")


def test_estilo_nome_usa_corpo_nominal_e_nome_da_cor():
    assert g.estilo_nome("texto", "LibreFranklinThin-Light", 9.98, "#26303b") == "Texto 11.5 Libre Franklin Light · Grafite texto"  # 10 pt da boneca ampliado 15%


def test_alinhamento_pelas_bordas_das_linhas():
    assert g.alinhamento([l(19, 30, 97), l(19, 35, 97), l(19, 40, 60)]) == "leftJustified"
    assert g.alinhamento([l(19, 30, 90), l(19, 35, 96), l(19, 40, 60)]) == "left"
    assert g.alinhamento([l(40, 30, 80), l(30, 35, 90)]) == "center"
    assert g.alinhamento([l(40, 30, 97), l(60, 35, 97)]) == "right"
    assert g.alinhamento([l(19, 30, 60)]) == "left"


def test_blocos_um_quadro_por_paragrafo_e_rodape_fora():
    ls = [l(19, 30, 97, "o orça-"), l(19, 35.3, 97, "mento integral"), l(19, 45, 97, "Outro."),
          l(150, 187, 180, "GESTÃO", papel="rodape")]
    bs = g.blocos(ls, set())
    assert [b["texto"] for b in bs] == ["o orçamento integral", "Outro."]


def test_cadeias_juntam_coluna_e_encadeiam_a_seguinte():
    ls = [l(19, 30, 97, "Primeiro parágrafo."), l(19, 37.9, 97, "Segundo parágrafo que segue"),
          l(104, 30, 182, "na outra coluna."),
          l(19, 120, 97, "Título", papel="titulo", corpo=14.97, fonte="SourceSerif4-SemiBold"),
          l(19, 130, 97, "Depois do título.")]
    cs = g.cadeias(g.blocos(ls, set()))
    assert [[len(col) for col in c] for c in cs] == [[2, 1], [1], [1]]
    corrido = [b for col in cs[0] for b in col]
    assert g.texto_cadeia(corrido, set()) == "Primeiro parágrafo.\nSegundo parágrafo que segue na outra coluna."


def test_caixa_texto_encosta_na_coluna_e_folga_embaixo():
    b = {"linhas": [l(19, 30, 95.5), l(19, 35.3, 94.0)]}
    x0, y0, x1, y1 = g.caixa_texto(b, impar=True)
    assert (x0, y0, x1) == (19, 30, 97.0) and y1 > 38.9
    solo = {"linhas": [l(19, 30, 60)]}
    assert g.caixa_texto(solo, impar=True)[2] == pytest.approx(61.5)


def test_sangria_da_lombada_e_coordenadas_da_dupla():
    assert g.limitar_lombada([-3, -3, 203, 203], "left") == [-3, -3, 200, 203]
    assert g.limitar_lombada([-3, -3, 203, 203], "right") == [0, -3, 203, 203]
    r = g.na_dupla([10, 20, 30, 40], {"ox": 200.0, "lado": "right"})
    assert r == pytest.approx([210 * g.PT, 20 * g.PT, 230 * g.PT, 40 * g.PT])


def test_faixa_lateral_na_borda_externa_com_sangria_e_texto_centrado():
    S = g.SANGRIA
    faixa, texto, giro = g.faixa_lateral_caixas("right")
    assert faixa == pytest.approx([190.0, -S, 200 + S, 200 + S]) and giro == -90
    assert (texto[0] + texto[2]) / 2 == pytest.approx(195.0)
    # a faixa não invade a mancha (texto começa a 17,6 mm da borda)
    assert g.FAIXA < g.MANCHA["left"] and g.LADO - g.FAIXA > g.MANCHA["right"]


def _textura(tmp_path):
    """Foto 'original' com textura (pontos de interesse) e a 'boneca': um recorte dela, reduzido à metade."""
    import numpy as np
    from PIL import Image, ImageFilter
    rng = np.random.default_rng(7)
    original = Image.fromarray(rng.integers(0, 255, (1200, 1600), dtype=np.uint8)).filter(ImageFilter.GaussianBlur(2)).convert("RGB")
    tratada, boneca = tmp_path / "tratada.png", tmp_path / "boneca.png"
    original.save(tratada)
    original.crop((200, 100, 1400, 1000)).resize((600, 450)).save(boneca)
    return boneca, tratada


def test_registrar_acha_escala_e_recorte_da_boneca(tmp_path):
    boneca, tratada = _textura(tmp_path)
    escala, tx, ty, pontos = g.registrar(boneca, tratada)
    assert escala == pytest.approx(0.5, abs=0.01) and tx == pytest.approx(-100, abs=2) and ty == pytest.approx(-50, abs=2)
    assert pontos >= 20


def test_escolher_foto_alinha_pelo_conteudo_e_calcula_ppi(tmp_path, monkeypatch):
    boneca, tratada = _textura(tmp_path)
    monkeypatch.setattr(g, "RAIZ", tmp_path.parent)
    im = {"arquivo": boneca.name, "origem": "FOTO 1.jpg", "confianca": "alta", "px_w": "600", "px_h": "450",
          "x0_mm": "0", "y0_mm": "0", "larg_mm": "120", "alt_mm": "90"}
    (tmp_path.parent / "imagens").mkdir(exist_ok=True)
    (tmp_path.parent / "imagens" / boneca.name).write_bytes(boneca.read_bytes())
    tratadas = {"FOTO 1.jpg": {"caminho": tratada, "w": 1600, "h": 1200, "autor": "Ana"}}
    f = g.escolher_foto(im, tratadas)
    assert not f["da_boneca"] and f["situacao"] == "alinhada pelo conteúdo" and f["autor"] == "Ana"
    # a foto inteira (1600 px) cobre 160 mm e começa 20 mm antes do quadro da boneca
    assert f["caixa"] == pytest.approx([-20, -10, 160, 120], abs=0.5)
    assert f["ppi"] == 221 and f["px_para_300ppi"] == "2174x1630"  # 160x120 mm da boneca = 184x138 mm impressos
    f = g.escolher_foto({**im, "confianca": "baixa"}, tratadas)
    assert f["da_boneca"] and f["autor"] == ""


def test_credito_fica_longe_da_faixa_da_lombada_e_do_folio():
    sangrada = [-3.0, -3.0, 203.0, 203.0]
    x0, y0, x1, y1 = g.caixa_credito(sangrada, "right", com_faixa=True, com_folio=False)
    assert x1 == pytest.approx(g.LADO - g.FAIXA - 2) and y1 == pytest.approx(g.LADO - 6)
    x0, y0, x1, y1 = g.caixa_credito(sangrada, "left", com_faixa=True, com_folio=True)
    assert x1 == pytest.approx(g.LADO - 6) and y1 == pytest.approx(183.0)
    dentro = [18.9, 113.7, 182.1, 181.6]
    assert g.caixa_credito(dentro, "right", True, True)[2:] == pytest.approx([180.6, 180.1])


def test_nome_proprio_so_corrige_nome_todo_em_maiusculas():
    assert g.nome_proprio("ANA DA MATA") == "Ana da Mata"
    assert g.nome_proprio("JOAO FANARA") == "Joao Fanara"
    assert g.nome_proprio("Divisao de imagens/SCS-UFF") == "Divisao de imagens/SCS-UFF"
    assert g.nome_proprio("Moisés Pimentel") == "Moisés Pimentel"


@pytest.mark.skipif(not g.PERFIL_CMYK.exists(), reason="perfil Coated FOGRA39 não instalado")
def test_cores_e_imagens_viram_cmyk_fogra39(tmp_path):
    assert g.cmyk("#ffffff") == {"c": 0, "m": 0, "y": 0, "k": 0}
    assert g.cmyk("#a0742b") == {"c": 29, "m": 48, "y": 90, "k": 23}
    from PIL import Image
    rgb = tmp_path / "foto.png"
    Image.new("RGBA", (20, 10), (160, 116, 43, 255)).save(rgb)
    saida = g.imagem_cmyk(rgb, tmp_path / "cmyk")
    with Image.open(saida) as im:
        assert im.mode == "CMYK" and im.size == (20, 10) and im.info.get("icc_profile")


def test_cor_do_credito_pelo_fundo_da_foto(tmp_path):
    from PIL import Image
    foto = tmp_path / "foto.png"
    im = Image.new("RGB", (200, 100), "black")
    im.paste((250, 250, 250), (100, 50, 200, 100))  # canto inferior direito claro
    im.save(foto)
    caixa_img = [0.0, 0.0, 100.0, 50.0]  # imagem de 100×50 mm: 2 px por mm
    assert g.fundo_claro(foto, caixa_img, [40.0, 45.0, 98.0, 48.0], "Foto: Ana")
    assert not g.fundo_claro(foto, caixa_img, [0.0, 5.0, 40.0, 8.0], "Foto: Ana")


def test_fora_de_cmyk_acha_rgb_no_pdf(tmp_path):
    import fitz
    for cor, esperado in (((1, 0, 0), True), ((0, 0, 0, 1), False)):
        doc = fitz.open()
        pg = doc.new_page()
        pg.draw_rect(fitz.Rect(10, 10, 50, 50), color=None, fill=cor)
        arq = tmp_path / f"t{len(cor)}.pdf"
        doc.save(arq)
        assert bool(g.fora_de_cmyk(arq)) is esperado


def test_script_numera_passos_para_referencias():
    s = g.Script()
    assert s.add("frame.create", rect=[0, 0, 1, 1], content="text", text="R$ 5") == 0
    assert s.add("selection.set", ids=["$0.id"]) == 1
    assert s.texto().splitlines()[0] == 'frame.create {"rect": [0, 0, 1, 1], "content": "text", "text": "R$ 5"}'


def test_formato_final_23cm_com_sangria_de_3mm():
    assert g.LADO * g.PT == pytest.approx(230 * 72 / 25.4)
    assert g.SANGRIA * g.PT == pytest.approx(3 * 72 / 25.4)


def test_faixa_lateral_so_na_pagina_da_direita():
    s = g.Script()
    g.faixa_lateral(s, 1, "CULTURA", "#5e3a87")
    retangulos = [p for p in s.passos if p.startswith("frame.create") and '"shape": "rectangle"' in p]
    assert len(retangulos) == 1
    x0 = json.loads(retangulos[0].split(" ", 1)[1])["rect"][0]
    assert x0 > g.LADO * g.PT  # na metade direita da dupla


def test_degrade_comeca_transparente_e_chega_na_opacidade_sob_o_texto():
    a = g.alfa_degrade([0, 120 - g.RAMPA_MM - 1, 120, 190], topo_texto=120, opacidade=0.6)
    assert a[0] == 0 and a[1] == 0 and a[2] == pytest.approx(0.6) and a[3] == pytest.approx(0.6)


def test_opacidade_minima_que_garante_contraste_do_texto_branco():
    import numpy as np
    escuro = np.full(1000, 0.05)
    assert g.opacidade_para_texto(escuro, 0.02) == 0.35  # já legível: só o mínimo
    claro = np.full(1000, 0.6)
    o = g.opacidade_para_texto(claro, 0.02)
    assert (1 - o) * 0.6 + o * 0.02 == pytest.approx(g.LUMINANCIA_MAX)
    assert g.opacidade_para_texto(np.full(1000, 1.0), 0.02, maximo=0.7) == 0.7


def test_italicos_em_bytes_sem_caixa_alta_nem_campus_b():
    t = "Nos campi, o Campus do Gragoatá e a Campus B; PELO CAMPUS; startups e face shields."
    trechos = [t.encode()[a:b].decode() for a, b in g.italicos(t)]
    assert trechos == ["campi", "Campus", "startups", "face shields"]
    assert g.estilo_italico("LibreFranklinThin-Light") == ("Libre Franklin", "Light Italic")
    assert g.estilo_italico("SourceSerif4-Regular") == ("Source Serif 4", "Italic")
    assert g.estilo_italico("SourceSerif4-Italic") is None
    assert g.estilo_italico("SourceSerif4-SemiBold") == ("Source Serif 4 Italic", "SemiBold")


def test_cobrir_centra_e_cobre_o_quadro():
    x0, y0, w, h = g.cobrir([-3, -3, 203, 203], 3000, 2000)  # foto deitada num quadro quadrado
    assert h == pytest.approx(206) and w == pytest.approx(309) and x0 == pytest.approx(-3 - (309 - 206) / 2)


def test_deslocar_impares_so_o_que_nao_sangra():
    linhas = {21: [{"x0": 19.0, "x1": 97.0}], 20: [{"x0": 19.0, "x1": 97.0}]}
    im = lambda a, b: {"x0_mm": str(a), "quadro_x0_mm": str(a), "quadro_x1_mm": str(b)}
    imagens = {21: [im(19.0, 182.0), im(-3.0, 203.0)]}
    formas = {21: [{"x0": "19", "x1": "50"}, {"x0": "-3", "x1": "203"}]}
    g.deslocar_impares(linhas, imagens, formas, d=3.5)
    assert linhas[21][0]["x0"] == 15.5 and linhas[20][0]["x0"] == 19.0
    assert float(imagens[21][0]["quadro_x1_mm"]) == 178.5 and float(imagens[21][1]["quadro_x0_mm"]) == -3.0
    assert float(formas[21][0]["x0"]) == 15.5 and float(formas[21][1]["x0"]) == -3.0


def test_clarear_boneca_reduz_veu_e_mantem_contraste(tmp_path):
    import numpy as np
    from PIL import Image
    rng = np.random.default_rng(1)
    foto = rng.integers(60, 250, (400, 400, 3)).astype(float)
    foto[::40] = 245  # realces claros em todas as faixas
    veu = np.array([20.0, 40.0, 75.0])
    a = np.clip(np.linspace(0, 1.6, 400), 0, 0.84)[:, None, None]
    boneca = tmp_path / "b.png"
    Image.fromarray(((1 - a) * foto + a * veu).astype(np.uint8)).save(boneca)
    saida, reducao = g.clarear_boneca(boneca, topo_texto=150, caixa=[0, 0, 200, 200], pasta=tmp_path)
    antes, depois = (np.asarray(Image.open(x).convert("L"), float)[150:250].mean() for x in (boneca, saida))
    assert depois > antes and reducao > 0
    lum = g._luminancia(np.asarray(Image.open(saida).convert("RGB")))[300:]
    assert np.percentile(lum, 95) <= g.LUMINANCIA_MAX + 1e-6


def test_hifenizacao_pt_br():
    import hifenizacao as h
    assert h.marcar("manutenção") == "ma~nu~ten~ção"
    assert h.marcar("orçamentários") == "or~ça~men~tá~rios"
    ex = g.excecoes_hifenizacao(["A manutenção da Universidade.", "da universidade"])
    assert ex == ["ma~nu~ten~ção", "uni~ver~si~da~de"]
