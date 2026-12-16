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


def test_local_sandhi_key_skips_corruption_without_shifting_offsets():
    text = ("નીચેના શબ્દોની સંધિ કરો :\r\n"
            "(૧) સત્‌ + મતિ (૨) સત્ + નારી (૩) ચિત્ + મય\r\n"
            "ઉત્તર : (૧) સન્મતિ (૨) wall (૩) ચિન્મય")
    rows = generate_questions([make_page(text, "guj")])
    assert {r["answer"] for r in rows} == {"સન્મતિ", "ચિન્મય"}
    for row in rows:
        assert row["answer_start"] > text.index("ઉત્તર")
        assert text[row["answer_start"]:row["answer_end"]] == row["answer"]


@pytest.mark.parametrize("key", ["(1) સન્મતિ", "(1) સન્મતિ (1) ચિન્મય",
                                 "(2) ચિન્મય (1) સન્મતિ", "(1) સનમતિ (2) ચિંતન"])
def test_ambiguous_or_damaged_keys_are_skipped(key):
    text = "નીચેના શબ્દોની સંધિ કરો :\n(1) સત્ + મતિ (2) ચિત્ + મય\nઉત્તર : " + key
    assert not generate_questions([make_page(text, "guj")])


def test_split_sandhi_uses_key_not_damaged_options():
    text = ("કેટલાક શબ્દોનો સંધિવિગ્રહ કરીએ ?\n"
            "(1) વાગ્દાન (ક) વા (ગ) વાક્ + દાત\n(2) ષટ્કોણ (ક) we + કોણ\n"
            "જવાબ : (1) (ગ) વાક્‌ + દાન (2) (ક) ષટ્ + કોણ")
    rows = generate_questions([make_page(text, "guj")])
    assert {r["answer"] for r in rows} == {"વાક્‌ + દાન", "ષટ્ + કોણ"}
    assert all(r["answer_start"] > text.index("જવાબ") for r in rows)
    assert not generate_questions([make_page(text.replace("(2) ષટ", "(3) ષટ"), "guj")])
