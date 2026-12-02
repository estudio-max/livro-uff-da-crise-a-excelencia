"""Aplica a revisão humana (alterações controladas do .docx do revisor) ao texto do livro.

`../REVISAO/extrair_revisao.py` grava cada parágrafo alterado (antigo e novo) em `../REVISAO/alteracoes.json`.
Aqui cada diferença vira uma troca com contexto (o trecho antigo + alguns caracteres de cada lado), procurada
no texto das cadeias do livro; o contexto cresce até o trecho ficar único. Nada é trocado se o trecho não for
achado ou for ambíguo: vai para o relatório, para conferência à mão.
"""
from __future__ import annotations

import difflib
import json
import re
from pathlib import Path

ALTERACOES = Path(__file__).resolve().parent.parent / "REVISAO" / "alteracoes.json"
CONTEXTOS = (12, 20, 35, 60, 100)


def _espacos(t: str) -> str:
    return re.sub(r"[  ]{2,}", " ", t)


def trocas(antigo: str, novo: str, folga: int = 12) -> list[tuple[int, int, str]]:
    """Diferenças de um parágrafo como (início, fim no antigo, texto novo), unindo as que ficam a menos de
    `folga` caracteres uma da outra (o contexto de uma não pode conter a outra)."""
    out: list[list[int]] = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, antigo, novo, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if out and i1 - out[-1][1] < folga:
            out[-1][1], out[-1][3] = i2, j2
        else:
            out.append([i1, i2, j1, j2])
    return [(i1, i2, novo[j1:j2]) for i1, i2, j1, j2 in out]


def aplicar(textos: list[str], alteracoes: list[dict]) -> tuple[list[str], list[dict]]:
    """Aplica as alterações aos textos (um por cadeia do livro). Devolve os textos revisados e o relatório,
    uma linha por troca: 'aplicada', 'já estava assim', 'não encontrada' ou 'ambígua'."""
    textos = list(textos)
    relatorio = []
    for alt in alteracoes:
        antigo, novo = alt["antigo"], alt["novo"]
        for i1, i2, trecho_novo in trocas(antigo, novo):
            linha = {"paragrafo": alt["par"], "antes": antigo[i1:i2], "depois": trecho_novo, "cadeia": "",
                     "situacao": "", "contexto_antes": "", "contexto_depois": ""}
            ctx = lambda t: _espacos(antigo[max(0, i1 - 12):i1] + t + antigo[i2:i2 + 12])
            if _espacos(antigo[i1:i2]) == _espacos(trecho_novo) or ctx(antigo[i1:i2]) == ctx(trecho_novo):
                linha["situacao"] = "já estava assim (só espaço duplo no .docx)"
                relatorio.append(linha)
                continue
            total, achou = 0, False
            for k in CONTEXTOS:
                esq, dir_ = antigo[max(0, i1 - k):i1], antigo[i2:i2 + k]
                velho, feito = _espacos(esq + antigo[i1:i2] + dir_), _espacos(esq + trecho_novo + dir_)
                onde = [n for n, t in enumerate(textos) for _ in range(t.count(velho))]
                total = len(onde)
                if total == 1:
                    textos[onde[0]] = textos[onde[0]].replace(velho, feito)
                    linha.update(cadeia=onde[0], situacao="aplicada", contexto_antes=velho, contexto_depois=feito)
                    achou = True
                    break
                if total == 0:
                    if sum(t.count(feito) for t in textos) == 1:
                        linha.update(situacao="já estava assim", contexto_depois=feito)
                        achou = True
                    break  # contexto maior também não vai achar
            if not achou:
                linha["situacao"] = "ambígua" if total > 1 else "não encontrada"
                linha["contexto_antes"] = _espacos(antigo[max(0, i1 - 40):i2 + 40])
                linha["contexto_depois"] = _espacos(antigo[max(0, i1 - 40):i1] + trecho_novo + antigo[i2:i2 + 40])
            relatorio.append(linha)
    return textos, relatorio


AJUSTES = ALTERACOES.with_name("ajustes_manuais.json")


def aplicar_ajustes(textos: list[str], caminho: Path = AJUSTES, folios: list[int] | None = None) -> tuple[list[str], list[dict]]:
    """Trocas conferidas à mão ({"antes", "depois", "motivo"}) para as alterações do revisor que caem em trecho
    que o livro redige diferente do .docx. Cada "antes" precisa existir uma única vez no livro. Com "folio", vale
    só o texto inteiro de uma cadeia daquele fólio (para trechos curtos que se repetem, como um número)."""
    textos, rel = list(textos), []
    for aj in (json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else []):
        if "folio" in aj:
            onde = [n for n, t in enumerate(textos) if folios and folios[n] == aj["folio"] and t == aj["antes"]]
        else:
            onde = [n for n, t in enumerate(textos) for _ in range(t.count(aj["antes"]))]
        ok = len(onde) == 1
        if ok:
            textos[onde[0]] = textos[onde[0]].replace(aj["antes"], aj["depois"])
        rel.append({"paragrafo": "manual", "antes": aj["antes"], "depois": aj["depois"], "cadeia": onde[0] if ok else "",
                    "situacao": "aplicada (ajuste manual)" if ok else f"ajuste manual achado {len(onde)} vezes",
                    "contexto_antes": aj.get("motivo", ""), "contexto_depois": ""})
    return textos, rel


def carregar(caminho: Path = ALTERACOES) -> list[dict]:
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else []
