import re
import hashlib

from src.preprocessor import (
    normalize_for_comparison,
    valid_answer
)


DEFINITION_PATTERNS = {
    "eng": [
        r"^(?P<term>[A-Z][a-zA-Z \-]{1,60}?)\s+"
        r"(?:is defined as|is the process of|"
        r"is the process by which|is the ability to|"
        r"is a type of|refers to|is the force)"
        r"\b.+$"
    ],

    "hin": [
        r"^(?P<term>[\u0900-\u097F ]{2,60}?)\s+"
        r"(?:का अर्थ है|की परिभाषा है|"
        r"वह प्रक्रिया है|वह क्षमता है).+$",

        r"^.+?(?:को|उसे)\s+"
        r"(?P<term>[\u0900-\u097F ]{2,60}?)"
        r"\s+कहते हैं[।.]?$"
    ],

    "guj": [
        r"^(?P<term>[\u0A80-\u0AFF ]{2,60}?)"
        r"\s+એટલે\s+.+$",

        r"^.+?ને\s+"
        r"(?P<term>[\u0A80-\u0AFF ]{2,60}?)"
        r"\s+કહે છે[।.]?$"
    ]
}


QUESTION_TEMPLATES = {
    "eng": "What is {term}?",
    "hin": "{term} क्या है?",
    "guj": "{term} એટલે શું?"
}


QUESTION_MARKER = (
    r"(?:Q(?:uestion)?\.?|प्रश्न|सवाल|પ્રશ્ન)"
)

ANSWER_MARKER = (
    r"(?:Ans(?:wer)?\.?|A\.?|उत्तर|जवाब|ઉત્તર|જવાબ)"
)


QA_PATTERN = re.compile(
    rf"^[ \t]*{QUESTION_MARKER}"
    rf"[ \t]*(?:[0-9०-९૦-૯]+)?"
    rf"[ \t]*[:.)-]?[ \t]*"
    rf"(?P<question>[^\n]+)\n"
    rf"[ \t]*{ANSWER_MARKER}"
    rf"[ \t]*[:.)-]?[ \t]*"
    rf"(?P<answer>[^\n]+)",
    re.MULTILINE | re.IGNORECASE
)


def generate_id(page, question, answer):

    value = "|".join([
        page["source_filename"],
        page["sha256"],
        str(page["page"]),
        normalize_for_comparison(question),
        normalize_for_comparison(answer)
    ])

    return "Q-" + hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()[:20]


def create_draft(page, question, answer, question_type):

    return {
        "draft_id": generate_id(
            page, question, answer
        ),

        "source_filename": page["source_filename"],
        "sha256": page["sha256"],
        "page": page["page"],
        "language": page["language"],
        "question": question.strip(),
        "answer": answer,
        "question_type": question_type,
        "extraction_method": page["extraction_method"],
        "ocr_confidence": page.get("ocr_confidence"),
        "status": "Draft",
        "reuse_status": "Unknown",
        "review_status": "Pending",
        "issues": "; ".join(page.get("issues", []))
    }


def extract_definitions(page):

    language = page["language"]
    text = page["text"]

    drafts = []

    if language not in DEFINITION_PATTERNS:
        return drafts

    sentences = re.finditer(
        r"[^.!?।]+(?:[.!?।]|$)",
        text
    )

    for sentence_match in sentences:

        original = sentence_match.group().strip()

        if not 15 <= len(original) <= 600:
            continue

        if not valid_answer(original):
            continue

        for pattern in DEFINITION_PATTERNS[language]:

            match = re.match(
                pattern,
                re.sub(r"\s+", " ", original),
                re.IGNORECASE
            )

            if not match:
                continue

            term = match.group("term").strip()

            question = QUESTION_TEMPLATES[
                language
            ].format(term=term)

            drafts.append(
                create_draft(
                    page,
                    question,
                    original,
                    "definition"
                )
            )

            break

    return drafts


def extract_qa_pairs(page):

    drafts = []

    for match in QA_PATTERN.finditer(page["text"]):

        question = match.group("question").strip()
        answer = match.group("answer").strip()

        if not valid_answer(answer):
            continue

        drafts.append(
            create_draft(
                page,
                question,
                answer,
                "explicit_qa"
            )
        )

    return drafts


def generate_questions(pages):

    drafts = []
    seen = set()

    for page in pages:

        if page["language"] not in ["eng", "hin", "guj"]:
            continue

        if page["extraction_method"] == "failed":
            continue

        if "UNREADABLE_PAGE" in page.get("issues", []):
            continue

        candidates = (
            extract_definitions(page)
            + extract_qa_pairs(page)
        )

        for draft in candidates:

            key = draft["draft_id"]

            if key in seen:
                continue

            seen.add(key)
            drafts.append(draft)

    return sorted(
        drafts,
        key=lambda d: (
            d["source_filename"],
            d["page"],
            d["draft_id"]
        )
    )
# ==========================================
# VERSION 2: ADVANCED QUESTION GENERATION
# ==========================================


