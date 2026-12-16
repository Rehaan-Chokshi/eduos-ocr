import pytest

from src.question_generator import (
    generate_questions,
    detect_question_issues
)


def make_page(text, language="eng", page=1):

    return {
        "source_filename": "test.pdf",
        "sha256": "test-hash",
        "page": page,
        "language": language,
        "extraction_method": "pypdf",
        "text": text,
        "issues": []
    }


@pytest.mark.parametrize(
    "language,text,expected",
    [
        (
            "eng",
            "Energy is the ability to do work.",
            "What is Energy?"
        ),
        (
            "eng",
            "Financial literacy refers to financial knowledge.",
            "What is Financial literacy?"
        ),
        (
            "hin",
            "प्रकाश संश्लेषण वह प्रक्रिया है जिससे पौधे भोजन बनाते हैं।",
            "प्रकाश संश्लेषण क्या है?"
        ),
        (
            "hin",
            "चौपाई — मात्रिक छंद का एक प्रकार है।",
            "चौपाई क्या है?"
        ),
        (
            "guj",
            "ઊર્જા એટલે કાર્ય કરવાની ક્ષમતા.",
            "ઊર્જા એટલે શું?"
        ),
        (
            "guj",
            "પદાર્થોને આકર્ષતા બળને ગુરુત્વાકર્ષણ કહેવાય છે.",
            "ગુરુત્વાકર્ષણ એટલે શું?"
        )
    ]
)
def test_definition_generation(language, text, expected):

    drafts = generate_questions([
        make_page(text, language)
    ])

    assert len(drafts) == 1
    assert drafts[0]["question"] == expected
    assert drafts[0]["answer"] in text


@pytest.mark.parametrize(
    "language,text",
    [
        ("eng", "It means outstanding performance."),
        ("eng", "But his adventures were by no means over."),
        ("eng", "This is called a binomial."),
        ("hin", "गई थी— उसे बचाकर आगे जाना था।"),
        ("eng", "India is my country.")
    ]
)
def test_invalid_definitions(language, text):

    drafts = generate_questions([
        make_page(text, language)
    ])

    assert len(drafts) == 0


@pytest.mark.parametrize(
    "language,text,expected_answer",
    [
        (
            "eng",
            "Q. What is CPU?\nAns. Central Processing Unit.",
            "Central Processing Unit."
        ),
        (
            "hin",
            "प्रश्न: ऊर्जा क्या है?\nउत्तर: कार्य करने की क्षमता।",
            "कार्य करने की क्षमता।"
        ),
        (
            "guj",
            "પ્રશ્ન: ઊર્જા એટલે શું?\nજવાબ: કાર્ય કરવાની ક્ષમતા.",
            "કાર્ય કરવાની ક્ષમતા."
        )
    ]
)
def test_explicit_qa(language, text, expected_answer):

    drafts = generate_questions([
        make_page(text, language)
    ])

    assert len(drafts) == 1
    assert drafts[0]["answer"] == expected_answer


def test_multiline_answer():

    text = (
        "Q. What is CPU?\n"
        "Ans. CPU processes instructions.\n"
        "It controls computer operations."
    )

    drafts = generate_questions([
        make_page(text)
    ])

    assert len(drafts) == 1
    assert "It controls computer operations." in drafts[0]["answer"]
    assert drafts[0]["answer"] in text


def test_provenance():

    page = make_page(
        "Energy is the ability to do work.",
        page=12
    )

    draft = generate_questions([page])[0]

    assert draft["source_filename"] == "test.pdf"
    assert draft["page"] == 12
    assert draft["sha256"] == "test-hash"
    assert draft["answer"] in page["text"]


def test_default_status():

    draft = generate_questions([
        make_page("Energy is the ability to do work.")
    ])[0]

    assert draft["status"] == "Draft"
    assert draft["reuse_status"] == "Unknown"
    assert draft["review_status"] == "Pending"


def test_missing_answer():

    page = make_page("Q. What is gravity?")

    issues = detect_question_issues([page])

    assert any(
        "MISSING_EXPLICIT_ANSWER" in i["issue"]
        for i in issues
    )


def test_diagram_required():

    page = make_page(
        "Q. Draw a diagram of the human heart."
    )

    issues = detect_question_issues([page])

    assert any(
        "DIAGRAM_REQUIRED" in i["issue"]
        for i in issues
    )


