import hashlib
from pathlib import Path

from src.extractor import (
    extract_pdf,
    calculate_sha256,
    detect_language,
    is_garbled
)


def create_pdf(path):

    stream = (
        b"BT /F1 18 Tf 50 750 Td "
        b"(Energy is the ability to do work.) Tj ET"
    )

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",

        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",

        b"<< /Type /Page /Parent 2 0 R "
        b"/MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 4 0 R >> >> "
        b"/Contents 5 0 R >>",

        b"<< /Type /Font /Subtype /Type1 "
        b"/BaseFont /Helvetica >>",

        b"<< /Length " +
        str(len(stream)).encode() +
        b" >>\nstream\n" +
        stream +
        b"\nendstream"
    ]

    data = b"%PDF-1.4\n"
    offsets = [0]

    for i, obj in enumerate(objects, 1):

        offsets.append(len(data))

        data += (
            f"{i} 0 obj\n".encode()
            + obj
            + b"\nendobj\n"
        )

    xref = len(data)

    data += b"xref\n0 6\n"
    data += b"0000000000 65535 f \n"

    for offset in offsets[1:]:
        data += f"{offset:010d} 00000 n \n".encode()

    data += (
        b"trailer\n"
        b"<< /Size 6 /Root 1 0 R >>\n"
        b"startxref\n"
        + str(xref).encode()
        + b"\n%%EOF\n"
    )

    Path(path).write_bytes(data)


def test_selectable_pdf(tmp_path):

    path = tmp_path / "sample.pdf"

    create_pdf(path)

    pages = extract_pdf(path)

    assert len(pages) == 1
    assert pages[0]["page"] == 1
    assert pages[0]["language"] == "eng"
    assert pages[0]["extraction_method"] == "pypdf"

    assert (
        "Energy is the ability to do work."
        in pages[0]["text"]
    )


def test_sha256(tmp_path):

    path = tmp_path / "sample.pdf"

    create_pdf(path)

    expected = hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

    assert calculate_sha256(path) == expected


def test_english_detection():

    assert detect_language("Hello world") == "eng"


def test_hindi_detection():

    assert detect_language("ऊर्जा कार्य करने की क्षमता है") == "hin"


def test_gujarati_detection():

    assert detect_language("ઊર્જા એટલે કાર્ય કરવાની ક્ષમતા") == "guj"


def test_blank_detection():

    assert is_garbled("") is True


def test_garbled_detection():

    assert is_garbled("\ufffd\ufffd\ufffd\ufffd") is True


def test_valid_text():

    assert is_garbled("Energy is the ability to do work.") is False
