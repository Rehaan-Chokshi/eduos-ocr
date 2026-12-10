import re
import unicodedata


def normalize_for_comparison(text):
    """Canonical equivalence for comparisons only. Case can distinguish SI units."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()
