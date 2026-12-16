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


FACT_PROMPTS = {
    "eng": "Fill in the blank: {}",
    "hin": "रिक्त स्थान भरिए: {}",
    "guj": "ખાલી જગ્યા પૂરો: {}",
}

# Each match captures a value printed in the sentence. Rules are ordered by preference.
FACT_PATTERNS = {
    "eng": (
        r"\b(?:born|died|published|founded|established|introduced)\s+in\s+(?P<value>\d{4})\b",
        r"\b(?:born|died)\s+(?:in|at)\s+(?P<value>[A-Z][a-z]+(?:[ -][A-Z][a-z]+){0,4})\b",
        r"\b(?P<value>\d+(?:\.\d+)?|one|two|three|four|five|six|seven|eight|nine|ten|twelve|"
        r"twenty|thirty|forty|fifty)\s+(?:kilometres?|kilometers?|metres?|meters?|percent|years?|"
        r"weeks?|months?)\b",
        r"\b(?:lived|worked|studied|settled|stayed|arrived|enrolled)\s+(?:in|at)\s+"
        r"(?P<value>[A-Z][a-z]+(?:[ -][A-Z][a-z]+){0,4})\b",
        r"\b(?P<value>[A-Z][a-z]{2,}(?: [A-Z][a-z]{2,}){1,3})\s+"
        r"(?:wrote|discovered|invented|founded|established|visited|arrived|returned|"
        r"opened|decided|remembered|asked|told|explained|taught|studied|rushed)\b",
    ),
    "hin": (
        r"(?:जन्म|मृत्यु|स्थापना)\s+(?:सन्[्.]?\s*)?(?P<value>\d{4})\s*(?:में|ई\.?स\.?)",
        r"का\s+(?:मुख्य|प्रमुख)\s+छंद\s+(?P<value>[\u0900-\u097f]{2,30})\s+है(?=\s|[।.,]|$)",
        r"की\s+रचना\s+(?P<value>[\u0900-\u097f]+(?:\s+[\u0900-\u097f]+){1,3})\s+में\s+हुई",
        r"^\s*[\u0900-\u097f]+(?:\s+[\u0900-\u097f]+){0,2}?\s+"
        r"(?P<value>(?:ऋषि\s+)?[\u0900-\u097f]+)\s+के\s+(?:पुत्र|पुत्री)\s+(?:थे|थी)[।.]$",
        r"की\s+रचना\s+(?P<value>अवधी|ब्रजभाषा|खड़ी बोली|हिंदी|संस्कृत|उर्दू)\s+में",
        r"(?P<value>[\u0900-\u097f]{2,35})\s+नामक\s+(?:हिंदी\s+)?(?:पत्रिका|उपन्यास|कहानी)\b",
        r"का\s+जन्म\s+(?P<value>[\u0900-\u097f]+(?:\s+[\u0900-\u097f]+){0,9})\s+में\s+हुआ",
        r"(?<!\S)(?P<value>\d+(?:\.\d+)?|एक|दो|तीन|चार|पाँच|पांच|छह|सात|आठ|नौ|दस|बीस|तीस|पचास)"
        r"\s+(?:किलोमीटर|मीटर|प्रतिशत|वर्ष|साल|महीने|सप्ताह)(?=\s|[।.,]|$)",
        r"[‘“'`](?P<value>[\u0900-\u097f][\u0900-\u097f ]{2,60})[’”'`]\s*"
        r"(?:नामक|के नाम से|(?:एक\s+)?(?:काव्य|कहानी|उपन्यास|पत्रिका))",
    ),
    "guj": (
        r"(?:જન્મ|અવસાન|સ્થાપના)\s*(?:ઈ\.?સ\.?\s*)?(?P<value>\d{4})(?:માં|\s+માં)",
        r"નો\s+જન્મ\s+(?P<value>[\u0a80-\u0aff]+(?:\s+[\u0a80-\u0aff]+){0,9})\s+થયો",
        r"(?<!\S)(?P<value>\d+(?:\.\d+)?|એક|બે|ત્રણ|ચાર|પાંચ|છ|સાત|આઠ|નવ|દસ|વીસ|ત્રીસ|પચાસ)"
        r"\s+(?:કિલોમીટર|મીટર|ટકા|વર્ષ|મહિના|અઠવાડિયા)(?=\s|[.,।]|$)",
        r"[‘“'`](?P<value>[\u0a80-\u0aff][\u0a80-\u0aff ]{2,60})[’”'`]\s*"
        r"(?:નામ[ેની]|(?:એમનો|તેમનો|તેમની)\s+(?:કાવ્યસંગ્રહ|નવલકથા|કૃતિ)|"
        r"(?:નામની\s+)?(?:નવલકથા|કાવ્યસંગ્રહ|નાટક|સંસ્થા))",
    ),
}
FACT_PATTERNS = {
    language: tuple(re.compile(pattern) for pattern in patterns)
    for language, patterns in FACT_PATTERNS.items()
}
FACT_SENTENCE = re.compile(r"[^!?।]+?(?:[!?।]|(?<!\d)\.(?=\s|$)|\.(?!\d)(?=\s|$)|\Z)", re.S)
NON_FACT_LINE = re.compile(
    r"^\s*(?:\(?\d+[.)]|\([A-Da-d]\)|[A-D][.)]|[•*>])|\?|"
    r"__|\.{3}|…|ISBN|https?://|www\.|"
    r"\b(?:choose|select|underline|fill in the blank|match the following)\b|"
    r"प्रश्न|लिखिए|विकल्प|રિક્ત|પ્રશ્ન|વિકલ્પ|જવાબ\s+લખો|ખાલી\s+જગ્યા|"
    r"વિદ્યાર્થી[- ]પ્રવૃત્તિ|વાંચો|વાંચવા|જુઓ|શિક્ષકની ભૂમિકા|"
    r"\b(?:copyright|acknowledg\w*|publication department|all rights reserved|NCERT)\b",
    re.I,
)