EXTRA_DEFINITION_PATTERNS = {
    "eng": [
        r"^.+?\s+is called\s+"
        r"(?P<term>[a-zA-Z][a-zA-Z \-]{1,60})[.]?$",

        r"^.+?\s+is known as\s+"
        r"(?P<term>[a-zA-Z][a-zA-Z \-]{1,60})[.]?$",

        r"^(?P<term>[a-zA-Z][a-zA-Z \-]{1,60})"
        r"\s+(?:means|can be defined as)\s+.+$"
    ],

    "hin": [
        r"^.+?\s+को\s+"
        r"(?P<term>[\u0900-\u097F ]{2,60})"
        r"\s+कहा जाता है[।.]?$",

        r"^(?P<term>[\u0900-\u097F ]{2,60})"
        r"\s*[—–:]\s*.+$"
    ],

    "guj": [
        r"^.+?ને\s+"
        r"(?P<term>[\u0A80-\u0AFF ]{2,60})"
        r"\s+કહેવાય છે[।.]?$",

        r"^(?P<term>[\u0A80-\u0AFF ]{2,60})"
        r"\s+એ\s+એક\s+.+છે[.]?$",

        r"^(?P<term>[\u0A80-\u0AFF ]{2,60})"
        r"\s+નો અર્થ\s+.+$"
    ]
}


for language, patterns in EXTRA_DEFINITION_PATTERNS.items():
    DEFINITION_PATTERNS[language].extend(patterns)


STRICT_Q = (
    r"(?:Q(?:uestion)?|प्रश्न|सवाल|પ્રશ્ન)"
)

STRICT_A = (
    r"(?:Ans(?:wer)?|A|उत्तर|जवाब|ઉત્તર|જવાબ)"
)

QUESTION_RE = re.compile(
    rf"^[ \t]*{STRICT_Q}"
    rf"(?:[ \t]*[0-9०-९૦-૯]+)?"
    rf"[ \t]*[.:)\-][ \t]*(?P<content>.+)$",
    re.MULTILINE | re.IGNORECASE
)

ANSWER_RE = re.compile(
    rf"^[ \t]*{STRICT_A}"
    rf"(?:[ \t]*[0-9०-९૦-૯]+)?"
    rf"[ \t]*[.:)\-][ \t]*(?P<content>.*)$",
    re.MULTILINE | re.IGNORECASE
)

NUMBERED_QUESTION_RE = re.compile(
    r"^[ \t]*(?:[0-9०-९૦-૯]{1,3})[.)]"
    r"[ \t]*(?P<content>.+)",
    re.MULTILINE
)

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


def extract_definitions(page):

    language = page["language"]
    text = page["text"]
    drafts = []

    if language not in DEFINITION_PATTERNS:
        return drafts

    sentences = re.finditer(
        r"[^.!?।]+(?:[.!?।]|$)",
        text
    )

    for sentence_match in sentences:

        sentence = sentence_match.group().strip()

        lines = sentence.splitlines()

        # Try the complete sentence and suffixes.
        # This helps remove preceding headings.
        candidates = [
            "\n".join(lines[i:]).strip()
            for i in range(min(len(lines), 5))
        ]

        matches = []

        for original in candidates:

            if not 15 <= len(original) <= 600:
                continue

            normalized = re.sub(
                r"\s+", " ", original
            )

            for pattern in DEFINITION_PATTERNS[language]:

                match = re.fullmatch(
                    pattern,
                    normalized,
                    re.IGNORECASE
                )

                if not match:
                    continue

                term = match.group("term").strip()

                if len(term.split()) > 7:
                    continue

                if re.match(
                    r"^(this|that|it|he|she|they|"
                    r"यह|वह|આ|તે)\s",
                    term,
                    re.IGNORECASE
                ):
                    continue

                if not valid_answer(original):
                    continue

                matches.append((term, original))

        if not matches:
            continue

        # Prefer the shortest valid term to reduce
        # accidental section-heading inclusion.
        term, answer = min(
            matches,
            key=lambda item: len(item[0])
        )

        question = QUESTION_TEMPLATES[
            language
        ].format(term=term)

        draft = create_draft(
            page,
            question,
            answer,
            "definition"
        )

        if DIAGRAM_RE.search(answer):
            draft["issues"] += "; DIAGRAM_REVIEW_REQUIRED"

        if WORKED_RE.search(answer):
            draft["issues"] += "; WORKED_EXPLANATION_REVIEW"

        drafts.append(draft)

    return drafts


def extract_qa_pairs(page):

    text = page["text"]
    drafts = []

    questions = list(QUESTION_RE.finditer(text))

    for i, match in enumerate(questions):

        end = (
            questions[i + 1].start()
            if i + 1 < len(questions)
            else len(text)
        )

        block = text[match.start():end]

        answer_match = ANSWER_RE.search(block)

        if not answer_match:
            continue

        question_block = block[:answer_match.start()]

        question_start = (
            match.start("content") - match.start()
        )

        question = question_block[
            question_start:
        ].strip()

        answer = block[
            answer_match.start("content"):
        ].strip()

        # Stop at a blank paragraph or another
        # numbered question.
        answer = re.split(
            r"\n[ \t]*\n|"
            r"\n[ \t]*[0-9०-९૦-૯]+[.)][ \t]*",
            answer,
            maxsplit=1
        )[0].strip()

        if not valid_answer(answer):
            continue

        if len(answer) > 1500:
            continue

        draft = create_draft(
            page,
            question,
            answer,
            "explicit_qa"
        )

        if DIAGRAM_RE.search(question):
            draft["issues"] += "; DIAGRAM_REVIEW_REQUIRED"

        if WORKED_RE.search(question):
            draft["issues"] += "; WORKED_EXPLANATION_REVIEW"

        drafts.append(draft)

    return drafts


