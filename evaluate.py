import json
import csv
from pathlib import Path
from collections import Counter

OUTPUT = Path("output/final_run_1")


def main():

    with open(
        OUTPUT / "pages.json",
        encoding="utf-8"
    ) as file:
        pages = json.load(file)

    with open(
        OUTPUT / "draft_questions.csv",
        encoding="utf-8-sig"
    ) as file:
        drafts = list(csv.DictReader(file))

    page_lookup = {
        (
            p["source_filename"],
            p["sha256"],
            str(p["page"])
        ): p
        for p in pages
    }

    valid_provenance = 0
    invalid_provenance = 0
    review_rows = []

    for draft in drafts:

        key = (
            draft["source_filename"],
            draft["sha256"],
            str(draft["page"])
        )

        source = page_lookup.get(key)

        valid = (
            source is not None
            and bool(draft["answer"].strip())
            and draft["answer"] in source["text"]
        )

        if valid:
            valid_provenance += 1
        else:
            invalid_provenance += 1

        review_rows.append({
            "draft_id": draft["draft_id"],
            "source_filename": draft["source_filename"],
            "page": draft["page"],
            "language": draft["language"],
            "question": draft["question"],
            "answer": draft["answer"],
            "extracted_text_provenance": (
                "PASS" if valid else "FAIL"
            ),
            "question_correct": "Pending",
            "answer_correct": "Pending",
            "ocr_correct": "Pending",
            "usable_question": "Pending",
            "manual_fix_required": "Pending",
            "reviewer_notes": ""
        })

    language_report = {}

    for lang in ["eng", "hin", "guj"]:

        lang_pages = [
            p for p in pages
            if p["language"] == lang
        ]

        lang_drafts = [
            d for d in drafts
            if d["language"] == lang
        ]

        confidence = [
            p["ocr_confidence"]
            for p in lang_pages
            if p.get("ocr_confidence") is not None
        ]

        language_report[lang] = {
            "pages": len(lang_pages),
            "drafts": len(lang_drafts),
            "ocr_pages": len(confidence),
            "mean_ocr_confidence": (
                round(
                    sum(confidence) / len(confidence),
                    2
                )
                if confidence else None
            ),
            "low_confidence_pages": sum(
                "LOW_OCR_CONFIDENCE"
                in p.get("issues", [])
                for p in lang_pages
            ),
            "unreadable_pages": sum(
                "UNREADABLE_PAGE"
                in p.get("issues", [])
                or p["extraction_method"] == "failed"
                for p in lang_pages
            )
        }

    report = {
        "total_pages": len(pages),
        "total_drafts": len(drafts),
        "valid_provenance": valid_provenance,
        "invalid_provenance": invalid_provenance,
        "provenance_pass_rate": (
            round(
                valid_provenance / len(drafts) * 100,
                2
            )
            if drafts else None
        ),
        "duplicate_ids": (
            len(drafts)
            - len({
                d["draft_id"]
                for d in drafts
            })
        ),
        "language_report": language_report,
        "unknown_language_pages": sum(
            p["language"] == "unknown"
            for p in pages
        ),
        "manual_review_status": "Pending"
    }

    with open(
        OUTPUT / "quality_report.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            ensure_ascii=False,
            indent=4
        )

    fields = [
        "draft_id",
        "source_filename",
        "page",
        "language",
        "question",
        "answer",
        "extracted_text_provenance",
        "question_correct",
        "answer_correct",
        "ocr_correct",
        "usable_question",
        "manual_fix_required",
        "reviewer_notes"
    ]

    with open(
        OUTPUT / "review_sheet.csv",
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fields
        )

        writer.writeheader()
        writer.writerows(review_rows)

    print("=" * 60)
    print("EDUOS QUALITY EVALUATION")
    print("=" * 60)

    print(json.dumps(
        report,
        ensure_ascii=False,
        indent=4
    ))

    print("\nGenerated:")
    print(OUTPUT / "quality_report.json")
    print(OUTPUT / "review_sheet.csv")


if __name__ == "__main__":
    main()
