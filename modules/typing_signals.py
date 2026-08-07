from typing import Optional, Tuple


RAPID_SECONDS = 25
VERY_RAPID_SECONDS = 15


def _word_count(text: str) -> int:
    return len([token for token in text.strip().split() if token])


def blend_mood_with_typing_signals(
    base_mood: str,
    message_text: str,
    seconds_since_last: Optional[float],
    rapid_streak: int,
) -> Tuple[str, str]:
    """
    Refine the base text-derived mood using lightweight typing-pattern proxies.

    This does NOT inspect keystrokes or WPM. It only uses:
    - Time gap between submitted messages
    - Message length
    - Consecutive rapid-message streak

    Returns:
        (final_mood, signal_reason)
        signal_reason is empty when no adjustment is applied.
    """
    if not message_text or not message_text.strip():
        return base_mood, ""

    if seconds_since_last is None:
        return base_mood, ""

    words = _word_count(message_text)

    if base_mood in {"Neutral", "Happy"}:
        if rapid_streak >= 3 and seconds_since_last <= RAPID_SECONDS and words >= 12:
            return "Stress", "rapid_long_messages"
        if rapid_streak >= 4 and seconds_since_last <= VERY_RAPID_SECONDS and words <= 3:
            return "Anxiety", "rapid_short_messages"

    if base_mood == "Neutral":
        if rapid_streak >= 3 and seconds_since_last <= VERY_RAPID_SECONDS and words <= 1:
            return "Anxiety", "repeated_single_word"

    return base_mood, ""
