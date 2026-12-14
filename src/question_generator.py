import hashlib
import json
import re

from src.preprocessor import normalize_for_comparison

DEFINITION_PATTERNS = {
    "eng": [
        r"^(?P<term>[a-zA-Z][a-zA-Z \-]{1,60}?)"
        r"\s+(?:is defined as|can be defined as|"
        r"refers to|is the process of|"
        r"is the process by which|"
        r"is the ability to|is the force|"
        r"is a type of|is a form of|"
        r"is a measure of)\s+.+$"
    ],

    "hin": [
        r"^(?P<term>[\u0900-\u097F ]{2,60}?)"
        r"\s+(?:का अर्थ है|की परिभाषा है|"
        r"वह प्रक्रिया है|वह क्षमता है).+$",

        r"^.+को\s+"
        r"(?P<term>[\u0900-\u097F ]{2,60}?)"
        r"\s+(?:कहते हैं|कहा जाता है)[।.]?$",

        r"^(?P<term>[\u0900-\u097F]{2,25})"
        r"\s*[—–:]\s*"
        r"(?:मात्रिक छंद|वर्णिक छंद|"
        r"एक प्रकार|एक प्रक्रिया|"
        r"एक अलंकार|एक संज्ञा).+$"
    ],

    "guj": [
        r"^[‘“'\"](?P<term>[\u0A80-\u0AFF -]{2,60})[’”'\"]"
        r"\s*,?\s*(?:રૂઢિપ્રયોગનો|શબ્દનો|કહેવતનો)\s+અર્થ\s+"
        r"[^.!?।]+?\s+(?:એવો થાય છે|થાય છે|એવો છે|છે)[.।]?$",

        r"^(?P<term>[\u0A80-\u0AFF ]{2,60}?)"
        r"\s+એટલે\s+(?P<meaning>.+)$",

        r"^.+ને\s+"
        r"(?P<term>[\u0A80-\u0AFF ]{2,60}?)"
        r"\s+(?:કહે છે|કહેવાય છે)[।.]?$",

        r"^(?P<term>[\u0A80-\u0AFF ]{2,60}?)"
        r"\s+એ\s+એક\s+.+છે[.]?$",

        r"^(?P<term>[\u0A80-\u0AFF ]{2,60}?)"
        r"\s+એ એવી પ્રક્રિયા છે.+$"
    ]
}


BLOCKED_TERMS = {
    "eng": {
        "it", "this", "that", "they", "he",
        "she", "we", "you", "no", "i",
        "these", "those", "there"
    },

    "hin": {
        "यह", "वह", "इस", "उस", "वे",
        "उनकी", "इसके", "गई थी", "था"
    },

    "guj": {
        "આ", "તે", "એ", "તેઓ",
        "તેને", "આને"
    }
}


def is_valid_term(term, language):

    term = normalize_for_comparison(term).casefold()
    words = term.split()

    if not words:
        return False

    if not 2 <= len(term) <= 60:
        return False

    if len(words) > 6:
        return False

    blocked = BLOCKED_TERMS.get(language, set())

    if term in blocked or words[0] in blocked:
        return False

    if language == "eng":

        if any(word in {
            "was", "were", "but", "his",
            "her", "had", "would", "could"
        } for word in words):
            return False

    return True


QUESTION_TEMPLATES = {
    "eng": "What is {term}?",
    "hin": "{term} क्या है?",
    "guj": "{term} એટલે શું?"
}


DIAGRAM_RE = re.compile(
    r"\bdiagram\b|\bdraw\b|\bfigure\b|"
    r"चित्र|आकृति|आरेख|"
    r"આકૃતિ|ચિત્ર|આલેખ",
    re.IGNORECASE
)

WORKED_RE = re.compile(
    r"\bcalculate\b|\bsolve\b|\bprove\b|"
    r"गणना|सिद्ध कीजिए|हल कीजिए|"
    r"ગણતરી|સાબિત કરો|ઉકેલો",
    re.IGNORECASE
)


# All reported character offsets are Python string indices into the unmodified page text.
Q_LABEL = r"(?:Q(?:uestion)?|प्रश्न|सवाल|પ્રશ્ન)"
A_LABEL = r"(?:Ans(?:wer)?|A|उत्तर|जवाब|ઉત્તર|જવાબ)"