CONTEXT_CUES = {
    "eng": re.compile(r"^(?:and |but )?(?:he|she|they|it|this|that)\b|"
                      r"\b(?:he|she|they|her|his)\b", re.I),
    "hin": re.compile(r"(?<!\S)(?:वह|वे|उसने|उन्होंने|उनका|इसने)(?=\s|[।,]|$)"),
    "guj": re.compile(r"(?<!\S)(?:તેમની|તેમનો|એમનો|તેઓ|અમારે)(?=\s|[.,।]|$)"),
}
RUNNING_HEADER = re.compile(r"[A-Za-z][A-Za-z'’ -]{5,80}\d{1,3}")
ENGLISH_REFERENT = re.compile(r"(?<!^)\b[A-Z][a-z]{2,}\b")
NAMED_SENTENCE_START = re.compile(r"^[A-Z][a-z]{2,} (?:made|wrote|arrived|returned|visited|founded)\b")
ENGLISH_NON_REFERENTS = {
    "I", "He", "She", "They", "The", "This", "That", "It", "But", "And", "Then", "However",
    "When", "While", "After", "Before", "For", "Now", "Next", "January", "February", "March",
    "April", "May", "June", "July", "August", "September", "October", "November", "December",
}


def has_english_referent(sentence):
    if NAMED_SENTENCE_START.match(sentence):
        return sentence.split()[0] not in ENGLISH_NON_REFERENTS
    if CONTEXT_CUES["eng"].match(sentence) and not re.search(r"calling her|known as|named", sentence, re.I):
        return False
    return any(word not in ENGLISH_NON_REFERENTS for word in ENGLISH_REFERENT.findall(sentence))


def fact_context(previous, answer):
    """Return nearby source sentences with a plausible referent and no answer leak."""
    answer_pattern = re.compile(r"(?<!\w)" + re.escape(" ".join(answer.split())) + r"(?!\w)", re.I)
    selected = []
    for source_sentence in reversed(previous):
        if answer_pattern.search(source_sentence):
            break
        selected.insert(0, source_sentence)
        context = " ".join(selected)
        if len(context) > 300:
            break
        if has_english_referent(source_sentence):
            return context
    return ""