def test_worked_explanation():

    page = make_page(
        "Q. Calculate the velocity of the object."
    )

    issues = detect_question_issues([page])

    assert any(
        "WORKED_EXPLANATION_REQUIRED" in i["issue"]
        for i in issues
    )


def test_unreadable_page():

    page = make_page(
        "Energy is the ability to do work."
    )

    page["issues"] = ["UNREADABLE_PAGE"]

    assert generate_questions([page]) == []


def test_hindi_glossary_offsets_and_section_end():
    text = ("शब्द-संपदा\r\nनीर -.. जल, पानी\r\nगलत - mixed पाठ\r\n"
            "गगन — आकाश\r\nअभ्यास\r\nमन - चित्त")
    rows = generate_questions([make_page(text, "hin")])
    assert {r["answer"] for r in rows} == {"जल, पानी", "आकाश"}
    assert all(text[r["answer_start"]:r["answer_end"]] == r["answer"] for r in rows)
    assert all(r["question_type"] == "glossary" for r in rows)


def test_hindi_continuation_keeps_physical_page_and_order_independence():
    first = make_page("शबन्द-संपदा\nनीर - पानी\nगगन - आकाश\nReprint 2026-27", "hin")
    second = make_page("पाठ\nधरती - भूमि\nवन - जंगल", "hin", 2)
    rows = generate_questions(iter([second, first]))
    assert rows == generate_questions([first, second])
    assert {r["answer"] for r in rows if r["page"] == 2} == {"भूमि", "जंगल"}


@pytest.mark.parametrize("change", [{"sha256": "other"}, {"source_filename": "other.pdf"},
                                    {"page": 3}, {"source_path": "other/test.pdf"}])
def test_hindi_no_cross_document_or_page_gap(change):
    first = make_page("शब्दार्थ\nनीर - पानी\nगगन - आकाश", "hin")
    second = make_page("धरती - भूमि\nवन - जंगल", "hin", 2) | change
    assert len(generate_questions([first, second])) == 2


@pytest.mark.parametrize("text", ["शब्दार्थ\nनीर - पानी", "नीर - पानी\nगगन - आकाश",
                                  "शब्दार्थ\nनीर\nगगन\nपानी\nआकाश"])
def test_hindi_ambiguous_glossary_layout(text):
    assert generate_questions([make_page(text, "hin")]) == []


def column_page():
    page = make_page("नीर\nगगन\nधरती\nशब्द-संपदा\nजल\nआकाश\nभूमि", "hin")
    page["ocr_lines"] = [[10, y, 10, 90] for y in (30, 50, 70)] + [
        [60, 10, 10, 91], [80, 32, 10, 92], [80, 50, 10, 93], [80, 70, 10, 94]]
    return page


def test_hindi_column_offsets_and_alignment():
    page = column_page()
    rows = generate_questions([page])
    assert {r["question"]: r["answer"] for r in rows} == {
        f"‘{t}’ का अर्थ क्या है?": a for t, a in
        [("नीर", "जल"), ("गगन", "आकाश"), ("धरती", "भूमि")]}
    assert all(page["text"][r["answer_start"]:r["answer_end"]] == r["answer"] for r in rows)


@pytest.mark.parametrize("field,value", [(1, 57), (3, 30)])
def test_column_uncertain_row_does_not_shift_pairs(field, value):
    page = column_page()
    page["ocr_lines"][5][field] = value
    assert {r["answer"] for r in generate_questions([page])} == {"जल", "भूमि"}


def test_column_wrapping_and_absent_geometry():
    page = column_page()
    page["text"] += "\nअंबर"
    assert not generate_questions([page])
    page["ocr_lines"].append([80, 60, 10, 95])
    assert {r["answer"] for r in generate_questions([page])} == {"जल", "भूमि"}
    del page["ocr_lines"]
    assert not generate_questions([page])


def test_ocr_line_alignment_rejects_different_words():
    from src.ocr import _capture_lines
    row = dict(level="5", page_num="1", block_num="1", par_num="1", line_num="1",
               left="10", top="12", height="10", conf="95.3", text="धरती")
    lines = []
    _capture_lines("जल", [row], lines)
    assert not lines
    _capture_lines("धरती", [row], lines)
    assert lines == [[10, 17, 10, 95]]