def marker(label):
    return re.compile(rf"^[ \t]*{label}(?:[.]?[ \t]*(?P<number>\d{{1,4}}))?[ \t]*"
                      r"[.:)\-][ \t]*(?P<content>[^\r\n]*)", re.I | re.M)


QUESTION = marker(Q_LABEL)
ANSWER = marker(A_LABEL)
NUMBERED = re.compile(r"^[ \t]*(?P<number>\d{1,3})[.)](?!\d)[ \t]*(?P<content>[^\r\n]+)", re.M)
OPTION = re.compile(r"(?:^|\s)[(]?[B-D][.)][ \t]*\S", re.I | re.M)
INSTRUCTION = re.compile(r"\?|\b(?:explain|define|describe|calculate|draw|illustrate|solve|prove|"
                         r"identify|list|state|write|compare|name)\b|लिखिए|बताइए|समझाइए|कीजिए|"
                         r"चित्र|आकृति|बनाइए|आरेख|લખો|જણાવો|સમજાવો|વર્ણવો|ઓળખાવો|દોરો|આકૃતિ", re.I)
PARAGRAPH = re.compile(r"(?:\r\n|\r(?!\n)|(?<!\r)\n)[ \t]*(?:\r\n|\r|\n)")


def generate_id(page, question, answer):
    fields = [page.get("source_path", page["source_filename"]), page["sha256"], page["page"],
              normalize_for_comparison(question), normalize_for_comparison(answer)]
    data = json.dumps(fields, ensure_ascii=False, separators=(",", ":")).encode()
    return "Q-" + hashlib.sha256(data).hexdigest()[:32]


def draft(page, question, start, end, kind):
    answer = page["text"][start:end]
    flags = list(page.get("issues", []))
    relevant = question if kind == "explicit_qa" else answer
    if DIAGRAM_RE.search(relevant):
        flags.append("DIAGRAM_REVIEW_REQUIRED")
    if WORKED_RE.search(relevant):
        flags.append("WORKED_EXPLANATION_REVIEW")
    if page["extraction_method"] in {"tesserocr", "tesseract-cli"}:
        flags.append("OCR_SOURCE_REVIEW")
    return {k: page[k] for k in ("source_filename", "sha256", "page", "language", "extraction_method")} | {
        "source_path": page.get("source_path", page["source_filename"]),
        "draft_id": generate_id(page, question, answer), "question": question, "answer": answer,
        "answer_start": start, "answer_end": end, "question_type": kind,
        "ocr_confidence": page.get("ocr_confidence"), "status": "Draft", "reuse_status": "Unknown",
        "review_status": "Pending", "issues": "; ".join(flags)}


def question_blocks(text):
    scan = re.sub(r"\r(?!\n)", "\n", text)  # Length-preserving view for line anchors.
    markers = sorted([*QUESTION.finditer(scan), *NUMBERED.finditer(scan)], key=lambda m: m.start())
    for i, match in enumerate(markers):
        end = markers[i + 1].start() if i + 1 < len(markers) else len(text)
        if match.re is NUMBERED and not INSTRUCTION.search(match["content"]):
            continue
        answers = list(ANSWER.finditer(scan, match.end(), end))
        question_end = answers[0].start() if answers else end
        question = PARAGRAPH.split(text[match.start("content"):question_end], 1)[0].strip()
        if not question:
            continue
        problem = "MISSING_EXPLICIT_ANSWER"
        span = None
        if answers:
            label = answers[0]
            raw = text[label.start("content"):end]
            content = PARAGRAPH.split(raw, 1)[0]
            value = content.strip()
            different_number = (label["number"] and match["number"] and
                                int(label["number"]) != int(match["number"]))
            gap = text[match.end():label.start()]
            separated = (bool(gap.strip()) and
                         (match["content"].rstrip().endswith("?") or bool(PARAGRAPH.search(gap))))
            choice_label = re.match(r"^[ \t]*A[.)]", label.group(), re.I)
            next_is_list = (i + 1 < len(markers) and markers[i + 1].re is NUMBERED
                            and not INSTRUCTION.search(markers[i + 1]["content"]))
            if (len(answers) != 1 or different_number or separated or
                    (choice_label and (match.re is NUMBERED or OPTION.search(raw))) or next_is_list
                    or (value and len(value) > 1500)):
                problem = "AMBIGUOUS_EXPLICIT_ANSWER"
            elif value and any(c.isalnum() for c in value):
                start = label.start("content") + len(content) - len(content.lstrip())
                span = (start, start + len(value))
        yield question, span, problem


