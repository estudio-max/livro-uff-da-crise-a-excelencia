"""Balanço de branco gray-world limitado a ±10% por canal (decisão de 24/11/2026)."""
import unittest

import numpy as np

from foto_pipeline import _gray_world


class GrayWorldTests(unittest.TestCase):
    def test_dominant_color_scene_is_not_overcorrected(self):
        # caso FOTO 110: palco azul; sem limite, o vermelho subia 87% e o texto branco ficava amarelo
        bgr = np.zeros((10, 10, 3), np.uint8)
        bgr[...] = (200, 90, 60)  # BGR: muito azul
        out = _gray_world(bgr).astype(float)
        gains = out.reshape(-1, 3).mean(0) / bgr.reshape(-1, 3).mean(0)
        self.assertTrue(np.all(gains <= 1.1 + 0.01) and np.all(gains >= 0.9 - 0.01), gains)

    def test_mild_cast_is_still_fully_corrected(self):
        bgr = np.zeros((10, 10, 3), np.uint8)
        bgr[...] = (120, 126, 132)  # dominante leve, < 10%
        out = _gray_world(bgr).reshape(-1, 3).mean(0)
        self.assertLess(out.max() - out.min(), 2)


class SkipWhiteBalanceTests(unittest.TestCase):
    def test_enhance_can_skip_white_balance(self):
        from foto_pipeline import enhance_rgb
        rgb = np.zeros((32, 32, 3), np.uint8)
        rgb[...] = (60, 90, 200)  # cena uniforme azul: só o balanço de branco mudaria a cor
        diff = lambda out: int(np.abs(out.astype(int) - rgb).max())
        self.assertGreater(diff(enhance_rgb(rgb)), 5)  # com balanço: até 19 unidades
        self.assertLessEqual(diff(enhance_rgb(rgb, white_balance=False)), 1)  # sem: só arredondamento do LAB

    def test_default_skip_list_is_the_users_decision(self):
        from foto_pipeline import build_parser
        # decisão de 24/11/2026: ilustrações 33, 96 e 97 e a FOTO 66 (pele rosada) sem balanço de branco
        self.assertEqual(build_parser().parse_args([]).sem_balanco, ["33", "66", "96", "97"])


if __name__ == "__main__":
    unittest.main()
