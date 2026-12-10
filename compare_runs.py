import argparse
import json
import csv
import hashlib
from pathlib import Path


def read_json(path):

    with open(path, encoding="utf-8") as file:
        return json.load(file)


def read_csv(path):

    with open(
        path,
        encoding="utf-8-sig",
        newline=""
    ) as file:

        return list(csv.DictReader(file))


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():

    parser = argparse.ArgumentParser(
        description="EduOS Reproducibility Checker"
    )

    parser.add_argument(
        "--run1",
        default="output/run_1"
    )

    parser.add_argument(
        "--run2",
        default="output/run_2"
    )

    parser.add_argument("--report", default="output/reproducibility_report.json")
    args = parser.parse_args()

    run1 = Path(args.run1)
    run2 = Path(args.run2)

    pages1 = read_json(run1 / "pages.json")
    pages2 = read_json(run2 / "pages.json")

    drafts1 = read_csv(
        run1 / "draft_questions.csv"
    )

    drafts2 = read_csv(
        run2 / "draft_questions.csv"
    )

    issues1 = read_csv(run1 / "issues.csv")
    issues2 = read_csv(run2 / "issues.csv")

    summary1 = read_json(
        run1 / "run_summary.json"
    )

    summary2 = read_json(
        run2 / "run_summary.json"
    )

    settings1 = read_json(
        run1 / "run_settings.json"
    )

    settings2 = read_json(
        run2 / "run_settings.json"
    )

    ids1 = sorted(
        d["draft_id"] for d in drafts1
    )

    ids2 = sorted(
        d["draft_id"] for d in drafts2
    )

    checks = {
        "different_output_folders":
            run1.resolve() != run2.resolve(),

        "same_input_files":
            read_json(
                run1 / "input_manifest.json"
            ) == read_json(
                run2 / "input_manifest.json"
            ),

        "same_summary_except_runtime": (
            {k:v for k,v in summary1.items() if k != "runtime_seconds"} ==
            {k:v for k,v in summary2.items() if k != "runtime_seconds"}),
        "same_page_count":
            len(pages1) == len(pages2),

        "same_draft_count":
            len(drafts1) == len(drafts2),

        "same_draft_ids":
            ids1 == ids2,

        "same_page_records":
            pages1 == pages2,

        "same_draft_records":
            drafts1 == drafts2,

        "same_issue_records":
            issues1 == issues2,

        "same_language_counts":
            summary1["pages_by_language"]
            == summary2["pages_by_language"],

        "same_draft_language_counts":
            summary1["drafts_by_language"]
            == summary2["drafts_by_language"],

        "same_run_settings":
            {
                k: v for k, v in settings1.items()
                if k != "command"
            }
            ==
            {
                k: v for k, v in settings2.items()
                if k != "command"
            }
    }

    files = [
        "pages.json",
        "draft_questions.csv",
        "issues.csv",
        "input_manifest.json",
        "quality_report.json",
        "review_sheet.csv",
    ]

    file_comparison = {}

    for filename in files:

        hash1 = sha256(run1 / filename)
        hash2 = sha256(run2 / filename)

        file_comparison[filename] = {
            "run1_sha256": hash1,
            "run2_sha256": hash2,
            "identical": hash1 == hash2
        }

    passed = (
        all(checks.values())
        and all(
            item["identical"]
            for item in file_comparison.values()
        )
    )

    report = {
        "status": "PASS" if passed else "FAIL",
        "run1": str(run1),
        "run2": str(run2),
        "checks": checks,
        "file_comparison": file_comparison,
        "draft_count_run1": len(drafts1),
        "draft_count_run2": len(drafts2),
        "draft_ids_run1": ids1,
        "draft_ids_run2": ids2,
        "runtime_run1": summary1["runtime_seconds"],
        "runtime_run2": summary2["runtime_seconds"]
    }

    print("=" * 60)
    print("EDUOS REPRODUCIBILITY REPORT")
    print("=" * 60)

    for name, result in checks.items():

        print(
            name,
            ":",
            "PASS" if result else "FAIL"
        )

    print("\nFILE COMPARISON:")

    for filename, result in file_comparison.items():

        print(
            filename,
            ":",
            "IDENTICAL"
            if result["identical"]
            else "DIFFERENT"
        )

    print("\nRun 1 drafts:", len(drafts1))
    print("Run 2 drafts:", len(drafts2))

    print(
        "Run 1 runtime:",
        summary1["runtime_seconds"]
    )

    print(
        "Run 2 runtime:",
        summary2["runtime_seconds"]
    )

    print("\nFINAL RESULT:", report["status"])

    report_path = Path(args.report)

    report_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        report_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            ensure_ascii=False,
            indent=4
        )

    print("\nReport saved:", report_path)

    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
