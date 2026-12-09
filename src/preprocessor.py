import re
import unicodedata


def clean_text(text):

    text = unicodedata.normalize("NFC", text)

    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    text = text.replace("\u200b", "")
    text = text.replace("\ufeff", "")
    text = text.replace("\u00ad", "")

    text = re.sub(r"[ \t]+", " ", text)

    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def split_sentences(text):

    text = clean_text(text)

    sentences = re.split(
        r"(?<=[.!?।])\s+|\n+",
        text
    )

    return [
        sentence.strip()
        for sentence in sentences
        if sentence.strip()
    ]


def normalize_for_comparison(text):

    text = unicodedata.normalize("NFC", text)
    text = text.casefold()
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def valid_answer(text):

    if not text:
        return False

    if len(text.strip()) < 5:
        return False

    if not any(c.isalpha() for c in text):
        return False

    return True
