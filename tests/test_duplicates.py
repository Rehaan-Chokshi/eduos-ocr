from src.question_generator import generate_questions


def make_page():

    return {
        "source_filename": "science.pdf",
        "sha256": "test-hash",
        "page": 1,
        "language": "eng",
        "extraction_method": "pypdf",
        "text": "Energy is the ability to do work.",
        "issues": []
    }


def test_duplicate_pages():

    page = make_page()

    drafts = generate_questions([
        page,
        page,
        page
    ])

    assert len(drafts) == 1


def test_stable_ids():

    pages = [make_page()]

    run1 = generate_questions(pages)
    run2 = generate_questions(pages)

    assert run1[0]["draft_id"] == run2[0]["draft_id"]


def test_identical_output():

    pages = [make_page()]

    assert (
        generate_questions(pages)
        == generate_questions(pages)
    )


def test_different_source_pages():

    page1 = make_page()
    page2 = make_page()

    page2["page"] = 2

    drafts = generate_questions([
        page1,
        page2
    ])

    assert len(drafts) == 2

    assert (
        drafts[0]["draft_id"]
        != drafts[1]["draft_id"]
    )


def test_order_independence():

    page1 = make_page()
    page2 = make_page()

    page2["page"] = 2

    run1 = generate_questions([page1, page2])
    run2 = generate_questions([page2, page1])

    assert run1 == run2
