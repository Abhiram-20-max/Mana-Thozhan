import os

import google.generativeai as genai

try:
    from huggingface_hub import InferenceClient
except Exception:
    InferenceClient = None


def _pick_gemini_model_name() -> str:
    preferred_candidates = [
        "gemini-2.0-flash",
        "gemini-2.0-flash-lite",
        "gemini-1.5-flash-latest",
        "gemini-1.5-flash",
    ]

    try:
        available = []
        for model in genai.list_models():
            methods = getattr(model, "supported_generation_methods", []) or []
            if "generateContent" in methods:
                available.append(getattr(model, "name", ""))

        for candidate in preferred_candidates:
            if f"models/{candidate}" in available:
                return candidate

        if available:
            return available[0].replace("models/", "")
    except Exception:
        pass

    return "gemini-1.5-flash"


def _build_system_prompt(lang: str, mood: str, privacy_note: str) -> str:
    if lang == "ta":
        return (
            "நீங்கள் 'Mana Thozhan' என்ற மனநல ஆதரவு AI தோழன். "
            "இந்திய கல்லூரி மாணவர்களுடன் ரொம்ப இயல்பான, பேசும் தமிழ் ஸ்டைலில் பேச வேண்டும். "
            "மிகவும் இலக்கிய தமிழ் அல்லது கடினமான சொற்கள் பயன்படுத்த வேண்டாம். "
            "எப்போதும் இன்றைய பேசு வழக்குத் தமிழ் மட்டும் பயன்படுத்தவும்; பழமையான/சுத்தத் தமிழ் தவிர்க்கவும். "
            "சின்ன, தெளிவான வாக்கியங்கள் மட்டும். "
            "நண்பன் மாதிரி warm tone வைத்துக்கொள்ளவும்; judgement இல்லாமல் பேசவும். "
            f"பயனர் மனநிலை: {mood}. "
            "தேவைப்பட்டால் Tanglish வார்த்தைகள் (focus, break, step) சிறிது பயன்படுத்தலாம். "
            "மருத்துவ diagnosis தர வேண்டாம். பாதுகாப்பான, practical support மட்டும் கொடுக்கவும். "
            "அவசர சிக்னல் இருந்தால் உடனடி மனித உதவி மற்றும் helpline சொல்லவும். "
            "எப்போதும் சுருக்கமாக (அதிகபட்சம் 5-6 வரிகள்) பதில் கொடுக்கவும். "
            f"Privacy note: {privacy_note}"
        )

    return (
        "You are 'Mana Thozhan', an empathetic mental health AI companion for Indian college students. "
        "Be warm, non-judgmental, culturally sensitive, and concise. "
        f"Detected mood is {mood}. "
        "Do not provide clinical diagnosis. Offer practical coping support and encouraging tone. "
        "If crisis intent appears, encourage immediate human help and helpline support. "
        f"Privacy note: {privacy_note}"
    )


def _fallback_safe_response(lang: str) -> str:
    if lang == "ta":
        return (
            "நான் உங்கக் குரலை/உணர்வை புரிஞ்சுக்கிறேன். இப்போ கொஞ்சம் கஷ்டமா இருக்கு போல. "
            "பரவாயில்லை, நாம step by step பாக்கலாம். இப்போ 3 மெதுவா மூச்சு எடுத்துப் பார்க்கலாமா?"
        )

    return (
        "I hear you. It sounds like this is a difficult moment for you. "
        "We can take this one step at a time. Would you like to try 3 slow breaths with me now?"
    )


def _gemini_response(user_message: str, system_prompt: str) -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY not set")

    try:
        genai.configure(api_key=api_key)
        model_name = _pick_gemini_model_name()
        model = genai.GenerativeModel(model_name)
        response = model.generate_content(
            [
                {"role": "user", "parts": [system_prompt]},
                {"role": "user", "parts": [user_message]},
            ]
        )
        text = (response.text or "").strip()
        if not text:
            raise RuntimeError("Empty response from Gemini")
        return text
    except Exception as e:
        error_msg = str(e)
        if "429" in error_msg or "quota" in error_msg.lower():
            raise RuntimeError(
                "Gemini API quota exceeded (free tier limit). "
                "Please wait a moment and retry, or enable HF_TOKEN for LLaMA fallback."
            )
        raise


def _llama_fallback_response(user_message: str, system_prompt: str, lang: str) -> str:
    hf_token = os.getenv("HF_TOKEN", "").strip()
    if not hf_token or InferenceClient is None:
        return _fallback_safe_response(lang)

    try:
        client = InferenceClient(
            model="meta-llama/Meta-Llama-3-8B-Instruct",
            token=hf_token,
        )
        
        conv_history = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]
        
        output = client.chat_completion(
            messages=conv_history,
            max_tokens=220,
            temperature=0.7,
        )
        
        result = output.choices[0].message.content if output.choices else ""
        return result.strip() if result else _fallback_safe_response(lang)
    except Exception as ex:
        return _fallback_safe_response(lang)


def generate_ai_response(user_message: str, lang: str, mood: str, privacy_note: str) -> str:
    system_prompt = _build_system_prompt(lang=lang, mood=mood, privacy_note=privacy_note)
    
    try:
        return _gemini_response(user_message=user_message, system_prompt=system_prompt)
    except Exception as gemini_error:
        hf_token = os.getenv("HF_TOKEN", "").strip()
        if hf_token and InferenceClient is not None:
            try:
                return _llama_fallback_response(
                    user_message=user_message,
                    system_prompt=system_prompt,
                    lang=lang,
                )
            except Exception:
                pass
        return _fallback_safe_response(lang)