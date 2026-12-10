"""Run the offline pipeline into a fresh, independently verifiable folder."""
import argparse
import json
import platform
import sys
import tempfile
import time
from importlib.metadata import version
from pathlib import Path

import evaluate
import generate
import main as extractor
from src.extractor import calculate_sha256
from src import ocr


def create_manifest(root):
    return [{"filename": p.name, "relative_path": p.relative_to(root).as_posix(),
             "sha256": calculate_sha256(p), "size_bytes": p.stat().st_size}
            for p in extractor.source_files(root)]


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    if not root.is_dir() or root.is_relative_to(output) or output.is_relative_to(root):
        raise ValueError("Provide an input folder and a separate output folder")
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("Output already contains files. Choose a fresh folder.")
    manifest = create_manifest(root)
    if not manifest:
        raise ValueError("No supported input files found")
    start = time.perf_counter()
    languages = ["eng", "hin", "guj"]
    packs = [Path(ocr.TESSDATA) / f"{lang}.traineddata" for lang in languages]
    deps = ["pypdf", "pypdfium2", "Pillow", "fonttools"] + (["tesserocr"] if ocr.PyTessBaseAPI else [])
    code_root = Path(__file__).resolve().parent
    code = sorted([code_root / name for name in ("main.py", "run.py", "generate.py", "evaluate.py")]
                  + list((code_root / "src").glob("*.py")))
    settings = {
        "python_version": platform.python_version(), "platform": platform.platform(),
        "tesseract_version": ocr.engine_version(), "backend": ocr.OCR_METHOD,
        "ocr_dpi": ocr.OCR_DPI, "minimum_ocr_confidence": ocr.MIN_CONFIDENCE,
        "max_pixels": ocr.MAX_PIXELS, "ocr_page_segmentation": "AUTO",
        "languages": languages, "language_packs": {
            lang: {"filename": p.name, "sha256": calculate_sha256(p)} for lang, p in zip(languages, packs)},
        "dependencies": {d: version(d) for d in deps},
        "source_code_sha256": {p.relative_to(code_root).as_posix(): calculate_sha256(p) for p in code},
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
        work = Path(temporary) / "run"
        extractor.main(root, work)
        generate.main(work)
        write_json(work / "input_manifest.json", manifest)
        write_json(work / "run_settings.json", settings)
        report = evaluate.evaluate(work, root)
        if report["integrity_errors"]:
            raise ValueError(f"Integrity check failed: {report['integrity_errors']}")
        summary_path = work / "run_summary.json"
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        summary.update(input_files=len(manifest), runtime_seconds=round(time.perf_counter()-start, 2),
                       missing_draft_languages=[l for l in languages if l not in summary["drafts_by_language"]])
        write_json(summary_path, summary)
        if output.exists():
            output.rmdir()  # Only an empty destination can be replaced.
        work.rename(output)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="input")
    parser.add_argument("--output", default="output")
    args = parser.parse_args()
    try:
        summary = run(args.input, args.output)
    except (ValueError, OSError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if summary["failed_files"] or summary["failed_pages"]:
        sys.exit(2)


if __name__ == "__main__":
    main()
