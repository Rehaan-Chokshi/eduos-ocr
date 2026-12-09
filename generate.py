import json
import csv
from collections import Counter
from pathlib import Path

from src.question_generator import (
    generate_questions,
    detect_question_issues
)

from src.exporter import export_drafts


def main(output_dir="output"):

    output = Path(output_dir)

    with open(
        output / "pages.json",
        encoding="utf-8"
    ) as file:

        pages = json.load(file)

    drafts = generate_questions(pages)

    export_drafts(
        drafts,
        output / "draft_questions.csv"
    )

    question_issues = detect_question_issues(pages)

    for draft in drafts:

        for issue in draft["issues"].split(";"):

            issue = issue.strip()

            if issue in {
                "DIAGRAM_REVIEW_REQUIRED",
                "WORKED_EXPLANATION_REVIEW"
            }:

                question_issues.append({
                    "source_filename": draft["source_filename"],
                    "page": draft["page"],
                    "language": draft["language"],
                    "issue": issue
                })

    issue_path = output / "issues.csv"

    existing_issues = []

    if issue_path.exists():

        with open(
            issue_path,
            encoding="utf-8-sig"
        ) as file:

            existing_issues = list(
                csv.DictReader(file)
            )

    generated_prefixes = (
        "MISSING_EXPLICIT_ANSWER",
        "DIAGRAM_REQUIRED",
        "WORKED_EXPLANATION_REQUIRED",
        "DIAGRAM_REVIEW_REQUIRED",
        "WORKED_EXPLANATION_REVIEW"
    )

    existing_issues = [
        issue for issue in existing_issues
        if not issue["issue"].startswith(
            generated_prefixes
        )
    ]

    combined = existing_issues + question_issues

    unique_issues = {}

    for issue in combined:

        key = (
            issue["source_filename"],
            str(issue["page"]),
            issue["language"],
            issue["issue"]
        )

        unique_issues[key] = {
            "source_filename": key[0],
            "page": key[1],
            "language": key[2],
            "issue": key[3]
        }

    all_issues = [
        unique_issues[key]
        for key in sorted(unique_issues)
    ]

    with open(
        issue_path,
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "source_filename",
                "page",
                "language",
                "issue"
            ]
        )

        writer.writeheader()
        writer.writerows(all_issues)

    page_counts = Counter(
        p["language"] for p in pages
    )

    draft_counts = Counter(
        d["language"] for d in drafts
    )

    summary = {
        "total_pages": len(pages),
        "total_drafts": len(drafts),
        "pages_by_language": dict(page_counts),
        "drafts_by_language": dict(draft_counts),
        "draft_types": dict(
            Counter(
                d["question_type"]
                for d in drafts
            )
        ),
        "total_issues": len(all_issues),
        "unreadable_pages": sum(
            "UNREADABLE_PAGE" in p.get("issues", [])
            or p["extraction_method"] == "failed"
            for p in pages
        ),
        "question_issues": len(question_issues),
        "issues_by_type": dict(
            Counter(
                i["issue"].split(":")[0]
                for i in all_issues
            )
        )
    }

    with open(
        output / "run_summary.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            summary,
            file,
            ensure_ascii=False,
            indent=4
        )

    print("\n" + "=" * 50)
    print("QUESTION GENERATION V2 COMPLETE")
    print("=" * 50)

    print(json.dumps(
        summary,
        ensure_ascii=False,
        indent=4
    ))

    print("\nSAMPLE QUESTIONS:")

    for draft in drafts[:15]:

        print("\nLanguage:", draft["language"])
        print("Q:", draft["question"])
        print("A:", draft["answer"])
        print("Source:", draft["source_filename"])
        print("Page:", draft["page"])

    print("\nOutput files:")
    print("output/pages.json")
    print("output/draft_questions.csv")
    print("output/issues.csv")
    print("output/run_summary.json")


if __name__ == "__main__":
    main()
