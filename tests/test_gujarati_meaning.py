from src.question_generator import generate_questions
from tests.test_questions import make_page


def test_printed_idiom_definition_preserves_exact_answer():
    statement = "‘પૂળો મૂકવો’, રૂઢિપ્રયોગનો અર્થ આગ ચાંપવી, સળગાવી દેવું એવો થાય છે."
    page = make_page("ભાષા-અભિવ્યક્તિ\n\n" + statement + " અહીં એ ભણતર માટે વપરાયો છે.", "guj")
    row, = generate_questions([page])
    assert row["question"] == "પૂળો મૂકવો એટલે શું?"
    assert row["answer"] == statement
    assert page["text"][row["answer_start"]:row["answer_end"]] == statement


def test_meaning_prompt_and_unmarked_options_do_not_supply_an_answer():
    page = make_page("1. ‘પૂળો મૂકવો’ રૂઢિપ્રયોગનો અર્થ શું થાય છે?\n(A) સળગાવવું\n(B) ઠંડું પાડવું", "guj")
    assert generate_questions([page]) == []


def test_consequence_clause_is_not_a_definition():
    page = make_page(
        "મટશે એટલે એની મેળે ઊખડી જશે.\nઆપ મોટા માણસ છો એટલે હું વધારે કહી શકતો નથી.\n"
        "જોઈએ તો ખપ થઈ રહે એટલે એ જોડ પાછી મોકલાવજો.",
        "guj",
    )
    assert generate_questions([page]) == []


def test_consequence_and_explanatory_connective_are_filtered():
    page = make_page(
        "પાછળનો ભાગ ખંજવાળીએ એટલે એ બચ્ચું બધી ક્રિયા પતાવતું.\n"
        "તેના પછી કોઈ ઘોષ ધ્વનિ એટલે કે કોઈ સ્વર આવે છે.",
        "guj",
    )
    assert generate_questions([page]) == []
