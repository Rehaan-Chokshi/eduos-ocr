from pathlib import Path
import pypdfium2 as pdfium
from PIL import Image, ImageOps
from tesserocr import PyTessBaseAPI, PSM

TESSDATA = str(Path("tessdata").resolve())
OCR_DPI = 300
MIN_CONFIDENCE = 70


def preprocess_image(image):
    image = ImageOps.grayscale(image)
    image = ImageOps.autocontrast(image)
    return image


def perform_ocr(image, language):
    image = preprocess_image(image)

    if language not in ["eng", "hin", "guj"]:
        language = "eng+hin+guj"

    elif language != "eng":
        language = language + "+eng"

    with PyTessBaseAPI(
        path=TESSDATA,
        lang=language,
        psm=PSM.AUTO
    ) as api:

        api.SetImage(image)

        text = api.GetUTF8Text().strip()
        confidence = api.MeanTextConf()

    return text, confidence


def ocr_pdf_page(file_path, page_number, language):
    pdf = pdfium.PdfDocument(str(file_path))

    try:
        page = pdf[page_number - 1]

        try:
            bitmap = page.render(scale=OCR_DPI / 72)

            try:
                image = bitmap.to_pil().copy()
                return perform_ocr(image, language)
            finally:
                bitmap.close()

        finally:
            page.close()

    finally:
        pdf.close()


def ocr_image(file_path, language):
    with Image.open(file_path) as image:
        image = ImageOps.exif_transpose(image)
        return perform_ocr(image, language)
