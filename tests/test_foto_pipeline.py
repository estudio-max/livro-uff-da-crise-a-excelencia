import tempfile
import unittest
from pathlib import Path

from foto_pipeline import (
    DEFAULT_CREDIT,
    PhotoRecord,
    _decode_exif_text,
    extra_keys,
    build_output_name,
    calculate_target_size,
    find_source_files,
    normalize_credit,
    parse_mm_pair,
    photo_key,
)


class FotoPipelineRulesTests(unittest.TestCase):
    def test_missing_credit_uses_explicit_fallback(self):
        self.assertEqual(normalize_credit(""), DEFAULT_CREDIT)
        self.assertEqual(normalize_credit(None), DEFAULT_CREDIT)

    def test_credit_is_safe_for_windows_filename(self):
        self.assertEqual(normalize_credit("Ana / Mata"), "ANA - MATA")
        self.assertNotIn("/", normalize_credit("Ana / Mata"))

    def test_build_output_name_uses_credit(self):
        self.assertEqual(
            build_output_name("163", "Ana da Mata"),
            "FOTO 163 - Crédito - ANA DA MATA.jpg",
        )

    def test_parse_print_size(self):
        self.assertEqual(parse_mm_pair("206 x 74"), (206.0, 74.0))

    def test_target_size_preserves_aspect_ratio_and_only_upscales(self):
        self.assertEqual(calculate_target_size(800, 600, 206, 206, 300), (2433, 1825))
        self.assertEqual(calculate_target_size(3000, 2000, 206, 206, 300), (3000, 2000))

    def test_photo_key_handles_suffixes(self):
        self.assertEqual(photo_key("FOTO 94A.jpeg"), "94A")
        self.assertEqual(photo_key("FOTO 161 A.jpg"), "161 A")
        self.assertEqual(photo_key("foto 7.JPG"), "7")

    def test_credit_keeps_existing_hyphens(self):
        self.assertEqual(normalize_credit("Divisao de imagens/SCS-UFF"), "DIVISAO DE IMAGENS - SCS-UFF")

    def test_exif_utf8_read_as_latin1_is_repaired(self):
        self.assertEqual(_decode_exif_text("MoisÃ©s Pimentel"), "Moisés Pimentel")
        self.assertEqual(_decode_exif_text("Moisés"), "Moisés")

    def test_photo_key_ignores_leading_zeros(self):
        self.assertEqual(photo_key("FOTO 06.jpeg"), "6")
        self.assertEqual(photo_key("FOTO 0.jpg"), "0")

    def test_output_name_is_valid_on_windows(self):
        for credit in ("Ana da Mata", "", "A:B"):
            name = build_output_name("163", credit)
            self.assertFalse(set('<>:"/\\|?*') & set(name), name)

    def test_photo_key_drops_extension_typed_in_name(self):
        self.assertEqual(photo_key("FOTO 66jpg.jpeg"), "66")

    def test_output_name_without_number_keeps_original_stem(self):
        self.assertEqual(build_output_name("DSC08512", ""), "DSC08512 - Crédito - AUTOR NÃO INFORMADO.jpg")

    def test_extra_keys_are_files_outside_spreadsheet(self):
        records = [PhotoRecord("6", "", "", "", "", "", "", ""), PhotoRecord("94", "", "", "", "", "", "", "")]
        sources = {"6": [], "94 a": [], "117": [], "dsc08512": []}
        self.assertEqual(extra_keys(records, sources), ["117", "dsc08512"])

    def test_source_index_is_case_insensitive(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            image_dir = Path(temp_dir)
            source = image_dir / "FOTO 94A.JPEG"
            source.write_bytes(b"test")
            index = find_source_files(image_dir)
            self.assertEqual(index["94a"][0].name, "FOTO 94A.JPEG")


if __name__ == "__main__":
    unittest.main()
