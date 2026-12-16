import csv
import json
from collections import Counter
from pathlib import Path

from main import ISSUE_FIELDS
from src.exporter import export_drafts
from src.question_generator import generate_questions, detect_question_issues

GENERATED = {"MISSING_EXPLICIT_ANSWER", "AMBIGUOUS_EXPLICIT_ANSWER", "DIAGRAM_REQUIRED",
             "WORKED_EXPLANATION_REQUIRED", "DIAGRAM_REVIEW_REQUIRED", "WORKED_EXPLANATION_REVIEW",
             "OCR_SOURCE_REVIEW", "QUESTION_CONTEXT_REVIEW"}


def main(output_dir="output"):
    output = Path(output_dir)
    pages = json.loads((output / "pages.json").read_text(encoding="utf-8"))
    drafts = generate_questions(pages)
    export_drafts(drafts, output / "draft_questions.csv")
    generated = detect_question_issues(pages)
    for draft in drafts:
        for flag in draft["issues"].split("; "):
            if flag in GENERATED:
                generated.append({k: draft[k] for k in ISSUE_FIELDS[:-1]} | {"issue": flag})
    path = output / "issues.csv"
    issues = []
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as stream:
            issues = [r for r in csv.DictReader(stream) if r["issue"].split(":")[0] not in GENERATED]
    for row in issues + generated:
        row.setdefault("source_path", row["source_filename"])
    rows = sorted({tuple(str(row[k]) for k in ISSUE_FIELDS) for row in issues + generated})
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(ISSUE_FIELDS)
        writer.writerows(rows)
    summary = {
        "total_pages": len(pages), "total_drafts": len(drafts), "total_issues": len(rows),
        "pages_by_language": dict(Counter(p["language"] for p in pages)),
        "drafts_by_language": dict(Counter(d["language"] for d in drafts)),
        "draft_types": dict(Counter(d["question_type"] for d in drafts)),
        "issues_by_type": dict(Counter(r[-1].split(":")[0] for r in rows)),
        "question_issues": sum(r[-1].split(":")[0] in GENERATED for r in rows),
        "unreadable_pages": sum("UNREADABLE_PAGE" in p["issues"] or
                                p["extraction_method"] == "failed" for p in pages),
        "failed_files": sum(r[-1].startswith("FILE_FAILED:") for r in rows),
        "failed_pages": sum(p["extraction_method"] == "failed" for p in pages),
    }
    (output / "run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
