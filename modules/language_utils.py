import re

from langdetect import DetectorFactory, detect

DetectorFactory.seed = 0

TAMIL_CHAR_PATTERN = re.compile(r"[\u0B80-\u0BFF]")


def detect_language(text: str) -> str:
    """
    Detect user language as Tamil ('ta') or English ('en').
    Falls back to English for unknown/empty text.
    """
    if not text or not text.strip():
        return "en"

    if TAMIL_CHAR_PATTERN.search(text):
        return "ta"

    try:
        lang = detect(text)
        return "ta" if lang == "ta" else "en"
    except Exception:
        return "en"