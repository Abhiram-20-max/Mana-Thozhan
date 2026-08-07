from typing import Tuple

CRISIS_KEYWORDS_EN = [
    "i want to die",
    "suicide",
    "kill myself",
    "i can't live",
    "i cant live",
    "hopeless",
    "end my life",
    "no reason to live",
]

CRISIS_KEYWORDS_TA = [
    "தற்கொலை",
    "வாழ முடியவில்லை",
    "சாகணும்",
    "சாவேன்",
    "என் வாழ்க்கையை முடிக்க",
    "நம்பிக்கை இல்லை",
]


def detect_crisis(text: str) -> Tuple[bool, str]:
    """
    Returns (is_crisis, matched_keyword_or_reason).
    """
    if not text:
        return False, ""

    lower_text = text.lower()
    for phrase in CRISIS_KEYWORDS_EN:
        if phrase in lower_text:
            return True, phrase

    for phrase in CRISIS_KEYWORDS_TA:
        if phrase in text:
            return True, phrase

    return False, ""