def detect_question_issues(pages):

    issues = []

    instruction_pattern = re.compile(
        r"\?|"
        r"\b(?:explain|define|describe|calculate|"
        r"draw|diagram|illustrate|solve|prove|"
        r"identify|list|state|write|compare)\b|"
        r"लिखिए|बताइए|समझाइए|कीजिए|"
        r"चित्र|आकृति|बनाइए|आरेख|"
        r"લખો|જણાવો|સમજાવો|વર્ણવો|ઓળખાવો|"
        r"દોરો|આકૃતિ|ચિત્ર|આલેખ",
        re.IGNORECASE
    )

    for page in pages:

        text = page["text"]

        if not text.strip():
            continue

        matches = sorted(
            list(QUESTION_RE.finditer(text))
            + list(NUMBERED_QUESTION_RE.finditer(text)),
            key=lambda m: m.start()
        )

        for i, match in enumerate(matches):

            question = match.group("content").strip()

            if not instruction_pattern.search(question):
                continue

            end = (
                matches[i + 1].start()
                if i + 1 < len(matches)
                else len(text)
            )

            block = text[match.start():end]

            flags = []

            if not ANSWER_RE.search(block):
                flags.append("MISSING_EXPLICIT_ANSWER")

            if DIAGRAM_RE.search(question):
                flags.append("DIAGRAM_REQUIRED")

            if WORKED_RE.search(question):
                flags.append("WORKED_EXPLANATION_REQUIRED")

            for flag in flags:

                issues.append({
                    "source_filename": page["source_filename"],
                    "page": page["page"],
                    "language": page["language"],
                    "issue": f"{flag}: {question}"
                })

    return issues
# ==========================================
# VERSION 3: HIGH-PRECISION DEFINITIONS
# ==========================================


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

        r"^.+?को\s+"
        r"(?P<term>[\u0900-\u097F ]{2,60}?)"
        r"\s+(?:कहते हैं|कहा जाता है)[।.]?$",

        r"^(?P<term>[\u0900-\u097F]{2,25})"
        r"\s*[—–:]\s*"
        r"(?:मात्रिक छंद|वर्णिक छंद|"
        r"एक प्रकार|एक प्रक्रिया|"
        r"एक अलंकार|एक संज्ञा).+$"
    ],

    "guj": [
        r"^(?P<term>[\u0A80-\u0AFF ]{2,60}?)"
        r"\s+એટલે\s+.+$",

        r"^.+?ને\s+"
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

    term = normalize_for_comparison(term)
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


def extract_definitions(page):

    language = page["language"]
    text = page["text"]
    drafts = []

    if language not in DEFINITION_PATTERNS:
        return drafts

    sentences = re.finditer(
        r"[^.!?।]+(?:[.!?।]|$)",
        text
    )

    for sentence_match in sentences:

        sentence = sentence_match.group().strip()
        lines = sentence.splitlines()

        candidates = [
            "\n".join(lines[i:]).strip()
            for i in range(min(len(lines), 5))
        ]

        matches = []

        for original in candidates:

            if not 15 <= len(original) <= 600:
                continue

            normalized = re.sub(
                r"\s+", " ", original
            )

            for pattern in DEFINITION_PATTERNS[language]:

                match = re.fullmatch(
                    pattern,
                    normalized,
                    re.IGNORECASE
                )

                if not match:
                    continue

                term = match.group("term").strip()

                if not is_valid_term(term, language):
                    continue

                if not valid_answer(original):
                    continue

                if original not in text:
                    continue

                matches.append((term, original))

        if not matches:
            continue

        term, answer = min(
            matches,
            key=lambda item: len(item[0])
        )

        question = QUESTION_TEMPLATES[
            language
        ].format(term=term)

        draft = create_draft(
            page,
            question,
            answer,
            "definition"
        )

        if DIAGRAM_RE.search(answer):
            draft["issues"] += "; DIAGRAM_REVIEW_REQUIRED"

        if WORKED_RE.search(answer):
            draft["issues"] += "; WORKED_EXPLANATION_REVIEW"

        drafts.append(draft)

    return drafts


DEFINITION_PATTERNS["guj"][1] = (
    r"^.+ને\s+"
    r"(?P<term>[\u0A80-\u0AFF ]{2,60}?)"
    r"\s+(?:કહે છે|કહેવાય છે)[।.]?$"
)

DEFINITION_PATTERNS["hin"][1] = (
    r"^.+को\s+"
    r"(?P<term>[\u0900-\u097F ]{2,60}?)"
    r"\s+(?:कहते हैं|कहा जाता है)[।.]?$"
)
