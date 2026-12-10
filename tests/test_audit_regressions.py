"""Regression cases found during the independent source and corpus audit."""
import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfWriter

import compare_runs
import evaluate
import run
from src import extractor, ocr
from src.question_generator import generate_questions, generate_id, detect_question_issues
from tests.test_extraction import create_pdf
from tests.test_questions import make_page

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("text,expected", [
    ("Q.1. How many?\r\nAns 1: १६", "१६"),
    ("૧. કેટલા?\nજવાબ: ૪", "૪"),
    ("Q. How far?\rAnswer: 3.14 m", "3.14 m"),
    ("Q. Which unit?\nAnswer: W", "W"),
    ("Q. Name it?\r\nAns: two  words\r\non two lines.", "two  words\r\non two lines."),
    ("Q. Name it?\nAns:\nsecond line.", "second line."),
    ("Q. State the value.\nAns: =2+2", "=2+2"),
    ("Energy is the ability to do\r\nwork.", "Energy is the ability to do\r\nwork."),
    ("Dose is defined as 1.25 units.", "Dose is defined as 1.25 units."),
])
def test_exact_spans(text, expected):
    language = "guj" if "જવાબ" in text else "eng"
    row, = generate_questions([make_page(text, language)])
    assert row["answer"] == expected == text[row["answer_start"]:row["answer_end"]]


@pytest.mark.parametrize("text", [
    "Q. Which colour?\nA. Green\nB. Blue",
    "1. What year?\nA.1975 B.1965 C.1980 D.1971",
    "Q. One?\n2. Two?\nAns: second",
    "Q 1: What size?\nAns 2: six",
    "Q. First?\nNarrative paragraph unrelated to this question.\nAns: different answer",
    "Q. One?\nAns:\n\nNext topic",
    "Q. One?\nAns: first\nAnswer: second",
    "Q. One?\nAns: first\n1. another item",
    "Q. Something?\nAns: ---",
])
def test_ambiguous_or_missing_answers(text):
    page = make_page(text)
    drafts = generate_questions([page])
    assert all("One?" not in d["question"] and "First?" not in d["question"] for d in drafts)
    if "2. Two?" in text:
        assert [(r["question"], r["answer"]) for r in drafts] == [("Two?", "second")]
    else:
        assert not drafts
    assert detect_question_issues([page])


def test_no_statement_from_question_or_option():
    text = "Q. What is defined as the force of friction?\nA. Power is defined as energy per second."
    assert not [r for r in generate_questions([make_page(text)]) if r["question_type"] == "definition"]


def test_first_occurrence_is_not_assumed():
    t = "Energy.\nQ. Name the quantity?\nAnswer: Energy."
    d, = generate_questions([make_page(t)])
    assert d["answer_start"] == t.rindex("Energy.")


def test_paths_delimiters_and_significant_case():
    page = make_page("Q. What unit?\nAnswer: MW")
    assert generate_id(page, "a|b", "c") != generate_id(page, "a", "b|c")
    assert generate_id(page, "unit", "MW") != generate_id(page, "unit", "mW")
    copies = [page | {"source_path": folder+"/test.pdf"} for folder in ("one", "two")]
    assert len(generate_questions(copies)) == 2
    assert generate_questions(copies) == generate_questions(copies[::-1])


def test_canonical_equivalence_comparison_only():
    p = make_page("Q. Which word?\nAns: cafe\u0301")
    d, = generate_questions([p])
    assert d["answer"].endswith("e\u0301")
    assert generate_id(p, d["question"], "café") == d["draft_id"]


def test_heading_vs_wrapped_term():
    for text, term in [("Speaking Activity\nTurncoat is a type of solo debate.", "Turncoat"),
                       ("Financial\nliteracy refers to knowledge about money.", "Financial literacy")]:
        d, = generate_questions([make_page(text)])
        assert d["question"] == f"What is {term}?"


def test_greek_and_script_evidence():
    assert not extractor.is_garbled("The angle θ is the measure of rotation.")
    assert extractor.is_garbled("िहंदी भाषा")
    assert extractor.detect_language("१२३।") == "unknown"
    assert extractor.detect_language("ऊर्जा क्या है? file:///very/long/english/directory/name") == "hin"


def test_credible_english_in_gujarati_folder(tmp_path):
    folder = tmp_path / "gujarati"
    folder.mkdir()
    path = folder / "text.pdf"
    create_pdf(path)
    # Short, but with four independent English function words.
    p, = extractor.extract_pdf(path)
    assert p["extraction_method"] == "pypdf" and "LANGUAGE_MISMATCH" in p["issues"]


def test_multipage_tiff_with_page_failure(tmp_path, monkeypatch):
    path = tmp_path / "book.tiff"
    a = Image.new("L", (120, 90), 255)
    a.save(path, save_all=True, append_images=[Image.new("L", a.size, 0)])
    def recognize(im, language):
        if im.getpixel((0, 0)) == 0:
            raise RuntimeError("second frame unavailable")
        return "Readable page", 90
    monkeypatch.setattr(extractor, "perform_ocr", recognize)
    records = extractor.extract_image(path)
    assert [p["page"] for p in records] == [1, 2]
    assert records[0]["text"] == "Readable page"
    assert records[1]["extraction_method"] == "failed"
    assert not records[1]["text"]
    assert "OCR_FAILED: second frame unavailable" in records[1]["issues"]


def test_transparent_image_actual_ocr():
    image = Image.new("RGBA", (1400, 240), (0, 0, 0, 0))
    ImageDraw.Draw(image).text((35, 50), "Energy is the ability to do work.",
                               fill="black", font=ImageFont.load_default(size=60))
    assert ocr.perform_ocr(image, "eng")[0] == "Energy is the ability to do work."


