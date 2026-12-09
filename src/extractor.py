import hashlib
import re
import unicodedata
from pathlib import Path

from pypdf import PdfReader
from src.ocr import ocr_pdf_page, ocr_image, MIN_CONFIDENCE


def calculate_sha256(file_path):
    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:
        for block in iter(lambda: file.read(65536), b""):
            sha256.update(block)

    return sha256.hexdigest()


def expected_language(file_path):
    folders = [p.lower() for p in Path(file_path).parent.parts]

    if "gujarati" in folders:
        return "guj"

    if "hindi" in folders:
        return "hin"

    if "english" in folders:
        return "eng"

    return "unknown"


def detect_language(text):
    scores = {
        "guj": len(re.findall(r"[\u0A80-\u0AFF]", text)),
        "hin": len(re.findall(r"[\u0900-\u097F]", text)),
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

    if greek / len(visible) > 0.01:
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


def extract_pdf(file_path):
    file_path = Path(file_path)
    file_hash = calculate_sha256(file_path)
    expected = expected_language(file_path)

    reader = PdfReader(file_path)
    records = []

    for page_number, page in enumerate(reader.pages, start=1):

        issues = []
        confidence = None
        method = "pypdf"

        try:
            text = page.extract_text() or ""

        except Exception:
            text = ""
            issues.append("TEXT_EXTRACTION_FAILED")

        detected = detect_language(text)
        needs_ocr = False

        if not text.strip():
            issues.append("BLANK_TEXT")
            needs_ocr = True

        elif is_garbled(text):
            issues.append("GARBLED_TEXT")
            needs_ocr = True

        elif expected != "unknown" and detected != expected:
            issues.append("TEXT_LAYER_LANGUAGE_MISMATCH")
            needs_ocr = True

        if needs_ocr:

            try:
                text, confidence = ocr_pdf_page(
                    file_path,
                    page_number,
                    expected
                )

                method = "tesserocr"

                if confidence < MIN_CONFIDENCE:
                    issues.append("LOW_OCR_CONFIDENCE")

                if not text.strip() or is_garbled(text):
                    issues.append("UNREADABLE_PAGE")

            except Exception as error:
                method = "failed"
                issues.append(f"OCR_FAILED: {error}")

        language = detect_language(text)

        if expected != "unknown" and language != expected:
            issues.append("LANGUAGE_MISMATCH")

        records.append({
            "source_filename": file_path.name,
            "sha256": file_hash,
            "page": page_number,
            "language": language,
            "extraction_method": method,
            "text": text,
            "ocr_confidence": confidence,
            "issues": issues
        })

        print(
            f"{file_path.name} | "
            f"Page {page_number} | "
            f"{method} | "
            f"Language: {language} | "
            f"Confidence: {confidence}"
        )

    return records


def extract_image(file_path):
    file_path = Path(file_path)
    expected = expected_language(file_path)
    issues = []
    confidence = None

    try:
        text, confidence = ocr_image(file_path, expected)
        method = "tesserocr"

        if confidence < MIN_CONFIDENCE:
            issues.append("LOW_OCR_CONFIDENCE")

        if is_garbled(text):
            issues.append("UNREADABLE_PAGE")

    except Exception as error:
        text = ""
        method = "failed"
        issues.append(f"OCR_FAILED: {error}")

    language = detect_language(text)

    if expected != "unknown" and language != expected:
        issues.append("LANGUAGE_MISMATCH")

    return [{
        "source_filename": file_path.name,
        "sha256": calculate_sha256(file_path),
        "page": 1,
        "language": language,
        "extraction_method": method,
        "text": text,
        "ocr_confidence": confidence,
        "issues": issues
    }]
