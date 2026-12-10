"""Extract PDF pages and image frames in a stable input-relative order."""
import csv
import json
from pathlib import Path

from src.extractor import extract_pdf, extract_image

SUPPORTED_FORMATS = {".pdf", ".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}
ISSUE_FIELDS = ["source_filename", "source_path", "page", "language", "issue"]


def source_files(root):
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix.lower() in SUPPORTED_FORMATS:
            if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
                raise ValueError(f"Linked input is unsupported: {path.relative_to(root)}")
            yield path


def main(input_dir="input", output_dir="output"):
    root, output = Path(input_dir), Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    all_pages, issues = [], []
    for path in source_files(root):
        relative = path.relative_to(root).as_posix()
        try:
            pages = extract_pdf(path) if path.suffix.lower() == ".pdf" else extract_image(path)
        except Exception as error:
            issues.append(dict(source_filename=path.name, source_path=relative, page="",
                               language="unknown", issue=f"FILE_FAILED: {error}"))
            continue
        for page in pages:
            page["source_path"] = relative
            for flag in page["issues"]:
                issues.append({k: page[k] for k in ISSUE_FIELDS[:-1]} | {"issue": flag})
        all_pages.extend(pages)
    with (output / "pages.json").open("w", encoding="utf-8") as stream:
        json.dump(all_pages, stream, ensure_ascii=False, indent=2)
    with (output / "issues.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=ISSUE_FIELDS)
        writer.writeheader()
        writer.writerows(issues)


if __name__ == "__main__":
    main()
