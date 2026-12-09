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
