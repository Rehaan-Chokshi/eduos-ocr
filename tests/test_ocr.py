import pytest
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from src.ocr import OCR_METHOD, PyTessBaseAPI, _cli_ocr

from src.extractor import extract_pdf, extract_image
from src.ocr import perform_ocr


@pytest.mark.parametrize(
    "language",
    ["eng", "hin", "guj"]
)
def test_language_pack(language):

    if PyTessBaseAPI is None:
        text, _ = _cli_ocr(Image.new("L", (500, 100), "white"), language)
        assert text == ""
        return

    with PyTessBaseAPI(
        path=str(Path("tessdata").resolve()),
        lang=language
    ) as api:

        assert api is not None


def test_english_image_ocr():

    image = Image.new(
        "RGB",
        (1400, 300),
        "white"
    )

    draw = ImageDraw.Draw(image)

    font = ImageFont.load_default(size=60)

    draw.text(
        (50, 80),
        "Energy is the ability to do work.",
        font=font,
        fill="black"
    )

    text, confidence = perform_ocr(
        image,
        "eng"
    )

    assert "energy" in text.lower()
    assert confidence > 0


def test_blank_image_ocr():

    image = Image.new(
        "RGB",
        (1000, 500),
        "white"
    )

    text, confidence = perform_ocr(
        image,
        "eng"
    )

    assert not text.strip()


def test_scanned_pdf(tmp_path):

    folder = tmp_path / "english"
    folder.mkdir()

    path = folder / "scan.pdf"

    image = Image.new(
        "RGB",
        (1400, 400),
        "white"
    )

    draw = ImageDraw.Draw(image)

    font = ImageFont.load_default(size=60)

    draw.text(
        (50, 100),
        "Energy is the ability to do work.",
        font=font,
        fill="black"
    )

    image.save(path, "PDF", resolution=150)

    pages = extract_pdf(path)

    assert len(pages) == 1
    assert pages[0]["extraction_method"] == OCR_METHOD
    assert pages[0]["language"] == "eng"
    assert "energy" in pages[0]["text"].lower()


@pytest.mark.parametrize(
    "language,folder,keyword",
    [
        ("hin", "hindi", "तुलसी"),
        ("guj", "gujarati", "પ્રશ્ન")
    ]
)
def test_real_multilingual_scan(
    language,
    folder,
    keyword
):

    filenames = {
        "hin": "hindi.pdf",
        "guj": "ગુજરાતી 2022.pdf"
    }

    path = Path("input") / folder / filenames[language]

    if not path.exists():
        pytest.skip(f"Missing test sample: {path}")

    pages = extract_pdf(path)

    ocr_pages = [
        p for p in pages
        if p["extraction_method"] == OCR_METHOD
        and p["language"] == language
    ]

    assert ocr_pages

    assert any(
        keyword in p["text"]
        for p in ocr_pages
    )

    assert all(
        p["page"] >= 1
        for p in ocr_pages
    )
