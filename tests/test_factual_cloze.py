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


def test_same_page_context_resolves_english_pronoun_without_changing_answer():
    source = "The veterinarian was treating Tricki. In two weeks he was running around the yard again."
    row, = generate_questions([make_page(source)])
    assert row["question"].startswith("Context: The veterinarian was treating Tricki. Fill in the blank:")
    assert row["answer"] == source[row["answer_start"]:row["answer_end"]] == "two"


def test_context_does_not_reveal_answer_and_unresolved_reference_is_flagged():
    source = "The veterinarian treated Tricki for two weeks. In two weeks he was running around the yard again."
    rows = generate_questions([make_page(source)])
    # The short source sentence contains the answer and cannot be used as context.
    assert all(not row["question"].startswith("Context:") for row in rows)
    row, = generate_questions([make_page("In two weeks he was running around the yard again.")])
    assert "QUESTION_CONTEXT_REVIEW" in row["issues"]


def test_running_header_is_excluded_without_shifting_answer_offsets():
    source = "Stories from School48\nBholi was seven years old when Mangla was married."
    row, = generate_questions([make_page(source)])
    assert row["question"] == "Fill in the blank: Bholi was ____ years old when Mangla was married."
    assert row["answer_start"] == source.index("seven")


def test_month_alone_does_not_resolve_a_pronoun():
    page = make_page("He worked there in July. For two weeks he studied the house carefully.")
    row, = generate_questions([page])
    assert not row["question"].startswith("Context:")
    assert "QUESTION_CONTEXT_REVIEW" in row["issues"]


@pytest.mark.parametrize(
    ("source", "answer"),
    [
        ("रामचरितमानस का मुख्य छंद चौपाई है।", "चौपाई"),
        ("विनयपत्रिका की रचना गेय पदों में हुई है।", "गेय पदों"),
        ("परशुराम ऋषि जमदग्नि के पुत्र थे।", "ऋषि जमदग्नि"),
    ],
)
def test_hindi_literary_and_relationship_facts(source, answer):
    page = make_page(source, "hin", page=7)
    # Some pages have digit discrepancies elsewhere. This sentence has no digits.
    page["issues"] = ["OCR_NUMERIC_DISAGREEMENT"]
    row, = generate_questions([page])
    assert row["question_type"] == "factual_cloze"
    assert row["answer"] == source[row["answer_start"]:row["answer_end"]] == answer
