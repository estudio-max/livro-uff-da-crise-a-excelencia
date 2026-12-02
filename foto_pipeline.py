#!/usr/bin/env python3
"""Pipeline local e reversível para preparar fotos para impressão.

Dependências: Pillow, opencv-python, numpy.
O script não altera IMAGENS. Por padrão executa apenas simulação; use --execute
para gravar saídas. Para CMYK com perfil, informe --cmyk-profile apontando para
um ICC aprovado pela gráfica.
"""
from __future__ import annotations

import argparse
import csv
import html
import re
import sys
import unicodedata
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET

try:  # HEIC; sem o pacote, esses arquivos entram no relatório como "falha"
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:
    pass

DEFAULT_CREDIT = "AUTOR NÃO INFORMADO"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".jfif", ".png", ".tif", ".tiff", ".heic", ".webp"}


@dataclass
class PhotoRecord:
    foto: str
    pagina: str
    situacao: str
    pixels_atuais: str
    tamanho_mm: str
    pixels_necessarios: str
    uso: str
    observacao: str
    arquivo: str = ""
    autor: str = ""
    status: str = "pendente"
    erro: str = ""


def normalize_credit(value: str | None) -> str:
    """Normaliza crédito para uso seguro no nome de arquivo."""
    if not value or not value.strip():
        return DEFAULT_CREDIT
    value = " ".join(value.replace("\x00", "").split()).strip().upper()
    value = re.sub(r'\s*[<>:"/\\|?*]+\s*', " - ", value)
    value = re.sub(r"\s+", " ", value).strip(" .-")
    return value or DEFAULT_CREDIT


def build_output_name(photo_number: str, credit: str | None) -> str:
    prefix = "FOTO " if photo_number[:1].isdigit() else ""  # "DSC08512", "Cópia de WhatsApp..." ficam como estão
    # ":" é inválido no Windows (NTFS gravaria num fluxo oculto), por isso "Crédito - ".
    return f"{prefix}{photo_number} - Crédito - {normalize_credit(credit)}.jpg"


def parse_mm_pair(value: str) -> tuple[float, float]:
    parts = re.split(r"\s*[x×]\s*", value.strip(), maxsplit=1, flags=re.IGNORECASE)
    if len(parts) != 2:
        raise ValueError(f"Dimensão inválida: {value!r}")
    return float(parts[0].replace(",", ".")), float(parts[1].replace(",", "."))


def calculate_target_size(width: int, height: int, width_mm: float, height_mm: float, dpi: int = 300) -> tuple[int, int]:
    """Retorna o tamanho preservando proporção e sem reduzir a imagem."""
    target_w = max(1, round(width_mm / 25.4 * dpi))
    target_h = max(1, round(height_mm / 25.4 * dpi))
    target_long_side = max(target_w, target_h)
    scale = max(target_long_side / max(width, height), 1.0)
    return round(width * scale), round(height * scale)


def read_size_overrides(path: Path) -> dict[str, int]:
    """Lado maior em pixels exigido pela diagramação, por foto (tamanhos_diagramacao.csv); vazio se não houver."""
    if not path.is_file():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return {row["foto"].strip().casefold(): int(row["lado_maior_px"]) for row in csv.DictReader(handle)}


def photo_key(filename: str) -> str:
    stem = Path(filename).stem.strip()
    match = re.match(r"^foto\s+(.+)$", stem, flags=re.IGNORECASE)
    if not match:
        return stem
    key = re.sub(r"\s+", " ", match.group(1).strip())
    key = re.sub(r"(?<=\d)\s*(jpe?g|png)$", "", key, flags=re.IGNORECASE)  # "FOTO 66jpg.jpeg"
    return re.sub(r"^0+(?=\d)", "", key)


def record_source_key(record: PhotoRecord, sources: dict[str, list[Path]]) -> str:
    key = photo_key(f"FOTO {record.foto}").casefold()
    return key if key in sources else f"{key} a"


