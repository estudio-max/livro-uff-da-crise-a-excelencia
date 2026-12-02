"""Remoção de artefatos de JPEG (FBCNN). Pulado se o modelo não estiver baixado."""
import unittest

import cv2
import numpy as np

from foto_pipeline import FBCNN_DIR, remove_jpeg_artifacts


def _psnr(a: np.ndarray, b: np.ndarray) -> float:
    mse = np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2)
    return 10 * np.log10(255.0 ** 2 / mse)


def _jpeg(rgb: np.ndarray, quality: int) -> np.ndarray:
    ok, buf = cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, quality])
    return cv2.cvtColor(cv2.imdecode(buf, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)


def _scene() -> np.ndarray:
    """Cena com gradiente suave e bordas, onde os blocos 8x8 aparecem bem."""
    y, x = np.mgrid[0:240, 0:320].astype(np.float32)
    rgb = np.dstack([x / 320 * 255, y / 240 * 255, (x + y) / 560 * 255])
    cv2.circle(rgb, (160, 120), 60, (250, 40, 40), -1)
    cv2.rectangle(rgb, (20, 20), (100, 90), (20, 20, 200), -1)
    return rgb.astype(np.uint8)


@unittest.skipUnless((FBCNN_DIR / "fbcnn_color.pth").is_file(), "modelo FBCNN não baixado")
class JpegArtifactTests(unittest.TestCase):
    def test_heavy_compression_is_reduced(self):
        clean = _scene()
        compressed = _jpeg(clean, 20)
        restored, quality = remove_jpeg_artifacts(compressed)
        self.assertEqual(restored.shape, clean.shape)
        self.assertGreater(_psnr(restored, clean), _psnr(compressed, clean) + 1.0)
        self.assertLess(quality, 50)

    def test_tiles_match_single_pass(self):
        compressed = _jpeg(_scene(), 30)
        whole, _ = remove_jpeg_artifacts(compressed, tile=1024)
        tiled, _ = remove_jpeg_artifacts(compressed, tile=128)
        self.assertGreater(_psnr(tiled, whole), 40)  # costura entre blocos invisível


if __name__ == "__main__":
    unittest.main()
