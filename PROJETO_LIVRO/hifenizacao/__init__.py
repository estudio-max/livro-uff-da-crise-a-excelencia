"""Hifenização pt-BR pelos padrões do LibreOffice (hyph_pt_BR.dic, projeto VERO, LGPL; ver README_hyph_pt_BR.txt).

O DesignCraft 0.21.1 não tem dicionário pt-BR e quebrava palavras errado ("manute-nção"). Aqui o algoritmo de
Liang (o mesmo do Hyphen/LibreOffice, só com a biblioteca padrão) dá os pontos de quebra de cada palavra, que viram
exceções de hifenização do documento ("ma~nu~ten~ção").
"""
from __future__ import annotations

import functools
import re
from pathlib import Path

DICIONARIO = Path(__file__).with_name("hyph_pt_BR.dic")


@functools.cache
def _padroes() -> tuple[dict[str, list[int]], int, int]:
    padroes, esq, dir_ = {}, 2, 2
    for linha in DICIONARIO.read_text(encoding="utf-8").splitlines()[1:]:  # 1ª linha: codificação
        linha = linha.strip()
        if not linha or linha.startswith("%"):
            continue
        if linha.startswith("LEFTHYPHENMIN"):
            esq = int(linha.split()[1]); continue
        if linha.startswith("RIGHTHYPHENMIN"):
            dir_ = int(linha.split()[1]); continue
        if linha.isupper() and " " in linha:  # outras diretivas
            continue
        letras = re.sub(r"\d", "", linha)
        pesos = [0] * (len(letras) + 1)
        i = 0
        for c in linha:
            if c.isdigit():
                pesos[i] = int(c)
            else:
                i += 1
        padroes[letras] = pesos
    return padroes, esq, dir_


def pontos(palavra: str) -> list[int]:
    """Posições (índices em `palavra`) onde a palavra pode ser quebrada."""
    padroes, esq, dir_ = _padroes()
    w = f".{palavra.lower()}."
    pesos = [0] * (len(w) + 1)
    for i in range(len(w)):
        for j in range(i + 1, len(w) + 1):
            p = padroes.get(w[i:j])
            if p:
                for k, v in enumerate(p):
                    pesos[i + k] = max(pesos[i + k], v)
    # pesos[i+1] é o peso entre palavra[i-1] e palavra[i]
    return [i for i in range(max(esq, 1), len(palavra) - dir_ + 1) if pesos[i + 1] % 2]


def marcar(palavra: str, sep: str = "~") -> str:
    """'manutenção' -> 'ma~nu~ten~ção'."""
    out, ant = [], 0
    for i in pontos(palavra):
        out.append(palavra[ant:i]); ant = i
    out.append(palavra[ant:])
    return sep.join(out)
