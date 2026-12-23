# EduOS question bank | Rehaan
Python 3.12.16, standard library only. No pip packages. Run from the repository root with `cd question_bank`. The OCR pipeline remains independent. Keep full OCR files, API keys and new runs out of Git. The test fixture contains only the selected excerpt.
## Offline verification
```sh
python3 -m unittest -v
python3 bank.py --pages fixture.json --replay replay.json
```
The six ChatGPT-authored examples are a fixed replay, with no endpoint call or independent accuracy score. The fixture uses physical page 21. The bundled sample/ reports were produced with the larger EduOS_OCR_Audited.zip → eduos-ocr-rehaan/audit/runs/one/pages.json. Its language tags are unverified. 174 pages outside the selection are counted separately. The provisional board requires confirmation. An empty approved bank is intentional.

## Pilot
Copy selection.json to pilot.json. Confirm the board from source records. Add one mapping per topic or excerpt. first and last are inclusive physical page numbers. Optional start and end are literal inclusive anchors on each selected page. Use separate entries for different boundaries. medium is eng, hin or guj. Set confirmed to true only after verifying source, topic and syllabus. This changes IDs. Use unique filenames. Check issues.json and chunks.json before model use. To prepare without a model use --rounds 0 and a separate output folder. Check upstream issue logs for additional flags absent from pages.json.
Use a trusted Chat Completions compatible server with JSON object support. Replace placeholders and set LLM_KEY in the environment if required. Use only an approved endpoint for textbook content.
```sh
export LLM_URL=http://localhost:8000/v1/chat/completions
export LLM_MODEL=your-model-id
export JUDGE_MODEL=your-review-model-id
python3 bank.py --pages pages.json --selection pilot.json --rounds 0 --out run/preflight
python3 bank.py --pages pages.json --selection pilot.json --rounds 3 --target 750 --out run/pilot
```
Target caps raw drafts. At most seven requested per chunk per round. Use enough distinct topics and review coverage before increasing rounds. Repeat identical command to resume. Atomic per-request cache survives failed calls. Use one writer per output directory. Separate runs when changing provider. The report includes cached usage and elapsed processing time, not original billing. Model outputs may vary without cache.

## Review
Inspect generated_questions.json against the original PDF, checking source, calculations, distractors, diagrams, answers, language, syllabus and duplicates. A failed uniqueness check excludes the row unless a reviewer supplies distinct_reason. Other judge checks are advisory. Semantic comparison covers the current batch and up to 100 recent same-chapter questions. Review other overlaps manually. For reviews.json use question IDs as keys, for example
```json
{"ID":{"status":"approved","reviewer":"Reviewer name","note":"Describe checks and resolution of all flags"},"OTHER_ID":{"status":"rejected","duplicate_of":"ID","note":"Same concept and answer"}}
```
Rerun the pilot command with --reviews reviews.json. Approval requires confirmed metadata, no structural errors, reviewer and note. Reviewer decisions can override judge warnings. Only approved rows enter validated_question_bank.json.
```sh
python3 bank.py --out run/pilot --find subject=English "chapter=How I Taught My Grandmother to Read"
python3 bank.py --out run/pilot --find difficulty=easy marks=1 question_type=mcq
python3 bank.py --out run/pilot --find "topic=Financial literacy"
```
Tests use synthetic approvals for chapter, practice and paper filtering. Explicit Q/A parsing handles labelled single-line pairs. Review complex exercises, tables and cross-page passages manually before selection. The pipeline preserves internal line breaks and does not reconstruct layouts. No live endpoint, cross-language accuracy benchmark or 500–1,000 approval run has been completed.
