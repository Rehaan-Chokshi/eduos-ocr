import json
import csv
from pathlib import Path
from collections import Counter

from src.extractor import extract_pdf, extract_image

INPUT_DIR = Path("input")
OUTPUT_DIR = Path("output")

SUPPORTED_FORMATS = {
    ".pdf", ".png", ".jpg", ".jpeg",
    ".bmp", ".tif", ".tiff", ".webp"
}


def main(input_dir="input", output_dir="output"):

    global INPUT_DIR, OUTPUT_DIR

    INPUT_DIR = Path(input_dir)
    OUTPUT_DIR = Path(output_dir)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    all_pages = []
    failures = []

    files = sorted(
        p for p in INPUT_DIR.rglob("*")
        if p.is_file()
        and p.suffix.lower() in SUPPORTED_FORMATS
    )

    print(f"Found {len(files)} input files")

    for file_path in files:

        print(f"\nProcessing: {file_path.name}")

        try:
            if file_path.suffix.lower() == ".pdf":
                pages = extract_pdf(file_path)
            else:
                pages = extract_image(file_path)

            all_pages.extend(pages)

        except Exception as error:
            print(f"FAILED: {file_path.name} | {error}")

            failures.append({
                "source_filename": file_path.name,
                "page": "",
                "language": "unknown",
                "issue": f"FILE_FAILED: {error}"
            })

    with open(
        OUTPUT_DIR / "pages.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            all_pages,
            file,
            ensure_ascii=False,
            indent=4
        )

    with open(
        OUTPUT_DIR / "issues.csv",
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

        for page in all_pages:
            for issue in page["issues"]:
                writer.writerow({
                    "source_filename": page["source_filename"],
                    "page": page["page"],
                    "language": page["language"],
                    "issue": issue
                })

        writer.writerows(failures)

    languages = Counter(
        p["language"] for p in all_pages
    )

    methods = Counter(
        p["extraction_method"] for p in all_pages
    )

    print("\n" + "=" * 50)
    print("EXTRACTION AND OCR COMPLETE")
    print("=" * 50)

    print(f"Input files: {len(files)}")
    print(f"Total pages: {len(all_pages)}")

    print("\nLanguage distribution:")

    for lang in ["eng", "hin", "guj", "unknown"]:
        print(f"{lang}: {languages[lang]}")

    print("\nExtraction methods:")

    for method, count in methods.items():
        print(f"{method}: {count}")

    print(f"\nFailed files: {len(failures)}")

    print("\nOutput files:")
    print("output/pages.json")
    print("output/issues.csv")


if __name__ == "__main__":
    main()