def extract_facts(page):
    """Create at most one grounded cloze per prose sentence."""
    text = page["text"]
    language = page["language"]
    patterns = FACT_PATTERNS[language]
    min_words, min_length = (6, 30) if language == "hin" else (7, 35)
    seen_values = set()
    # Blank exercise and metadata lines without moving any source offsets.
    first_line = re.search(r"(?m)^[ \t]*\S[^\r\n]*", text)
    scan = re.sub(
        r"(?m)[^\r\n]+",
        lambda line: " " * len(line[0]) if (
            NON_FACT_LINE.search(line[0]) or QUESTION.match(line[0]) or ANSWER.match(line[0])
            or (first_line and line.start() == first_line.start()
                and RUNNING_HEADER.fullmatch(line[0].strip()))
        ) else line[0],
        text,
    )
    for paragraph in re.finditer(r"[^\r\n]+(?:(?:\r\n|\n|\r)(?![ \t]*(?:\r|\n))[^\r\n]+)*", scan):
        previous = []
        for sentence in FACT_SENTENCE.finditer(paragraph.group()):
            segment = sentence.group()
            raw = segment.strip()
            if (not raw.endswith((".", "।")) or len(raw.splitlines()) > 4
                    or (page["language"] == "eng" and not raw.lstrip()[:1].isupper())):
                continue
            raw_start = paragraph.start() + sentence.start() + len(segment) - len(segment.lstrip())
            if raw != text[raw_start:raw_start + len(raw)]:
                continue
            normal = " ".join(raw.split())
            if "|" in normal or (page["language"] != "eng" and re.search(r"[A-Za-z]", normal)):
                continue
            if not min_words <= len(normal.split()) <= 50 or not min_length <= len(normal) <= 300:
                if len(normal) <= 200:
                    previous.append(normal)
                continue
            for pattern in patterns:
                match = pattern.search(raw)
                if not match:
                    continue
                value = match["value"]
                first, last = match.span("value")
                if any(ch.isdecimal() for ch in raw) and "OCR_NUMERIC_DISAGREEMENT" in page.get("issues", ()):
                    continue
                key = normalize_for_comparison(value)
                if (len(value) > 80 or key in seen_values
                        or normal.casefold().count(key.casefold()) != 1):
                    continue
                question = " ".join((raw[:first] + "____" + raw[last:]).split())
                seen_values.add(key)
                needs_context = bool(CONTEXT_CUES[language].search(question))
                context = fact_context(previous[-3:], value) if needs_context and language == "eng" else ""
                prompt = FACT_PROMPTS[language].format(question)
                if context:
                    prompt = f"Context: {context} {prompt}"
                row = draft(page, prompt, raw_start + first, raw_start + last, "factual_cloze")
                if needs_context and not context:
                    row["issues"] = "; ".join(filter(None, (row["issues"], "QUESTION_CONTEXT_REVIEW")))
                yield row
                break
            previous.append(normal)


GUJARATI_GLOSSARY_HEADING = re.compile(
    r"(?m)^[ \t]*\(?(?:શબ્દસમૂહ માટે એક શબ્દ|પારિભાષિક શબ્દો|શબ્દાર્થ)\)?[ \t]*[:：]?[ \t]*\r?$"
)
GUJARATI_GLOSSARY_ROW = re.compile(
    r"^[ \t]*(?P<term>[\u0a80-\u0aff]+(?:[ \t]+[\u0a80-\u0aff]+){0,2})"
    r"[ \t]+[-–—][ \t]+(?P<meaning>[^\r\n]+?)\s*$"
)
GUJARATI_MEANING = re.compile(r"[\u0a80-\u0aff\u200c\u200d,;() .]+")
GLOSSARY_SECTION_END = re.compile(r"^(?:સ્વાધ્યાય|વિરુદ્ધાર્થી|તળપદા શબ્દો|ભાષા-અભિવ્યક્તિ)\s*[:：]?$")


def extract_gujarati_glossary(page):
    """Read isolated term–meaning rows within a labelled glossary."""
    if page["language"] != "guj":
        return

    text = page["text"]
    for heading in GUJARATI_GLOSSARY_HEADING.finditer(text):
        rows = []
        lines = re.finditer(r"[^\r\n]+", text[heading.end():])
        for index, line in enumerate(lines):
            if index >= 35 or GLOSSARY_SECTION_END.fullmatch(line[0].strip()):
                break
            match = GUJARATI_GLOSSARY_ROW.fullmatch(line[0])
            if not match:
                if rows and line[0].strip():
                    break
                continue
            term, meaning = match["term"], match["meaning"]
            if (not is_valid_term(term, "guj") or not 3 <= len(meaning) <= 120
                    or not GUJARATI_MEANING.fullmatch(meaning) or not any(c.isalpha() for c in meaning)):
                continue
            start = heading.end() + line.start()
            rows.append((term, start + match.start("meaning"), start + match.end("meaning")))

        # A lone dash pair can be ordinary prose or a damaged multi-column row.
        if len(rows) >= 2:
            for term, start, end in rows:
                yield draft(page, f"{term}નો અર્થ શું છે?", start, end, "glossary")