def test_image_budget_checked_before_render():
    with pytest.raises(ValueError, match="pixel budget"):
        ocr.check_size(6000, 6000)


def test_pdf_reader_failure_can_recover_via_rendering(tmp_path, monkeypatch):
    path = tmp_path / "sample.pdf"
    create_pdf(path)
    def unavailable(stream):
        raise ValueError("cannot parse text layer")
    monkeypatch.setattr(extractor, "PdfReader", unavailable)
    page, = extractor.extract_pdf(path)
    assert page["page"] == 1 and page["extraction_method"] == ocr.OCR_METHOD
    assert "PDF_TEXT_READER_FAILED" in page["issues"] and "Energy" in page["text"]


def test_failed_render_never_releases_bad_layer(tmp_path, monkeypatch):
    path = tmp_path / "blank.pdf"
    writer = PdfWriter()
    writer.add_blank_page(144, 144)
    writer.write(path)
    def unavailable(*args):
        raise RuntimeError("render failed")
    monkeypatch.setattr(extractor, "recognize_pdf_page", unavailable)
    p, = extractor.extract_pdf(path)
    assert p["text"] == "" and p["extraction_method"] == "failed"
    assert "OCR_FAILED: render failed" in p["issues"]
    assert not generate_questions([p])


@pytest.fixture
def bundle(tmp_path):
    root = tmp_path / "input"
    root.mkdir()
    create_pdf(root / "book.pdf")
    out = tmp_path / "run"
    run.run(root, out)
    return root, out


def test_run_checks_copies_and_handles_nonempty_destination(bundle):
    root, out = bundle
    with pytest.raises(ValueError, match="already contains"):
        run.run(root, out)
    source = root / "book.pdf"
    source.write_bytes(source.read_bytes() + b"\n")
    assert any("identity differs" in e for e in evaluate.evaluate(out, root)["integrity_errors"])


@pytest.mark.parametrize("field,value", [("page", "2"), ("sha256", "0"*64),
                                          ("answer_start", "1"), ("draft_id", "wrong"),
                                          ("source_path", "../book.pdf"), ("answer", " " )])
def test_tampered_draft_fails(bundle, field, value):
    root, out = bundle
    path = out / "draft_questions.csv"
    row, = evaluate.read_csv(path)
    row[field] = value
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=row)
        writer.writeheader()
        writer.writerow(row)
    report = evaluate.evaluate(out, root)
    assert report["invalid_provenance"] == 1 and report["integrity_errors"]


def test_duplicate_page_fails(bundle):
    root, out = bundle
    path = out / "pages.json"
    pages = json.loads(path.read_text())
    path.write_text(json.dumps(pages*2))
    assert any("page coverage" in e for e in evaluate.evaluate(out, root)["integrity_errors"])


def test_cli_partial_exit_and_outside_project_working_directory(tmp_path):
    root = tmp_path / "in"
    root.mkdir()
    create_pdf(root / "good.pdf")
    (root / "unreadable.pdf").write_bytes(b"unreadable")
    out = tmp_path / "out"
    result = subprocess.run([sys.executable, str(ROOT / "run.py"), "--input", str(root),
                             "--output", str(out)], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 2, result.stderr
    summary = json.loads((out / "run_summary.json").read_text())
    assert (summary["failed_files"], summary["total_drafts"]) == (1, 1)


def test_linked_input_and_overlap(bundle):
    root, out = bundle
    (root / "linked.pdf").symlink_to(root / "book.pdf")
    with pytest.raises(ValueError, match="Linked input"):
        run.create_manifest(root)
    with pytest.raises(ValueError, match="separate"):
        run.run(root, root / "sub")


def test_review_is_preserved_and_formula_display_escaped(bundle):
    root, out = bundle
    sheet = out / "review_sheet.csv"
    sheet.write_text("review in progress")
    evaluate.evaluate(out, root)
    assert sheet.read_text() == "review in progress"
    assert evaluate.worksheet_cell(" =2+2") == "' =2+2"


def test_comparison_detects_drift_in_summary(bundle, monkeypatch):
    root, a = bundle
    b = a.with_name("second")
    run.run(root, b)
    path = b / "run_summary.json"
    summary = json.loads(path.read_text())
    summary["failed_files"] = 3
    path.write_text(json.dumps(summary))
    report = b.parent / "compare.json"
    monkeypatch.setattr(sys, "argv", ["compare", "--run1", str(a), "--run2", str(b), "--report", str(report)])
    with pytest.raises(SystemExit) as status:
        compare_runs.main()
    assert status.value.code == 1
    assert not json.loads(report.read_text())["checks"]["same_summary_except_runtime"]


def test_digit_disagreement_tracks_multiplicity_and_script():
    assert extractor.numeric_tokens("১৬ 13, १३, 99") == extractor.numeric_tokens("16 13, 13, ૯૯")
    assert extractor.numeric_tokens("16 and 16") - extractor.numeric_tokens("16 and 6") == {"16": 1}


def test_text_layer_digit_disagreement_flagged_without_rewriting(tmp_path, monkeypatch):
    # Genuine text layer with a deliberately mismatched recognition result supplied at engine boundary.
    path = tmp_path / "sample.pdf"
    create_pdf(path)
    data = path.read_bytes().replace(b"do work.", b"get 123.")
    path.write_bytes(data)
    monkeypatch.setattr(extractor, "is_garbled", lambda text: text.endswith("123."))
    monkeypatch.setattr(extractor, "recognize_pdf_page", lambda *args: ("Value is 23.", 91))
    p, = extractor.extract_pdf(path)
    assert "OCR_NUMERIC_DISAGREEMENT" in p["issues"] and p["text"] == "Value is 23."
