"""Verify draft spans and identities against page records and current input bytes."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image
from pypdf import PdfReader

from main import source_files
from src.extractor import calculate_sha256
from src.question_generator import generate_id


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def worksheet_cell(value):
    # Only the human worksheet is display-escaped. Canonical CSV/spans stay verbatim.
    if isinstance(value, str) and (value.lstrip().startswith(("=", "+", "-", "@")) or
                                   value.startswith(("\t", "\r", "\n"))):
        return "'" + value
    return value


def evaluate(output, root):
    output, root = Path(output), Path(root)
    pages = json.loads((output / "pages.json").read_text(encoding="utf-8"))
    manifest = json.loads((output / "input_manifest.json").read_text(encoding="utf-8"))
    drafts = read_csv(output / "draft_questions.csv")
    failures = {r["source_path"] for r in read_csv(output / "issues.csv") if r["issue"].startswith("FILE_FAILED:")}
    errors = []
    paths = {p.relative_to(root).as_posix(): p for p in source_files(root)}
    entries = {r["relative_path"]: r for r in manifest}
    if paths.keys() != entries.keys() or len(entries) != len(manifest):
        errors.append("Manifest differs from input inventory")
    by_path = defaultdict(list)
    for p in pages:
        by_path[p["source_path"]].append(p)
    if (by_path.keys() | failures) != paths.keys() or failures & by_path.keys():
        errors.append("Page and file-failure inventories do not account for every source exactly once")
    for relative in sorted(paths.keys() & entries.keys()):
        path, item = paths[relative], entries[relative]
        digest = calculate_sha256(path)
        if (path.name, digest, path.stat().st_size) != (item["filename"], item["sha256"], item["size_bytes"]):
            errors.append(f"File identity differs: {relative}")
        if relative in failures:
            continue
        records = by_path[relative]
        if path.suffix.lower() == ".pdf":
            with pdfium.PdfDocument(str(path)) as document:
                count = len(document)
            with path.open("rb") as stream:
                reader = None
                for p in records:
                    if p["extraction_method"] == "pypdf":
                        reader = reader if reader is not None else PdfReader(stream)
                        if (not 1 <= p["page"] <= count or
                                (reader.pages[p["page"] - 1].extract_text() or "") != p["text"]):
                            errors.append(f"PDF text differs: {relative} page {p['page']}")
        else:
            with Image.open(path) as image:
                count = getattr(image, "n_frames", 1)
        if [p["page"] for p in records] != list(range(1, count + 1)):
            errors.append(f"Physical page coverage differs: {relative}")
        if any((p["source_filename"], p["sha256"]) != (path.name, digest) for p in records):
            errors.append(f"Page identity differs: {relative}")
    lookup = {(p["source_path"], str(p["page"])): p for p in pages}
    reviews = []
    valid = 0
    for d in drafts:
        p = lookup.get((d["source_path"], d["page"]))
        try:
            a, b = int(d["answer_start"]), int(d["answer_end"])
        except ValueError:
            a, b = -1, -1
        ok = bool(p and all(d[k] == p[k] for k in ("source_filename", "sha256", "language", "extraction_method"))
                  and d["answer"].strip() and 0 <= a < b <= len(p["text"])
                  and p["text"][a:b] == d["answer"] and generate_id(p, d["question"], d["answer"]) == d["draft_id"])
        valid += ok
        if not ok:
            errors.append(f"Invalid draft record: {d['draft_id']}")
        reviews.append({**d, "extracted_text_provenance": "PASS" if ok else "FAIL",
                        "question_correct": "Pending", "answer_correct": "Pending", "ocr_correct": "Pending",
                        "usable_question": "Pending", "manual_fix_required": "Pending", "reviewer_notes": ""})
    duplicates = len(drafts) - len({d["draft_id"] for d in drafts})
    if duplicates:
        errors.append("Duplicate draft IDs")
    languages = {}
    for lang in ("eng", "hin", "guj", "unknown"):
        subset = [p for p in pages if p["language"] == lang]
        conf = [p["ocr_confidence"] for p in subset if p["ocr_confidence"] is not None]
        languages[lang] = dict(pages=len(subset), drafts=sum(d["language"] == lang for d in drafts),
            ocr_pages=len(conf), mean_ocr_confidence=round(sum(conf)/len(conf), 2) if conf else None,
            low_confidence_pages=sum("LOW_OCR_CONFIDENCE" in p["issues"] for p in subset),
            unreadable_pages=sum("UNREADABLE_PAGE" in p["issues"] or p["extraction_method"] == "failed" for p in subset))
    report = dict(total_pages=len(pages), total_drafts=len(drafts), valid_provenance=valid,
                  invalid_provenance=len(drafts)-valid, duplicate_ids=duplicates, failed_files=len(failures),
                  failed_pages=sum(p["extraction_method"] == "failed" for p in pages),
                  provenance_pass_rate=round(100*valid/len(drafts), 2) if drafts else None,
                  language_report=languages, integrity_errors=errors, manual_review_status="Pending")
    (output / "quality_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    sheet = output / "review_sheet.csv"
    if not sheet.exists():
        from src.exporter import DRAFT_FIELDS
        with sheet.open("x", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=[*DRAFT_FIELDS, "extracted_text_provenance",
                "question_correct", "answer_correct", "ocr_correct", "usable_question", "manual_fix_required", "reviewer_notes"])
            writer.writeheader()
            writer.writerows({k: worksheet_cell(v) for k, v in r.items()} for r in reviews)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="input")
    parser.add_argument("--output", default="output/final_run_1")
    args = parser.parse_args()
    result = evaluate(args.output, args.input)
    print(json.dumps(result, indent=2))
    raise SystemExit(bool(result["integrity_errors"] or result["failed_files"] or result["failed_pages"]))
