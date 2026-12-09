import argparse
import json
import hashlib
import sys
import time
import platform
import shlex
from pathlib import Path
from importlib.metadata import version

import main as extractor
import generate as generator

from src.ocr import OCR_DPI, MIN_CONFIDENCE
from tesserocr import tesseract_version


def sha256(path):

    hasher = hashlib.sha256()

    with open(path, "rb") as file:

        for block in iter(
            lambda: file.read(65536), b""
        ):
            hasher.update(block)

    return hasher.hexdigest()


def create_manifest(input_dir):

    files = []

    for path in sorted(input_dir.rglob("*")):

        if not path.is_file():
            continue

        if path.suffix.lower() not in extractor.SUPPORTED_FORMATS:
            continue

        files.append({
            "filename": path.name,
            "relative_path": str(
                path.relative_to(input_dir)
            ),
            "sha256": sha256(path),
            "size_bytes": path.stat().st_size
        })

    return files


def main():

    parser = argparse.ArgumentParser(
        description="EduOS Multilingual OCR and Question Generator"
    )

    parser.add_argument(
        "--input",
        default="input"
    )

    parser.add_argument(
        "--output",
        default="output"
    )

    args = parser.parse_args()

    input_dir = Path(args.input).resolve()
    output_dir = Path(args.output).resolve()

    if not input_dir.is_dir():

        parser.error(
            f"Input directory not found: {input_dir}"
        )

    if (
        output_dir == input_dir
        or input_dir in output_dir.parents
        or output_dir in input_dir.parents
    ):
        parser.error(
            "Input and output directories must be separate."
        )

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    start = time.perf_counter()

    manifest = create_manifest(input_dir)

    if not manifest:
        parser.error("No supported input files found.")

    print("=" * 60)
    print("EDUOS OCR AND QUESTION GENERATION")
    print("=" * 60)

    print("Input:", input_dir)
    print("Output:", output_dir)
    print("Files:", len(manifest))

    # STEP 1: PDF extraction and OCR

    extractor.main(
        input_dir=input_dir,
        output_dir=output_dir
    )

    # STEP 2: Question generation

    generator.main(
        output_dir=output_dir
    )

    # STEP 3: Save input manifest

    with open(
        output_dir / "input_manifest.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            manifest,
            file,
            ensure_ascii=False,
            indent=4
        )

    # STEP 4: Record run settings

    settings = {
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "tesseract_version": str(tesseract_version()),
        "ocr_dpi": OCR_DPI,
        "minimum_ocr_confidence": MIN_CONFIDENCE,
        "ocr_page_segmentation": "AUTO",
        "languages": ["eng", "hin", "guj"],
        "language_packs": {},
        "dependencies": {},
        "command": shlex.join(
            [sys.executable] + sys.argv
        )
    }

    for lang in ["eng", "hin", "guj"]:

        path = Path("tessdata") / f"{lang}.traineddata"

        settings["language_packs"][lang] = {
            "filename": path.name,
            "sha256": sha256(path)
        }

    for package in [
        "pypdf",
        "pypdfium2",
        "Pillow",
        "tesserocr",
        "pytest",
        "fonttools"
    ]:

        settings["dependencies"][package] = version(
            package
        )

    with open(
        output_dir / "run_settings.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            settings,
            file,
            ensure_ascii=False,
            indent=4
        )

    # STEP 5: Update run summary

    summary_path = output_dir / "run_summary.json"

    with open(
        summary_path,
        encoding="utf-8"
    ) as file:

        summary = json.load(file)

    summary["input_files"] = len(manifest)

    summary["runtime_seconds"] = round(
        time.perf_counter() - start,
        2
    )

    summary["missing_draft_languages"] = [
        lang for lang in ["eng", "hin", "guj"]
        if summary["drafts_by_language"].get(lang, 0) == 0
    ]

    with open(
        summary_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            summary,
            file,
            ensure_ascii=False,
            indent=4
        )

    print("\n" + "=" * 60)
    print("EDUOS PIPELINE COMPLETE")
    print("=" * 60)

    print("Total files:", len(manifest))
    print("Total pages:", summary["total_pages"])
    print("Total drafts:", summary["total_drafts"])
    print("Total issues:", summary["total_issues"])
    print("Runtime:", summary["runtime_seconds"], "seconds")

    print("\nAll output files:")

    for path in sorted(output_dir.iterdir()):

        print("-", path.name)


if __name__ == "__main__":
    main()
