"""Offline Tesseract recognition. Preserve engine text, including line breaks."""
import csv
import math
import os
import subprocess
import tempfile
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageOps

try:
    from tesserocr import PSM, PyTessBaseAPI, tesseract_version
except ModuleNotFoundError as error:
    if error.name != "tesserocr":
        raise
    PyTessBaseAPI = None

TESSDATA = str(Path(__file__).resolve().parents[1] / "tessdata")
OCR_DPI = 300
MIN_CONFIDENCE = 70
MAX_PIXELS = 30_000_000
OCR_METHOD = "tesserocr" if PyTessBaseAPI else "tesseract-cli"


def engine_version():
    if PyTessBaseAPI:
        return str(tesseract_version())
    return subprocess.check_output(["tesseract", "--version"], text=True).splitlines()[0]


def check_size(width, height):
    if not (width > 0 and height > 0 and width * height <= MAX_PIXELS):
        raise ValueError("Image exceeds recognition pixel budget or has invalid dimensions")


def preprocess_image(image):
    if "A" in image.getbands() or "transparency" in image.info:
        rgba = image.convert("RGBA")
        background = Image.new("RGB", image.size, "white")
        background.paste(rgba, mask=rgba.getchannel("A"))
        image = background
    return ImageOps.autocontrast(ImageOps.grayscale(image))


def _cli_ocr(image, languages):
    with tempfile.TemporaryDirectory() as directory:
        base = Path(directory) / "result"
        image_path = base.with_suffix(".png")
        image.save(image_path, dpi=(OCR_DPI, OCR_DPI))
        result = subprocess.run(
            ["tesseract", str(image_path), str(base), "--tessdata-dir", TESSDATA,
             "-l", languages, "--psm", "3", "-c", "tessedit_create_txt=1",
             "-c", "tessedit_create_tsv=1"],
            capture_output=True, text=True, timeout=120,
            env={**os.environ, "OMP_THREAD_LIMIT": "1"},
        )
        if result.returncode or "Failed loading language" in result.stderr:
            raise RuntimeError(result.stderr.strip().replace(directory, "<temp>"))
        with base.with_suffix(".tsv").open(encoding="utf-8", newline="") as stream:
            rows = csv.DictReader(stream, delimiter="\t", quoting=csv.QUOTE_NONE)
            scores = [float(r["conf"]) for r in rows if r["level"] == "5"]
        confidence = int(sum(scores) / len(scores)) if scores else 0
        return base.with_suffix(".txt").read_bytes().decode("utf-8").strip(), confidence


def perform_ocr(image, language):
    check_size(*image.size)
    image = preprocess_image(image)
    languages = {"eng": "eng", "hin": "hin+eng", "guj": "guj+eng"}.get(language, "eng+hin+guj")
    if PyTessBaseAPI is None:
        return _cli_ocr(image, languages)
    with PyTessBaseAPI(path=TESSDATA, lang=languages, psm=PSM.AUTO) as api:
        api.SetImage(image)
        return api.GetUTF8Text().strip(), api.MeanTextConf()


def recognize_pdf_page(document, page_number, language):
    page = document[page_number - 1]
    try:
        scale = OCR_DPI / 72
        check_size(*(math.ceil(s * scale) for s in page.get_size()))
        bitmap = page.render(scale=scale)
        try:
            return perform_ocr(bitmap.to_pil(), language)
        finally:
            bitmap.close()
    finally:
        page.close()


def ocr_pdf_page(file_path, page_number, language):
    with pdfium.PdfDocument(str(file_path)) as document:
        return recognize_pdf_page(document, page_number, language)


def ocr_image(file_path, language):
    with Image.open(file_path) as image:
        check_size(*image.size)
        return perform_ocr(ImageOps.exif_transpose(image), language)