def usable(page):
    return (page["language"] in QUESTION_TEMPLATES and page["extraction_method"] != "failed"
            and "UNREADABLE_PAGE" not in page.get("issues", ()))


_HINDI_HEADING = re.compile(r"(?:शब्द|शबन्द)\s*[-–—]\s*संपदा|शब्दार्थ")
_HINDI_WORD = r"[अ-हक़-य़][ँ-ःअ-ह़ा-्क़-य़\u200c\u200d]*"
_HINDI_ROW = re.compile(
    rf"({_HINDI_WORD})[ \t]+[-–—]\.{{0,2}}[ \t]+"
    rf"({_HINDI_WORD}(?:,?[ \t]+{_HINDI_WORD}){{0,9}})"
)


def _hindi_glossary(page, continuation=False):
    """Return exact row spans and whether the glossary reaches the footer."""
    rows = []
    active = continuation
    for line in re.finditer(r"\S[^\r\n]*", page["text"]):
        raw = line[0].rstrip()
        if _HINDI_HEADING.fullmatch(raw):
            active = True
            continue
        if not active:
            continue
        if re.fullmatch(r"Reprint \d{4}-\d{2}", raw):
            break
        pair = _HINDI_ROW.fullmatch(raw)
        if pair:
            term, meaning = pair.groups()
            if 2 <= len(term) <= 32 and len(meaning) >= 2 and term != meaning:
                rows.append((term, line.start() + pair.start(2), line.start() + pair.end(2)))
        elif re.match(r"^\S+\s+(?:[-–—+]|[अ-ह]\.\s)", raw):
            # Reject this damaged row without shifting later pairs.
            continue
        elif continuation and not rows and line.start() < 5 and re.fullmatch(_HINDI_WORD, raw):
            continue  # single-word running title
        else:
            active = False
    return (rows, active) if len(rows) >= 2 else ([], False)


def _hindi_page_key(page):
    return (page.get("source_path", page["source_filename"]), page["sha256"], page["page"])


def generate_questions(pages):
    pages = list(pages)
    glossaries = {_hindi_page_key(p): _hindi_glossary(p) for p in pages
                  if usable(p) and p["language"] == "hin"}
    drafts = {}
    for page in pages:
        if not usable(page):
            continue
        candidates = list(extract_definitions(page))
        for question, span, _ in question_blocks(page["text"]):
            if span:
                candidates.append(draft(page, question, *span, "explicit_qa"))
        candidates.extend(extract_facts(page))
        candidates.extend(extract_gujarati_glossary(page))
        candidates.extend(extract_gujarati_keys(page))
        if page["language"] == "hin":
            path, digest, number = _hindi_page_key(page)
            rows, _ = glossaries[path, digest, number]
            if not rows and glossaries.get((path, digest, number - 1), ([], False))[1]:
                rows, _ = _hindi_glossary(page, continuation=True)
            if not rows:
                rows = _column_glossary(page)
            for term, start, end in rows:
                candidates.append(draft(page, f"‘{term}’ का अर्थ क्या है?", start, end, "glossary"))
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


_KEY_NUMBER = re.compile(r"\(([0-9૦-૯]{1,2})\)")
_WORD = r"[અ-હ][અ-હાિીુૂૃેૈોૌંઃ્\u200c\u200d]*"


def _numbered_items(line, offset):
    markers = list(_KEY_NUMBER.finditer(line))
    if len(markers) < 2 or line[:markers[0].start()].strip():
        return []
    items = []
    for i, marker in enumerate(markers):
        if int(marker[1]) != i + 1:
            return []
        end = markers[i + 1].start() if i + 1 < len(markers) else len(line)
        raw = line[marker.end():end]
        if not raw.strip() or re.search(r"\(\d", raw):
            return []
        items.append((raw.strip(), offset + marker.end() + len(raw) - len(raw.lstrip())))
    return items