def is_gujarati_consequence(term, meaning):
    subject = term.split()
    predicate = meaning.rstrip(".।").split()
    clause_endings = {
        "છું", "છે", "છો", "છી", "છીએ", "હતો", "હતી", "હતું", "હતા", "રહે",
        "દો", "માંડી", "પાકે", "સહી", "આવ્યા", "લીધો", "જુઓ", "આવતો", "દેખાય", "ધાવે",
    }
    return (
        "તો" in subject
        or subject[-1] in clause_endings
        or subject[-1].endswith(("શે", "શો", "ીએ"))
        or not predicate
        or predicate[0] == "કે"
    )


def extract_definitions(page):
    text = page["text"]
    language = page["language"]
    # A labelled question, answer or option never supplies a standalone glossary term.
    for para in re.finditer(r"[^\r\n]+(?:(?:\r\n|\n|\r)(?![ \t]*(?:\r|\n))[^\r\n]+)*", text):
        for sentence in re.finditer(r".+?(?:[!?।]|(?<!\d)\.(?=\s|$)|\.(?!\d)(?=\s|$)|\Z)",
                                    para.group(), re.S):
            segment = sentence.group()
            if segment.rstrip().endswith("?"):
                continue
            candidates = []
            for line in re.compile(r"(?m)^[ \t]*(?=\S)").finditer(segment, max(0, len(segment.rstrip()) - 600)):
                candidate = segment[line.end():].rstrip()
                if not 12 <= len(candidate) <= 600:
                    continue
                pos = para.start() + sentence.start() + line.end()
                line_start = max(text.rfind("\n", 0, pos), text.rfind("\r", 0, pos)) + 1
                if any(rule.match(text, line_start) for rule in (QUESTION, ANSWER)):
                    continue
                normal = " ".join(candidate.split())
                for pattern in DEFINITION_PATTERNS.get(language, ()):
                    m = re.fullmatch(pattern, normal, re.I)
                    if m and is_valid_term(m["term"], language):
                        if m["term"].casefold().split()[0] in {"what", "which", "who", "why", "how"}:
                            continue
                        meaning = m.groupdict().get("meaning")
                        if meaning and is_gujarati_consequence(m["term"], meaning):
                            continue
                        candidates.append((m["term"], line.end(), candidate))
            if candidates:
                # Keep wrapped terms intact. Skip clearly distinct all-caps headings.
                term, offset, answer = candidates[0]
                for alternate in candidates[1:]:
                    if alternate[0][0].isupper() or answer.splitlines()[0].isupper():
                        term, offset, answer = alternate
                start = para.start() + sentence.start() + offset
                yield draft(page, QUESTION_TEMPLATES[language].format(term=term),
                            start, start + len(answer), "definition")


def usable(page):
    return (page["language"] in QUESTION_TEMPLATES and page["extraction_method"] != "failed"
            and "UNREADABLE_PAGE" not in page.get("issues", ()))


def generate_questions(pages):
    drafts = {}
    for page in pages:
        if not usable(page):
            continue
        candidates = list(extract_definitions(page))
        for question, span, _ in question_blocks(page["text"]):
            if span:
                candidates.append(draft(page, question, *span, "explicit_qa"))
        for row in candidates:
            key = row["draft_id"]
            if key not in drafts or (row["answer_start"], row["answer"]) < (
                    drafts[key]["answer_start"], drafts[key]["answer"]):
                drafts[key] = row
    return sorted(drafts.values(), key=lambda r: (r["source_path"], r["page"], r["draft_id"]))


def detect_question_issues(pages):
    issues = []
    for page in pages:
        if not usable(page):
            continue
        for question, span, problem in question_blocks(page["text"]):
            flags = [] if span else [problem]
            if DIAGRAM_RE.search(question):
                flags.append("DIAGRAM_REQUIRED")
            if WORKED_RE.search(question):
                flags.append("WORKED_EXPLANATION_REQUIRED")
            for flag in flags:
                issues.append({k: page[k] for k in ("source_filename", "page", "language")} | {
                    "source_path": page.get("source_path", page["source_filename"]),
                    "issue": f"{flag}: {question}"})
    return issues
