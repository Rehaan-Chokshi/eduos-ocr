import pytest

from src.question_generator import generate_questions
from tests.test_questions import make_page


@pytest.mark.parametrize(
    ("language", "source", "answer", "prompt"),
    [
        ("eng", "The restoration took twelve months before the school reopened.", "twelve", "Fill in the blank:"),
        ("hin", "लेखक ने यहाँ तीन साल तक रहकर अपनी पहली किताब लिखी।", "तीन", "रिक्त स्थान भरिए:"),
        ("guj", "વિદ્યાગૌરી રમણભાઈ નીલકંઠનો જન્મ અમદાવાદમાં થયો હતો.", "અમદાવાદમાં", "ખાલી જગ્યા પૂરો:"),
        ("guj", "રમણિક સોમેશ્વરનો જન્મ કચ્છ જિલ્લાના\r\nઆડેસર ગામમાં થયો હતો.",
         "કચ્છ જિલ્લાના\r\nઆડેસર ગામમાં", "ખાલી જગ્યા પૂરો:"),
    ],
)
def test_factual_cloze_uses_exact_source_span(language, source, answer, prompt):
    page = make_page(source, language, page=12)
    row, = generate_questions([page])
    assert row["question_type"] == "factual_cloze"
    assert row["question"].startswith(prompt)
    assert "____" in row["question"]
    assert row["answer"] == source[row["answer_start"]:row["answer_end"]] == answer
    assert row["page"] == 12
    assert row["review_status"] == "Pending"


def test_exercise_line_does_not_hide_following_prose_or_supply_an_answer():
    text = ("(A) The restoration took twenty months before the school reopened.\n"
            "The restoration took twelve months before the school reopened.")
    row, = generate_questions([make_page(text)])
    assert row["answer"] == "twelve"
    assert row["answer_start"] == text.index("twelve")


def test_numeric_disagreement_suppresses_drafts_with_digits_in_the_context():
    page = make_page("The restoration took 12 months before the school reopened.")
    page["issues"] = ["OCR_NUMERIC_DISAGREEMENT"]
    assert generate_questions([page]) == []


def test_duplicate_value_on_one_page_is_suppressed():
    page = make_page("The restoration took twelve months before the school reopened. "
                     "The builders spent twelve months working on the school.")
    assert len(generate_questions([page])) == 1


def test_does_not_blank_only_one_end_of_a_numeric_range():
    page = make_page("वह उन्नीस-बीस वर्ष का युवक था और वह आश्रम में रहता था।", "hin")
    assert generate_questions([page]) == []


def test_gujarati_number_inside_a_word_is_not_a_blank():
    page = make_page("ચિત્તાની જિંદગી સામાન્ય હોય છે, પણ રાજા ચોવીસ વર્ષ જીવ્યો.", "guj")
    assert generate_questions([page]) == []