def extract_gujarati_keys(page):
    """Match local sandhi exercises only. Keep the printed answer span intact."""
    if page["language"] != "guj":
        return
    lines = list(re.finditer(r"(?m)^[^\r\n]+", page["text"]))
    for i, line in enumerate(lines):
        header = line[0].strip()
        join = bool(re.fullmatch(r"નીચેના શબ્દોની સંધિ કરો\s*[:ઃ]", header))
        if not join and not re.fullmatch(r"કેટલાક શબ્દોનો સંધિવિગ્રહ કરીએ\s*\?", header):
            continue
        body = lines[i+1:i+16]
        for j, key in enumerate(body):
            label = re.match(r"\s*(?:ઉત્તર|જવાબ)\s*[:ઃ]\s*", key[0])
            if label:
                break
        else:
            continue
        answers = _numbered_items(key[0][label.end():], key.start() + label.end())
        if not answers:
            continue
        if join:
            if j != 1:
                continue
            questions = _numbered_items(body[0][0], body[0].start())
        else:
            # OCR can interleave option columns. Require consecutive stem rows.
            questions = []
            for index, row in enumerate(body[:j]):
                m = re.match(rf"\s*\(([0-9૦-૯]+)\)\s*({_WORD})\s+\(ક\)", row[0])
                if m:
                    if len(questions) != index or int(m[1]) != len(questions) + 1:
                        questions = []
                        break
                    questions.append((m[2], 0))
                elif re.search(r"\(\d", row[0]) or "સંધિવિગ્રહ કરીએ" in row[0]:
                    questions = []
                    break
        if len(questions) != len(answers):
            continue
        for (stem, _), (answer, start) in zip(questions, answers):
            if not join:
                option = re.fullmatch(r"\([કખગઘ]\)\s+(.+)", answer)
                if not option:
                    continue
                start += option.start(1)
                answer = option[1]
            parts = re.fullmatch(rf"({_WORD})્[\u200c\u200d]*\s*\+\s*({_WORD})",
                                 stem if join else answer)
            if not parts:
                continue
            left, right = parts.groups()
            # Check the boundary consonant and both unchanged portions.
            if join:
                if left[-1] != "ત" or not right.startswith(("મ", "ન")):
                    continue
                if answer != left[:-1] + "ન્" + right:
                    continue
                question = "સંધિ કરો – " + stem
            else:
                voiced = {"ક": "ગ", "ટ": "ડ", "ત": "દ"}.get(left[-1])
                if not voiced or stem != (left[:-1] + voiced if right.startswith(("દ", "ગ")) else left) + "્" + right:
                    continue
                question = "સંધિવિગ્રહ કરો – " + stem
            yield draft(page, question, start, start + len(answer), "explicit_qa")


def _column_glossary(page):
    """Require two stable columns below a heading and unambiguous row geometry."""
    geometry = page.get("ocr_lines")
    if not geometry or len(geometry) > 300:
        return
    lines = list(re.finditer(r"\S[^\r\n]*", page["text"]))
    if len(lines) != len(geometry):
        return
    headers = [g for line, g in zip(lines, geometry) if _HINDI_HEADING.fullmatch(line[0].rstrip())]
    if len(headers) != 1:
        return
    _, top, height, _ = headers[0]
    body = [(g, line) for g, line in zip(geometry, lines) if g[1] > top and 0 < g[2] <= 2 * height]
    if height <= 0 or len(body) < 6:
        return
    x = min(g[0] for g, _ in body)
    left = [(g, line) for g, line in body if g[0] - x < height]
    right = [(g, line) for g, line in body if g[0] - x >= 4 * height]
    if len(left) < 3 or len(right) < 3 or len(left) + len(right) != len(body):
        return
    if max(g[0] for g, _ in right) - min(g[0] for g, _ in right) >= height:
        return
    left.sort(key=lambda item: item[0][1])
    pairs = []
    for i, ((_, y, h, confidence), term_line) in enumerate(left):
        if i and y - left[i-1][0][1] <= height:
            return
        bottom = left[i+1][0][1] if i+1 < len(left) else y + 3 * height
        matches = [(g, line) for g, line in right if y - height/2 <= g[1] < bottom - height/2]
        if len(matches) != 1:
            continue
        (_, center, size, score), answer = matches[0]
        if min(confidence, score) < 82 or abs(center - y) > min(h, size) / 2:
            continue
        term, meaning = term_line[0].rstrip(), answer[0].rstrip()
        if not re.fullmatch(rf"{_HINDI_WORD}(?:[ /-]{_HINDI_WORD}){{0,2}}", term):
            continue
        if not re.fullmatch(rf"{_HINDI_WORD}(?:,?[ -]{_HINDI_WORD})*(?: \({_HINDI_WORD}\))?", meaning):
            continue
        if term != meaning and len(meaning) <= 120:
            pairs.append((term, answer.start(), answer.start() + len(meaning)))
    if len(pairs) >= 2:
        yield from pairs
