import csv
from pathlib import Path


DRAFT_FIELDS = [
    "draft_id",
    "source_filename",
    "source_path",
    "sha256",
    "page",
    "language",
    "question",
    "answer",
    "answer_start",
    "answer_end",
    "question_type",
    "extraction_method",
    "ocr_confidence",
    "status",
    "reuse_status",
    "review_status",
    "issues"
]


def export_drafts(drafts, output_path):

    output_path = Path(output_path)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        output_path,
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=DRAFT_FIELDS
        )

        writer.writeheader()
        writer.writerows(drafts)
