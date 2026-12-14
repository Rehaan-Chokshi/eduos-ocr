# EduOS multilingual OCR and question generation

EduOS reads educational PDFs and scanned images and produces **review drafts** from definitions, explicitly paired questions and answers, factual fill-in-the-blank prompts, and labelled Gujarati glossaries. English, Hindi and Gujarati are supported. The intended scope is Standards 9–12. The supplied corpus does not validate every grade, board or subject.

## Run locally on Python 3.12

Use a fresh virtual environment. The archive includes the three trained language packs under `tessdata/`. Keep that folder alongside `src/`. The pipeline itself makes no network requests.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`. Choose **one** dependency profile in a fresh environment.

| Profile | Installation | OCR engine |
|---|---|---|
| Linux CLI audit profile | `python -m pip install -r requirements-cli.txt` | Local `tesseract` executable on PATH. Tested with 5.5.0. |
| Original native-binding profile | `python -m pip install -r requirements.txt` | `tesserocr` linked to Tesseract. The uploaded Mac environment reported 5.5.4. Native wheels or platform build prerequisites are required. |

For an offline installation, use a matching local wheelhouse, for example `python -m pip install --no-index --find-links /path/to/wheels -r requirements-cli.txt`. The archive contains models and input documents. Installers for Python, Tesseract and platform wheels must be supplied separately. On macOS, Homebrew packages for Python 3.12, Tesseract and pkg-config are one setup option. A fresh macOS installation and Windows execution were outside the audit.

```bash
python -m pytest -v
python run.py --input input --output output/run_1
python run.py --input input --output output/run_2
python compare_runs.py --run1 output/run_1 --run2 output/run_2 --report output/reproducibility_report.json
```

Select a new or empty run folder separate from the input tree. The complete runner stages each run before publishing it. Exit 0 means the pipeline finished with no file or engine failures. Pages flagged as unreadable or low confidence can still appear. Exit 2 indicates a completed partial run with file/page failures. Argument, startup and integrity errors return a nonzero exit. The comparison returns 1 on differences.

```bash
python run.py --input demo_input --output output/demo
python evaluate.py --input input --output output/run_1
```

Evaluation reopens the inputs and rewrites the quality report. It preserves any existing reviewer worksheet. The full runner is the supported submission workflow. Standalone `main.py` and `generate.py` are intermediate developer stages with defaults of `input/` and `output/`. Do not run those stages against a reviewed output folder. `create_demo.py` writes the three HTML sources to `demo_source/`. The three ready-to-use PDFs are in `demo_input/`.

## Inputs and extraction

Place source files under `input/english`, `input/hindi` or `input/gujarati`. Folder names give a language hint. Readable sections in another language can retain their own script label. Detectors use script evidence and heuristics. They cannot distinguish every language using the same script. A relative source path is recorded for every file and page.

Supported formats are PDF, PNG, JPEG, BMP, TIFF and WebP. Multipage images retain one record per physical frame. Page numbers start at **1** at the beginning of the file, including covers. PDF page labels and printed textbook page numbers may differ.

The extractor first reads the PDF text layer. Empty, suspicious or legacy-encoded pages may be rendered at 300 DPI. Grayscale, autocontrast, transparency handling and Tesseract AUTO segmentation are applied to the image. Known Hindi/Gujarati OCR uses the respective pack plus English. An unknown hint uses all three. The CLI backend runs with one OpenMP thread, a 120-second subprocess timeout and local temporary files. The native backend has different timeout and confidence behavior. Each raster has a 30-million-pixel budget.

`LOW_OCR_CONFIDENCE` means a page score below 70. `OCR_NUMERIC_DISAGREEMENT` flags multi-digit groups found more often in the PDF layer than in OCR, comparing Unicode decimal values. Either layer may be wrong. This includes differences in headers, dates and footers. Neither signal measures OCR accuracy.

## Outputs

| File | Contents |
|---|---|
| `input_manifest.json` | Input-relative path, basename, size and SHA-256 of the bytes |
| `pages.json` | Physical page, source identity, extracted text, method, confidence and issues |
| `draft_questions.csv` | Source-bound ID, question, exact answer, offsets, provenance and pending review status |
| `issues.csv` | File, page and question issues with relative source paths |
| `run_settings.json` | Python, platform, runtime packages, backend, model hashes, code hashes and OCR settings |
| `run_summary.json` | Page, draft, failure and issue counts, missing draft languages and runtime |
| `quality_report.json` | File/page integrity, exact answer-span checks, repeated IDs and per-language counts |
| `review_sheet.csv` | Worksheet for comparison against the rendered physical page |
| Comparison report | Written by `compare_runs.py` to the requested report path |

Offsets are Python Unicode code-point indices into the saved page string. The start is inclusive and the end exclusive. Extract each answer with `page["text"][start:end]`. The answer includes the original internal whitespace, Unicode and line breaks. A PDF page may contain a defective text layer. OCR transcribes pixels and can change characters or digits. The reviewer must inspect the printed page before approving reuse.

Draft IDs are derived from relative path, file digest, physical page, question and answer. NFC and whitespace normalization apply only to ID comparison. Letter case is significant. Moving a source or changing its contents intentionally changes identity. The audit changed the ID format. Retain historical worksheets with their original run.

Question patterns are deliberately narrow. The parser accepts labelled Q&A and question-like numbered prompts with an explicit answer, including qualifying single-character/numeric answers. It flags missing or ambiguous answers, possible option lists, worked explanations and diagram prompts. It does not reconstruct answers from multiple pages or infer answer keys. The first answer paragraph is the supported unit. Separate paragraphs, columns, numbered answer lists, punctuation-rich definitions and mixed-language pages still need review.

Factual drafts use the `factual_cloze` question type. The generator blanks a short value from a complete source sentence, such as a duration, birthplace, or work title. The exact missing text remains in the answer column and points to the original page and character span. Numeric disagreement flags suppress factual prompts containing digits. Keep drafts pending until a reviewer checks the printed text and the question’s context.

Gujarati glossary drafts have question type `glossary`. Labelled sections must contain multiple separate term–meaning rows. The parser skips rows with ambiguous separators or visible OCR damage, and answers retain the exact source offsets.

The machine CSV preserves source text. When importing it into spreadsheet software, select **text** columns. The worksheet prefixes formula-like display values with an apostrophe. Use the machine CSV and page offsets for literal comparisons. Reviewer decisions are stored separately from extracted content.

## Verification

The audited project passed all 86 automated tests on macOS. The controlled demo generated eight drafts across English, Hindi and Gujarati.