def extra_keys(records: list[PhotoRecord], sources: dict[str, list[Path]]) -> list[str]:
    """Arquivos de IMAGENS que não correspondem a nenhum registro da planilha."""
    used = {record_source_key(record, sources) for record in records}
    return [key for key in sources if key not in used]


def _cell_text(cell: ET.Element, ns: str) -> str:
    inline = cell.find(f"{{{ns}}}is/{{{ns}}}t")
    if inline is not None and inline.text:
        return html.unescape(inline.text)
    value = cell.find(f"{{{ns}}}v")
    return value.text.strip() if value is not None and value.text else ""


def read_xlsx_records(path: Path) -> list[PhotoRecord]:
    """Lê a planilha sem openpyxl, usando somente XML e ZIP da biblioteca padrão."""
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("xl/worksheets/sheet1.xml")
    root = ET.fromstring(xml)
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rows: list[PhotoRecord] = []
    for row in root.findall(f".//{{{ns}}}row"):
        cells: dict[str, str] = {}
        for cell in row.findall(f"{{{ns}}}c"):
            ref = cell.attrib.get("r", "")
            column = re.sub(r"\d", "", ref)
            cells[column] = _cell_text(cell, ns)
        if cells.get("A", "").strip().casefold() == "foto":
            continue
        if not cells.get("A") or not cells.get("F"):
            continue
        rows.append(PhotoRecord(
            foto=cells.get("A", "").strip(), pagina=cells.get("B", ""),
            situacao=cells.get("D", ""), pixels_atuais=cells.get("E", ""),
            tamanho_mm=cells.get("F", ""), pixels_necessarios=cells.get("G", ""),
            uso=cells.get("H", ""), observacao=cells.get("I", ""),
        ))
    return rows


def find_source_files(image_dir: Path) -> dict[str, list[Path]]:
    result: dict[str, list[Path]] = {}
    for path in sorted(image_dir.iterdir(), key=lambda p: p.name.casefold()):
        if path.is_file() and path.suffix.casefold() in IMAGE_EXTENSIONS:
            result.setdefault(photo_key(path.name).casefold(), []).append(path)
    return result


def _decode_exif_text(value: Any) -> str:
    if isinstance(value, bytes):
        for encoding in ("utf-16-le", "utf-8", "latin-1"):
            try:
                return value.decode(encoding).rstrip("\x00")
            except UnicodeDecodeError:
                continue
    text = str(value)
    try:  # campos ASCII do EXIF gravados em UTF-8 chegam como latin-1 ("MoisÃ©s")
        return text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


def read_author(path: Path) -> str:
    from PIL import Image, ExifTags
    with Image.open(path) as image:
        exif = image.getexif()
        tags = {ExifTags.TAGS.get(key, key): value for key, value in exif.items()}
        for key in ("Authors", "Author", "Artist", "Credit", "XPAuthor"):
            value = tags.get(key)
            if value:
                return _decode_exif_text(value).strip()
    return ""


def _gray_world(bgr: Any, max_change: float = 0.10) -> Any:
    """Balanço de branco gray-world com ganho limitado a ±10% por canal.

    Sem o limite, cenas dominadas por uma cor (palco azul, gramado) eram "corrigidas"
    para o oposto: na FOTO 110 o vermelho subia 87% e o texto branco ficava amarelo.
    """
    import numpy as np
    means = bgr.reshape(-1, 3).mean(axis=0)
    target = float(means.mean())
    gain = np.clip(target / np.maximum(means, 1.0), 1 - max_change, 1 + max_change)
    return np.clip(bgr.astype(np.float32) * gain, 0, 255).astype(np.uint8)


