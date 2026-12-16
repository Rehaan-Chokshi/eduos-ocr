import hashlib
import re
import unicodedata
from pathlib import Path

from collections import Counter
from contextlib import ExitStack

import pypdfium2 as pdfium
from PIL import Image, ImageOps
from pypdf import PdfReader
from src.ocr import MIN_CONFIDENCE, OCR_METHOD, check_size, perform_ocr, recognize_pdf_page


def calculate_sha256(file_path):
    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:
        for block in iter(lambda: file.read(65536), b""):
            sha256.update(block)

    return sha256.hexdigest()


def expected_language(file_path):
    hints = {"gujarati": "guj", "hindi": "hin", "english": "eng"}
    return next((hints[p.lower()] for p in reversed(Path(file_path).parent.parts)
                 if p.lower() in hints), "unknown")


def detect_language(text):
    text = re.sub(r"(?:https?|file):/\S+", "", text, flags=re.I)
    scores = {
        "guj": sum(c.isalpha() for c in re.findall(r"[\u0A80-\u0AFF]", text)),
        "hin": sum(c.isalpha() for c in re.findall(r"[\u0900-\u097F]", text)),
        "eng": len(re.findall(r"[a-zA-Z]", text))
    }

    if max(scores.values()) == 0:
        return "unknown"

    return max(scores, key=scores.get)


def is_garbled(text):

    if not text or not text.strip():
        return True

    visible = [
        c for c in text
        if not c.isspace()
    ]

    if not visible:
        return True

    invalid = sum(
        c == "\ufffd"
        or unicodedata.category(c) in {
            "Cc", "Co", "Cs"
        }
        for c in visible
    )

    letters = sum(
        c.isalpha() for c in visible
    )

    greek = sum(
        "\u0370" <= c <= "\u03ff"
        or "\u1f00" <= c <= "\u1fff"
        for c in visible
    )

    if invalid / len(visible) > 0.05:
        return True

    if letters / len(visible) < 0.20:
        return True

    indic = any("\u0900" <= c <= "\u097f" or "\u0a80" <= c <= "\u0aff" for c in visible)
    if indic and (greek / len(visible) > 0.01 or
                  any("\u1b00" <= c <= "\u1cff" for c in visible)):
        return True

    # Detect suspicious Indic character ordering.

    malformed_patterns = [
        r"(?<![\u0900-\u097F])[\u093E-\u094C\u094D]",
        r"(?<![\u0A80-\u0AFF])[\u0ABE-\u0ACC\u0ACD]",
        r"[\u093E-\u094C]र्(?=\s|[।.,!?]|$)",
        r"[\u0ABE-\u0ACC]ર્(?=\s|[.,!?]|$)"
    ]

    for pattern in malformed_patterns:

        if re.search(pattern, text):
            return True

    return False


def credible_english(text):
    # A folder may contain bilingual question banks or a legacy Latin-coded Indic font.
    words = re.findall(r"[a-z]+", text.casefold())
    common = {"a", "an", "the", "is", "are", "of", "in", "and", "for", "by", "to", "do",
              "with", "from", "on", "what", "which", "how", "write", "answer", "given"}
    hits = [w for w in words if w in common]
    return len(set(hits)) >= 4 and len(hits) >= 0.15 * len(words)


def numeric_tokens(text):
    """Compare multi-digit groups across scripts without modifying either source."""
    return Counter("".join(str(unicodedata.decimal(ch)) for ch in token)
                   for token in re.findall(r"\d{2,}", text))


def page_record(path, digest, number, expected, text, method, confidence, issues):
    if confidence is not None:
        if confidence < MIN_CONFIDENCE:
            issues.append("LOW_OCR_CONFIDENCE")
        if is_garbled(text):
            issues.append("UNREADABLE_PAGE")
    language = detect_language(text)
    if expected != "unknown" and language != expected:
        issues.append("LANGUAGE_MISMATCH")
    return {"source_filename": path.name, "sha256": digest, "page": number,
            "language": language, "extraction_method": method, "text": text,
            "ocr_confidence": confidence, "issues": issues}


def extract_pdf(file_path):
    path = Path(file_path)
    digest = calculate_sha256(path)
    expected = expected_language(path)
    records = []
    with ExitStack() as stack:
        document = None
        stream = stack.enter_context(path.open("rb"))
        try:
            reader = PdfReader(stream)
            count = len(reader.pages)
        except Exception:
            reader = None
            document = stack.enter_context(pdfium.PdfDocument(str(path)))
            count = len(document)
        if count == 0:
            raise ValueError("Document has no pages")
        for number in range(1, count + 1):
            issues = []
            text = ""
            if reader is not None:
                try:
                    page = reader.pages[number - 1]
                    legacy_hindi = False

                    def inspect_font(fragment, cm, tm, font, size):
                        nonlocal legacy_hindi
                        if fragment.strip() and font and "chanakya" in str(font.get("/BaseFont", "")).casefold():
                            legacy_hindi = True

                    text = page.extract_text(visitor_text=inspect_font) or ""
                    if legacy_hindi and detect_language(text) == "eng":
                        issues.append("LEGACY_HINDI_FONT")
                except Exception as error:
                    issues.append(f"TEXT_EXTRACTION_FAILED: {type(error).__name__}")
            else:
                issues.append("PDF_TEXT_READER_FAILED")
            # Repeated publisher URLs are weak language evidence on sparse pages.
            detected = detect_language(text)
            if not text.strip():
                issues.append("BLANK_TEXT")
            elif is_garbled(text):
                issues.append("GARBLED_TEXT")
            elif expected in {"hin", "guj"} and detected == "eng" and not credible_english(text):
                issues.append("TEXT_LAYER_LANGUAGE_MISMATCH")

            layout = []
            method, confidence = "pypdf", None
            if issues:
                hint = ("hin" if "LEGACY_HINDI_FONT" in issues else
                        detected if detected in {"hin", "guj"} else expected)
                try:
                    if document is None:
                        document = stack.enter_context(pdfium.PdfDocument(str(path)))
                    layer_numbers = numeric_tokens(text)
                    text, confidence = recognize_pdf_page(document, number, hint, layout)
                    if layer_numbers - numeric_tokens(text):
                        issues.append("OCR_NUMERIC_DISAGREEMENT")
                    method = OCR_METHOD
                except Exception as error:
                    method, text = "failed", ""
                    issues.append(f"OCR_FAILED: {error}")
            records.append(page_record(path, digest, number, expected, text, method, confidence, issues))
            if layout and method == OCR_METHOD:
                records[-1]["ocr_lines"] = layout
    return records


def extract_image(file_path):
    path = Path(file_path)
    digest = calculate_sha256(path)
    expected = expected_language(path)
    records = []
    with Image.open(path) as image:
        for index in range(getattr(image, "n_frames", 1)):
            issues = []
            try:
                image.seek(index)
                check_size(*image.size)
                text, confidence = perform_ocr(ImageOps.exif_transpose(image), expected)
                method = OCR_METHOD
            except Exception as error:
                text, method, confidence = "", "failed", None
                issues.append(f"OCR_FAILED: {error}")
            records.append(page_record(path, digest, index + 1, expected, text, method, confidence, issues))
    return records
