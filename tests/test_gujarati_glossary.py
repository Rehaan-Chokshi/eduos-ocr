import pytest

from src.question_generator import generate_questions
from tests.test_questions import make_page


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_labelled_glossary_preserves_each_meaning_span(newline):
    lines = [
        "(શબ્દસમૂહ માટે એક શબ્દ)",
        "ઉદાહરણો જુઓ.",
        "કેડી - સાંકડો પગરસ્તો",
        "અમાનેત - સાચવી રાખવા સોંપેલી થાપણ",
        "સ્વાધ્યાય",
        "નાટક - આ પંક્તિ પ્રશ્નની છે",
    ]
    text = newline.join(lines)
    rows = generate_questions([make_page(text, "guj", page=129)])
    assert {r["question"]: r["answer"] for r in rows} == {
        "કેડીનો અર્થ શું છે?": "સાંકડો પગરસ્તો",
        "અમાનેતનો અર્થ શું છે?": "સાચવી રાખવા સોંપેલી થાપણ",
    }
    assert all(r["question_type"] == "glossary" and r["page"] == 129 for r in rows)
    assert all(text[r["answer_start"]:r["answer_end"]] == r["answer"] for r in rows)


def test_unlabelled_rows_do_not_generate_glossary_drafts():
    text = "કેડી - સાંકડો પગરસ્તો\nરંગમંચ - નાટકની ભજવણી માટેનું સ્થાન"
    assert generate_questions([make_page(text, "guj")]) == []


def test_multi_column_or_damaged_rows_do_not_generate_glossary_drafts():
    text = (
        "શબ્દાર્થ\n"
        "કેડી - સાંકડો પગરસ્તો રંગમંચ - નાટકની ભજવણી માટેનું સ્થાન\n"
        "ગાગર - પાણી ભરવાનું OCR વાસણ\n"
        "વાર - ત્રણ ફૂટ જેટલું માપ"
    )
    assert generate_questions([make_page(text, "guj")]) == []
