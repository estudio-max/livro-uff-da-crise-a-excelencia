import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import revisao as rv  # noqa: E402


def test_trocas_unem_diferencas_proximas():
    assert rv.trocas("a universidade x", "a Universidade x") == [(2, 3, "U")]
    assert len(rv.trocas("publicou na imprensa", "divulgou à imprensa")) == 1


def test_aplicar_usa_contexto_unico_e_reporta_o_resto():
    textos = ["A universidade abriu as contas.\nOutra universidade.", "Nada aqui."]
    alt = [{"par": 1, "antigo": "A universidade abriu as contas.", "novo": "A Universidade abriu as contas."},
           {"par": 2, "antigo": "Frase que nao existe no livro.", "novo": "Frase que não existe no livro."},
           {"par": 3, "antigo": "Tem  espaço duplo aqui.", "novo": "Tem espaço duplo aqui."}]
    novos, rel = rv.aplicar(textos, alt)
    assert novos[0] == "A Universidade abriu as contas.\nOutra universidade."
    assert [r["situacao"] for r in rel] == ["aplicada", "não encontrada", "já estava assim (só espaço duplo no .docx)"]


def test_trecho_ambiguo_nao_e_trocado():
    textos = ["e a universidade e", "e a universidade e"]
    novos, rel = rv.aplicar(textos, [{"par": 1, "antigo": "e a universidade e", "novo": "e a Universidade e"}])
    assert novos == textos and rel[0]["situacao"] == "ambígua"


def test_ajuste_manual_exige_trecho_unico(tmp_path):
    import json
    aj = tmp_path / "aj.json"
    aj.write_text(json.dumps([{"antes": "publicou na imprensa", "depois": "divulgou à imprensa", "motivo": "x"}]),
                  encoding="utf-8")
    novos, rel = rv.aplicar_ajustes(["Ele publicou na imprensa."], aj)
    assert novos == ["Ele divulgou à imprensa."] and rel[0]["situacao"] == "aplicada (ajuste manual)"
