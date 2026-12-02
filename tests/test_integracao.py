"""Ponta a ponta: process_one grava um JPEG CMYK abrível, com dpi e nome corretos."""
import argparse
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from foto_pipeline import PhotoRecord, build_parser, process_one


class ProcessOneTests(unittest.TestCase):
    def test_writes_visible_cmyk_jpeg_with_dpi(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            source = temp / "FOTO 5.jpg"
            Image.fromarray(np.random.default_rng(0).integers(0, 255, (60, 80, 3), dtype=np.uint8)).save(source)
            args = build_parser().parse_args(["--execute", "--allow-generic-cmyk", "--sem-artefatos"])
            record = PhotoRecord("5", "", "", "", "10 x 10", "", "", "planilha")
            record.autor = "Joao Fanara"
            row = process_one(record, source, temp / "SAIDA", None, args)
            output = temp / "SAIDA" / "FOTO 5 - Crédito - JOAO FANARA.jpg"
            self.assertGreater(output.stat().st_size, 0)  # arquivo visível, não fluxo oculto do NTFS
            with Image.open(output) as image:
                self.assertEqual(image.mode, "CMYK")
                self.assertEqual(tuple(round(v) for v in image.info["dpi"]), (300, 300))
                self.assertEqual(image.size[0], 118)  # 10 mm a 300 dpi no lado maior
            self.assertEqual(row["aberracao"], "")
            self.assertEqual(row["qualidade_jpeg"], "")

    def test_layout_size_enlarges_without_changing_proportion(self):
        # a diagramação usa a foto maior que a planilha previa: tamanhos_diagramacao.csv manda
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            source = temp / "FOTO 5.jpg"
            Image.fromarray(np.random.default_rng(1).integers(0, 255, (60, 80, 3), dtype=np.uint8)).save(source)
            tamanhos = temp / "tamanhos.csv"
            tamanhos.write_text("foto,lado_maior_px\n5,400\n", encoding="utf-8")
            args = build_parser().parse_args(["--allow-generic-cmyk", "--sem-artefatos", "--tamanhos", str(tamanhos)])
            record = PhotoRecord("5", "", "", "", "10 x 10", "", "", "planilha")
            row = process_one(record, source, temp / "SAIDA", None, args)
            self.assertEqual((row["largura"], row["altura"]), (400, 300))
            # nunca reduz: lado pedido menor que o da planilha é ignorado
            tamanhos.write_text("foto,lado_maior_px\n5,50\n", encoding="utf-8")
            self.assertEqual(process_one(record, source, temp / "SAIDA", None, args)["largura"], 118)

    def test_defringe_is_off_by_default_and_artifacts_on(self):
        args = build_parser().parse_args([])
        self.assertFalse(args.defringe)
        self.assertFalse(args.sem_artefatos)
        self.assertEqual(args.ignorar, ["eq1"])  # decisão editorial de 24/11/2026


if __name__ == "__main__":
    unittest.main()
