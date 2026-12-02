"""Testes da correção de aberração cromática, com imagens sintéticas."""
import unittest

import cv2
import numpy as np

from foto_pipeline import correct_chromatic_aberration, defringe_purple


def _blocks(seed: int = 0) -> np.ndarray:
    """Imagem com muitas bordas nítidas (blocos aleatórios) em escala de cinza."""
    small = np.random.default_rng(seed).integers(0, 255, (30, 45), dtype=np.uint8)
    return cv2.resize(small, (900, 600), interpolation=cv2.INTER_NEAREST)


def _scale_about_center(channel: np.ndarray, s: float) -> np.ndarray:
    h, w = channel.shape
    m = np.float32([[s, 0, w / 2 * (1 - s)], [0, s, h / 2 * (1 - s)]])
    return cv2.warpAffine(channel, m, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def _mean_abs(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.abs(a.astype(np.float32) - b.astype(np.float32)).mean())


class LateralAberrationTests(unittest.TestCase):
    def test_removes_red_channel_magnification(self):
        green = _blocks()
        rgb = np.dstack([_scale_about_center(green, 1.003), green, green])
        fixed, scales = correct_chromatic_aberration(rgb)
        self.assertLess(_mean_abs(fixed[..., 0], green), 0.5 * _mean_abs(rgb[..., 0], green))
        self.assertAlmostEqual(scales[0], 1 / 1.003, delta=0.001)
        self.assertEqual(scales[1], 1.0)  # canal azul já alinhado

    def test_image_without_aberration_is_untouched(self):
        green = _blocks(1)
        rgb = np.dstack([green, green, green])
        fixed, scales = correct_chromatic_aberration(rgb)
        self.assertEqual(scales, (1.0, 1.0))
        self.assertTrue(np.array_equal(fixed, rgb))


class PurpleFringeTests(unittest.TestCase):
    def _edge_image(self) -> np.ndarray:
        img = np.full((100, 200, 3), 30, np.uint8)
        img[:, 100:] = 235  # borda vertical escuro -> claro
        return img

    def test_purple_next_to_edge_loses_chroma(self):
        img = self._edge_image()
        img[:, 102:105] = (200, 120, 235)  # franja roxa colada na borda
        fixed = defringe_purple(img)
        chroma = lambda im: float(np.abs(im[:, 102:105].astype(int) - im[:, 102:105].mean(axis=2, keepdims=True)).mean())
        self.assertLess(chroma(fixed), 0.5 * chroma(img))

    def test_violet_background_next_to_dark_subject_is_kept(self):
        # caso real (FOTO 110): telão violeta atrás de pessoas; não há luz estourada, logo não é franja
        img = np.full((100, 200, 3), (70, 60, 200), np.uint8)
        img[:, 100:] = (25, 25, 30)
        fixed = defringe_purple(img)
        self.assertTrue(np.array_equal(fixed, img))

    def test_purple_object_away_from_edges_is_kept(self):
        img = np.full((200, 200, 3), 128, np.uint8)
        img[60:140, 60:140] = (150, 60, 170)  # objeto roxo grande
        fixed = defringe_purple(img)
        self.assertTrue(np.array_equal(fixed[90:110, 90:110], img[90:110, 90:110]))


if __name__ == "__main__":
    unittest.main()
