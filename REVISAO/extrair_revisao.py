"""Extrai as alterações controladas (revisão humana) do .docx: cada parágrafo alterado com o texto antigo e o novo."""
import json, sys, zipfile
from lxml import etree
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

def textos(p):
    antigo, novo = [], []
    for el in p.iter():
        if el.tag in (W + "t", W + "delText"):
            dentro_del = any(a.tag == W + "del" for a in el.iterancestors())
            dentro_ins = any(a.tag == W + "ins" for a in el.iterancestors())
            if el.tag == W + "delText" or dentro_del:
                antigo.append(el.text or "")
            elif dentro_ins:
                novo.append(el.text or "")
            else:
                antigo.append(el.text or ""); novo.append(el.text or "")
        elif el.tag == W + "tab":
            antigo.append("\t"); novo.append("\t")
    return "".join(antigo), "".join(novo)

def main(docx, saida):
    xml = etree.fromstring(zipfile.ZipFile(docx).read("word/document.xml"))
    corpo = xml.find(W + "body")
    out = []
    for i, p in enumerate(corpo.iter(W + "p")):
        tem = p.find(".//" + W + "ins") is not None or p.find(".//" + W + "del") is not None
        a, n = textos(p)
        if tem and a != n:
            out.append({"par": i, "antigo": a, "novo": n})
    json.dump(out, open(saida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(len(out), "parágrafos alterados")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
