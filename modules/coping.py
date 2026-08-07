import random

TIPS_EN = {
    "Stress": [
        "Try a 4-4-6 breathing cycle: inhale 4s, hold 4s, exhale 6s for 5 rounds.",
        "Take a 10-minute study break and drink water.",
    ],
    "Anxiety": [
        "Grounding: Name 5 things you see, 4 you feel, 3 you hear.",
        "It is okay to take things one small step at a time.",
    ],
    "Sadness": [
        "Text one trusted friend and share one honest line about how you feel.",
        "Your feelings are valid. Rest is also productive.",
    ],
    "Neutral": [
        "Keep a gentle routine today: study, food, hydration, sleep.",
        "Small progress counts. One chapter at a time.",
    ],
    "Happy": [
        "Great to hear! Use this momentum to plan your next focused study block.",
        "Share your positive energy with a friend who might need support.",
    ],
}

TIPS_TA = {
    "Stress": [
        "4-4-6 breathing try பண்ணலாம்: 4 விநாடி மூச்சை இழுத்து, 4 விநாடி hold பண்ணி, 6 விநாடி வெளியே விடுங்க.",
        "10 நிமிஷம் break எடுத்து, கொஞ்சம் தண்ணீர் குடிச்சிட்டு திரும்ப படிக்கலாம்.",
    ],
    "Anxiety": [
        "Grounding பண்ணலாம்: நீங்க பார்க்குற 5 விஷயம், உணருற 4 விஷயம், கேக்குற 3 விஷயம் சொல்லுங்க.",
        "ஒரே நேரத்தில் ஒரு small step எடுத்தாலே போதும்.",
    ],
    "Sadness": [
        "நம்பிக்கை உள்ள ஒரு friend-க்கு ஒரு honest message அனுப்புங்க. நீங்க மட்டும் இல்ல.",
        "இப்படி feel பண்ணது சரிதான். கொஞ்சம் rest எடுத்தாலும் அது progress தான்.",
    ],
    "Neutral": [
        "இன்றைக்கு simple routine போதும்: படிப்பு, சாப்பாடு, தண்ணீர், தூக்கம்.",
        "சின்ன முன்னேற்றம்கூட நல்ல progress தான்.",
    ],
    "Happy": [
        "சூப்பர்! இந்த நல்ல mood-ல ஒரு focus study session start பண்ணலாம்.",
        "இந்த positive vibe-ஐ ஒரு friend-ோட share பண்ணுங்க.",
    ],
}

TAMIL_QUOTES = [
    "துளி துளியாக சேர்த்தால் பெரு வெள்ளம்.",
    "முயற்சி தான் வெற்றிக்கான முதல் படி.",
    "இன்றைய சிரமம் நாளைய பலம்.",
]


def get_quick_support_tip(lang: str, mood: str) -> str:
    if lang == "ta":
        tips = TIPS_TA.get(mood, TIPS_TA["Neutral"])
        tip = random.choice(tips)
        if random.random() < 0.35:
            tip += f"\n\n🌼 தமிழ் ஊக்கவுரை: \"{random.choice(TAMIL_QUOTES)}\""
        return f"💡 சிறிய ஆதரவு யோசனை: {tip}"

    tips = TIPS_EN.get(mood, TIPS_EN["Neutral"])
    tip = random.choice(tips)
    return f"💡 Quick support tip: {tip}"