def _scale_about_center(channel: Any, scale: float) -> Any:
    import cv2
    import numpy as np
    h, w = channel.shape[:2]
    matrix = np.float32([[scale, 0, w / 2 * (1 - scale)], [0, scale, h / 2 * (1 - scale)]])
    return cv2.warpAffine(channel, matrix, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def _edge_strength(channel: Any) -> Any:
    import cv2
    blurred = cv2.GaussianBlur(channel.astype("float32"), (0, 0), 1.0)
    return cv2.magnitude(cv2.Sobel(blurred, cv2.CV_32F, 1, 0), cv2.Sobel(blurred, cv2.CV_32F, 0, 1))


def _best_scale(channel: Any, reference_edges: Any, max_dev: float, step: float, min_gain: float) -> float:
    """Escala radial (a partir do centro) que mais alinha as bordas do canal com as do verde."""
    import numpy as np
    def score(scale: float) -> float:
        edges = _edge_strength(_scale_about_center(channel, scale))
        return float((edges * reference_edges).sum() / np.sqrt((edges ** 2).sum() * (reference_edges ** 2).sum() + 1e-9))
    candidates = np.arange(1 - max_dev, 1 + max_dev + step / 2, step)
    best = max(candidates, key=score)
    # só corrige se o ganho for claro; senão pode ser ruído ou cena sem bordas
    return round(float(best), 5) if score(best) - score(1.0) > min_gain else 1.0


def correct_chromatic_aberration(rgb: Any, max_dev: float = 0.004, step: float = 0.0005, min_gain: float = 0.004) -> tuple[Any, tuple[float, float]]:
    """Aberração cromática lateral: alinha vermelho e azul ao verde por escala radial.

    A estimativa usa uma cópia reduzida (a escala não depende da resolução) e só
    há correção quando o alinhamento melhora de forma clara. Retorna a imagem e
    as escalas aplicadas a (vermelho, azul); (1.0, 1.0) significa "sem alteração".
    """
    import cv2
    import numpy as np
    small = rgb
    long_side = max(rgb.shape[:2])
    if long_side > 1000:
        factor = 1000 / long_side
        small = cv2.resize(rgb, None, fx=factor, fy=factor, interpolation=cv2.INTER_AREA)
    reference = _edge_strength(small[..., 1])
    scales = (_best_scale(small[..., 0], reference, max_dev, step, min_gain), _best_scale(small[..., 2], reference, max_dev, step, min_gain))
    if scales == (1.0, 1.0):
        return rgb, scales
    fixed = rgb.copy()
    for index, scale in zip((0, 2), scales):
        if scale != 1.0:
            fixed[..., index] = _scale_about_center(rgb[..., index], scale)
    return fixed, scales


def defringe_purple(rgb: Any, strength: float = 0.7) -> Any:
    """Franja roxa/magenta (aberração axial): reduz a cor só onde ela encosta em luz estourada.

    A franja verdadeira nasce ao lado de áreas clipadas (céu atrás de galhos, janelas,
    reflexos). Sem exigir isso, fundos violeta reais viravam halos cinza (FOTO 110).
    """
    import cv2
    import numpy as np
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    lightness, a_ch, b_ch = lab[..., 0], lab[..., 1] - 128, lab[..., 2] - 128
    kernel = np.ones((3, 3), np.uint8)
    edges = (_edge_strength(lightness) > 60).astype(np.uint8)
    highlights = (lightness >= 225).astype(np.uint8)  # escala OpenCV 0-255, ~L* 88
    near = cv2.dilate(edges, kernel, iterations=3) & cv2.dilate(highlights, kernel, iterations=3)
    purple = ((a_ch > 8) & (b_ch < -8)).astype(np.float32)
    mask = cv2.GaussianBlur(near.astype(np.float32) * purple, (0, 0), 1.0) * strength
    if not mask.any():
        return rgb
    lab[..., 1] = 128 + a_ch * (1 - mask)
    lab[..., 2] = 128 + b_ch * (1 - mask)
    converted = cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)
    return np.where((mask > 0.01)[..., None], converted, rgb)  # o resto fica byte a byte igual


FBCNN_DIR = Path(__file__).resolve().parent / "modelos" / "fbcnn"
_FBCNN_MODEL = None


def _fbcnn() -> Any:
    """FBCNN (ICCV 2021, Apache 2.0), carregado uma vez. weights_only impede código no .pth."""
    global _FBCNN_MODEL
    if _FBCNN_MODEL is None:
        import torch
        sys.path.insert(0, str(FBCNN_DIR))
        from network_fbcnn import FBCNN
        model = FBCNN(in_nc=3, out_nc=3, nc=[64, 128, 256, 512], nb=4, act_mode="R")
        state = torch.load(FBCNN_DIR / "fbcnn_color.pth", map_location="cpu", weights_only=True)
        model.load_state_dict(state, strict=True)
        device = "cuda" if torch.cuda.is_available() else "cpu"  # RTX 3050 quando houver PyTorch com CUDA
        _FBCNN_MODEL = model.eval().to(device)
    return _FBCNN_MODEL


def remove_jpeg_artifacts(rgb: Any, tile: int = 512, overlap: int = 32) -> tuple[Any, int]:
    """Remove blocos e ruído de compressão JPEG. Retorna a imagem e a qualidade JPEG estimada (0-100).

    A qualidade é estimada uma vez num recorte central e reaplicada a todos os blocos,
    para o resultado ser uniforme. Blocos começam em múltiplos de 8 (grade do JPEG) e
    se sobrepõem para não deixar costura; isso limita a memória em fotos grandes.
    """
    import numpy as np
    import torch
    assert tile % 8 == 0 and overlap % 8 == 0 and tile > 2 * overlap
    model = _fbcnn()
    device = next(model.parameters()).device
    height, width = rgb.shape[:2]

    def to_tensor(array: Any) -> Any:
        return torch.from_numpy(np.ascontiguousarray(array)).permute(2, 0, 1).float().div(255).unsqueeze(0).to(device)

    with torch.inference_mode():
        cy, cx = max(0, (height - tile) // 2) // 8 * 8, max(0, (width - tile) // 2) // 8 * 8
        _, qf = model(to_tensor(rgb[cy:cy + tile, cx:cx + tile]))
        out = np.empty((height, width, 3), np.float32)
        step = tile - 2 * overlap
        for y0 in range(0, height, step):
            for x0 in range(0, width, step):
                ya, xa = max(0, y0 - overlap), max(0, x0 - overlap)
                yb, xb = min(height, y0 + step + overlap), min(width, x0 + step + overlap)
                pred, _ = model(to_tensor(rgb[ya:yb, xa:xb]), qf)
                pred = pred[0].clamp(0, 1).permute(1, 2, 0).cpu().numpy()
                y1, x1 = min(height, y0 + step), min(width, x0 + step)
                out[y0:y1, x0:x1] = pred[y0 - ya:y1 - ya, x0 - xa:x1 - xa]
    return (out * 255).round().astype(np.uint8), round((1 - float(qf)) * 100)


def enhance_rgb(rgb: Any, denoise_strength: int = 3, white_balance: bool = True) -> Any:
    """Correção conservadora: balanço cinza, contraste/exposição, denoise e unsharp."""
    import cv2
    import numpy as np
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    if white_balance:
        bgr = _gray_world(bgr)
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    l_channel, a_channel, b_channel = cv2.split(lab)
    low, high = np.percentile(l_channel, (1.0, 99.0))
    if high > low + 2:
        l_channel = np.clip((l_channel.astype(np.float32) - low) * 255.0 / (high - low), 0, 255).astype(np.uint8)
    lab = cv2.merge((l_channel, a_channel, b_channel))
    bgr = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
    if denoise_strength > 0:
        bgr = cv2.fastNlMeansDenoisingColored(bgr, None, denoise_strength, denoise_strength, 7, 21)
    bgr = cv2.bilateralFilter(bgr, 5, 20, 20)
    blurred = cv2.GaussianBlur(bgr, (0, 0), 0.7)
    bgr = cv2.addWeighted(bgr, 1.18, blurred, -0.18, 0)
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def load_rgb(path: Path) -> Any:
    from PIL import Image, ImageOps
    with Image.open(path) as image:
        return ImageOps.exif_transpose(image).convert("RGB")


def convert_to_cmyk(image: Any, profile_path: Path | None, allow_generic: bool = False) -> tuple[Any, bytes | None]:
    from PIL import ImageCms
    if not profile_path:
        if not allow_generic:
            raise ValueError("Informe --cmyk-profile ou use --allow-generic-cmyk")
        return image.convert("CMYK"), None
    destination = ImageCms.getOpenProfile(str(profile_path))
    source = ImageCms.createProfile("sRGB")
    converted = ImageCms.profileToProfile(image, source, destination, outputMode="CMYK")
    return converted, destination.tobytes()


def process_one(record: PhotoRecord, source: Path, output_dir: Path, profile_path: Path | None, args: argparse.Namespace) -> dict[str, Any]:
    import numpy as np
    from PIL import Image
    pixels = np.array(load_rgb(source))
    # Na resolução original, antes de ampliar: ampliar primeiro aumentaria os blocos e as franjas.
    quality = ""
    if not args.sem_artefatos:
        pixels, quality = remove_jpeg_artifacts(pixels)
    pixels, ca_scales = correct_chromatic_aberration(pixels)
    if args.defringe:
        pixels = defringe_purple(pixels)
    rgb = Image.fromarray(pixels, mode="RGB")
    width, height = rgb.size
    if record.tamanho_mm:
        target = calculate_target_size(width, height, *parse_mm_pair(record.tamanho_mm), args.dpi)
    else:  # fora da planilha: sem tamanho impresso definido, mantém as dimensões
        target = (width, height)
    # A diagramação pode usar a foto maior (sangrada/recortada) que a planilha previa: amplia, nunca reduz.
    layout_long_side = read_size_overrides(Path(args.tamanhos)).get(record.foto.casefold(), 0)
    if layout_long_side > max(target):
        scale = layout_long_side / max(width, height)
        target = (round(width * scale), round(height * scale))
    if target != rgb.size:
        rgb = rgb.resize(target, Image.Resampling.LANCZOS)
    white_balance = record.foto.casefold() not in {item.casefold() for item in args.sem_balanco}
    enhanced = enhance_rgb(np.array(rgb), args.denoise, white_balance)
    rgb = Image.fromarray(enhanced, mode="RGB")
    cmyk, icc = convert_to_cmyk(rgb, profile_path, args.allow_generic_cmyk)
    output_name = build_output_name(record.foto, record.autor)
    output_path = output_dir / output_name
    if args.execute:
        output_dir.mkdir(parents=True, exist_ok=True)
        save_args = {"quality": args.quality, "subsampling": 0, "optimize": True, "dpi": (args.dpi, args.dpi)}
        if icc:
            save_args["icc_profile"] = icc
        cmyk.save(output_path, "JPEG", **save_args)
    return {"foto": record.foto, "origem": record.observacao, "arquivo": source.name, "saida": output_name, "autor": normalize_credit(record.autor), "status": "simulado" if not args.execute else "processado", "largura": target[0], "altura": target[1],
            "qualidade_jpeg": quality, "aberracao": "" if ca_scales == (1.0, 1.0) else f"R x{ca_scales[0]} B x{ca_scales[1]}", "erro": ""}


def run(args: argparse.Namespace) -> int:
    image_dir = Path(args.input_dir).resolve()
    xlsx = Path(args.xlsx).resolve()
    output_dir = Path(args.output_dir).resolve()
    profile_path = Path(args.cmyk_profile).resolve() if args.cmyk_profile else None
    if not image_dir.is_dir():
        raise FileNotFoundError(f"Diretório não encontrado: {image_dir}")
    if not xlsx.is_file():
        raise FileNotFoundError(f"Planilha não encontrada: {xlsx}")
    if profile_path and not profile_path.is_file():
        raise FileNotFoundError(f"Perfil ICC não encontrado: {profile_path}")
    if not args.sem_artefatos and not (FBCNN_DIR / "fbcnn_color.pth").is_file():
        raise FileNotFoundError(f"Modelo FBCNN não encontrado em {FBCNN_DIR}; baixe-o ou use --sem-artefatos")
    records = read_xlsx_records(xlsx)
    sources = find_source_files(image_dir)
    for record in records:
        record.observacao = "planilha"  # coluna "origem" do relatório
    jobs = [(record, sources.get(record_source_key(record, sources), [])) for record in records]
    for key in extra_keys(records, sources):
        label = photo_key(sources[key][0].name)
        jobs.append((PhotoRecord(label, "", "", "", "", "", "", "fora da planilha"), sources[key]))
    report: list[dict[str, Any]] = []
    for index, (record, candidates) in enumerate(jobs):
        if args.limit and index >= args.limit:
            break
        if record.foto.casefold() in {item.casefold() for item in args.ignorar}:
            report.append({"foto": record.foto, "origem": record.observacao, "status": "não aplicável", "erro": "ignorado por decisão editorial"})
            continue
        if not candidates:
            report.append({"foto": record.foto, "origem": record.observacao, "arquivo": "", "saida": "", "autor": DEFAULT_CREDIT, "status": "ausente", "largura": "", "altura": "", "erro": "arquivo não localizado"})
            continue
        source = max(candidates, key=lambda item: item.stat().st_size)
        record.arquivo = source.name
        try:
            record.autor = read_author(source)
            report.append(process_one(record, source, output_dir, profile_path, args))
        except Exception as exc:
            report.append({"foto": record.foto, "origem": record.observacao, "arquivo": source.name, "saida": "", "autor": normalize_credit(record.autor), "status": "falha", "largura": "", "altura": "", "erro": f"{type(exc).__name__}: {exc}"})
    report_dir = output_dir.parent / "RELATORIO"
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / "relatorio_processamento.csv"
    with report_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=["foto", "origem", "arquivo", "saida", "autor", "status", "largura", "altura", "qualidade_jpeg", "aberracao", "erro"])
        writer.writeheader()
        writer.writerows(report)
    counts: dict[str, int] = {}
    for item in report:
        counts[item["status"]] = counts.get(item["status"], 0) + 1
    print(f"Registros: {len(report)} | " + " | ".join(f"{key}: {value}" for key, value in sorted(counts.items())))
    print(f"Relatório: {report_path}")
    return 0 if not any(item["status"] == "falha" for item in report) else 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", default="IMAGENS")
    parser.add_argument("--xlsx", default="Fotos_baixa_resolucao (1).xlsx")
    parser.add_argument("--output-dir", default="SAIDA_CMYK")
    parser.add_argument("--cmyk-profile", help="Arquivo ICC CMYK aprovado pela gráfica")
    parser.add_argument("--allow-generic-cmyk", action="store_true", help="Permite CMYK genérico sem perfil; não recomendado para entrega")
    parser.add_argument("--dpi", type=int, default=300)
    parser.add_argument("--quality", type=int, default=95)
    parser.add_argument("--denoise", type=int, default=3)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--ignorar", nargs="*", default=["eq1"], help="Registros da planilha fora do lote (decisão editorial de 24/11/2026: eq1)")
    parser.add_argument("--sem-balanco", nargs="*", default=["33", "66", "96", "97"],
                        help="Fotos sem balanço de branco: ilustrações e cenas em que ele altera a pele (decisão de 24/11/2026)")
    parser.add_argument("--tamanhos", default="tamanhos_diagramacao.csv",
                        help="CSV foto,lado_maior_px com o tamanho que a diagramação exige; amplia, nunca reduz")
    parser.add_argument("--sem-artefatos", action="store_true", help="Não remove artefatos de JPEG (FBCNN)")
    parser.add_argument("--defringe", action="store_true", help="Reduz franja roxa junto a luz estourada; experimental, revise o resultado")
    parser.add_argument("--execute", action="store_true", help="Grava saídas; sem esta opção, executa simulação")
    return parser


if __name__ == "__main__":
    try:
        raise SystemExit(run(build_parser().parse_args()))
    except Exception as exc:
        print(f"ERRO: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
