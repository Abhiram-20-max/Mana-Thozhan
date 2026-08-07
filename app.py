import os
import time
import uuid
from datetime import datetime

import matplotlib.pyplot as plt
import streamlit as st
from dotenv import load_dotenv

from modules.ai_engine import generate_ai_response
from modules.coping import get_quick_support_tip
from modules.crisis_detector import detect_crisis
from modules.database import init_db, insert_chat_message, insert_mood, load_mood_history
from modules.language_utils import detect_language
from modules.mood_detector import detect_mood
from modules.typing_signals import blend_mood_with_typing_signals
from modules.voice_input import transcribe_audio
from modules.voice_signals import (
    analyze_voice_signals,
    blend_mood_with_voice_signals,
    get_voice_thresholds,
)

load_dotenv()

APP_TITLE = "Mana Thozhan – Your AI Mental Health Companion"
WELCOME_MESSAGE = (
    "Vanakkam! I am Mana Thozhan, your AI mental health companion. "
    "You can talk to me anytime."
)
DEFAULT_PRIVACY_NOTE = "Your conversations are private and not stored permanently."


def get_privacy_note() -> str:
    if st.session_state.get("save_chat_history", False):
        return "You enabled chat history. Messages are stored locally on this device."
    return DEFAULT_PRIVACY_NOTE


def setup_page() -> None:
    st.set_page_config(page_title="Mana Thozhan", page_icon="🫶", layout="wide")
    st.markdown(
        """
        <style>
        .stApp {
            background: linear-gradient(180deg, #f7fbff 0%, #eef7f2 100%);
        }
        .mana-title {
            font-size: 2rem;
            font-weight: 700;
            color: #1f3a5f;
            margin-bottom: 0.4rem;
        }
        .privacy-note {
            font-size: 0.95rem;
            color: #4a5568;
            background: #eaf4ff;
            padding: 0.6rem 0.8rem;
            border-radius: 10px;
            border: 1px solid #d0e6ff;
            margin-bottom: 1rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def init_session_state() -> None:
    if "messages" not in st.session_state:
        st.session_state.messages = [{"role": "assistant", "content": WELCOME_MESSAGE}]
    if "latest_mood" not in st.session_state:
        st.session_state.latest_mood = "Neutral"
    if "latest_lang" not in st.session_state:
        st.session_state.latest_lang = "en"
    if "last_user_message_ts" not in st.session_state:
        st.session_state.last_user_message_ts = None
    if "rapid_message_streak" not in st.session_state:
        st.session_state.rapid_message_streak = 0
    if "save_chat_history" not in st.session_state:
        st.session_state.save_chat_history = False
    if "session_id" not in st.session_state:
        st.session_state.session_id = uuid.uuid4().hex


def render_sidebar() -> None:
    st.sidebar.header("Mood Dashboard")
    mood_rows = load_mood_history(limit=50)

    if mood_rows:
        moods = [row[1] for row in mood_rows]
        times = [datetime.fromisoformat(row[0]) for row in mood_rows]
        mood_score_map = {
            "Sadness": 1,
            "Anxiety": 2,
            "Stress": 3,
            "Neutral": 4,
            "Happy": 5,
        }
        y_values = [mood_score_map.get(mood, 3) for mood in moods]

        fig, ax = plt.subplots(figsize=(4.8, 2.6))
        ax.plot(times, y_values, marker="o", linewidth=1.5)
        ax.set_title("Mood History")
        ax.set_ylabel("Emotion Level")
        ax.set_yticks([1, 2, 3, 4, 5])
        ax.set_yticklabels(["Sad", "Anx", "Stress", "Neutral", "Happy"])
        ax.tick_params(axis="x", labelrotation=30)
        ax.grid(alpha=0.3)
        st.sidebar.pyplot(fig, clear_figure=True)

        most_frequent = max(set(moods), key=moods.count)
        st.sidebar.markdown(f"**Most Frequent Emotion:** {most_frequent}")

        today = datetime.now().date()
        today_moods = [m for t, m in zip(times, moods) if t.date() == today]
        if today_moods:
            st.sidebar.markdown(
                f"**Today's Emotional Trend:** {today_moods[-1]} (latest of {len(today_moods)} check-ins)"
            )
        else:
            st.sidebar.markdown("**Today's Emotional Trend:** No entries yet")
    else:
        st.sidebar.info("Start chatting to see your mood trends.")

    st.sidebar.divider()
    st.sidebar.subheader("Privacy Controls")
    st.sidebar.checkbox(
        "Save chat history on this device",
        key="save_chat_history",
        help="When enabled, new chat messages are stored locally in SQLite.",
    )
    if st.session_state.save_chat_history:
        st.sidebar.caption("Chat history saving is ON (local device only).")
    else:
        st.sidebar.caption("Chat history saving is OFF.")

    st.sidebar.divider()
    st.sidebar.subheader("About Project")
    st.sidebar.write(
        "Mana Thozhan is a multilingual (Tamil + English), privacy-first AI companion "
        "for college students experiencing stress, anxiety, loneliness, and exam pressure."
    )
    st.sidebar.caption("Emergency support in India: Tele-MANAS 14416")


def render_chat_history() -> None:
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])


def stream_typing_effect(text: str, lang: str) -> None:
    placeholder = st.empty()
    buffer = ""
    tokens = text.split(" ")
    for tok in tokens:
        buffer += tok + " "
        placeholder.markdown(buffer.strip())
        time.sleep(0.03 if lang == "en" else 0.04)


def process_user_message(user_text: str, voice_analysis=None, voice_thresholds=None) -> None:
    st.session_state.messages.append({"role": "user", "content": user_text})
    with st.chat_message("user"):
        st.markdown(user_text)

    now_ts = time.time()
    previous_ts = st.session_state.last_user_message_ts
    seconds_since_last = None
    if previous_ts is not None:
        seconds_since_last = max(0.0, now_ts - previous_ts)

    if seconds_since_last is not None and seconds_since_last <= 25:
        st.session_state.rapid_message_streak += 1
    else:
        st.session_state.rapid_message_streak = 1
    st.session_state.last_user_message_ts = now_ts

    lang = detect_language(user_text)
    base_mood = detect_mood(user_text, lang=lang)
    mood, typing_signal_reason = blend_mood_with_typing_signals(
        base_mood=base_mood,
        message_text=user_text,
        seconds_since_last=seconds_since_last,
        rapid_streak=st.session_state.rapid_message_streak,
    )
    mood, voice_signal_reason = blend_mood_with_voice_signals(
        base_mood=mood,
        voice_analysis=voice_analysis,
        thresholds=voice_thresholds,
    )
    st.session_state.latest_mood = mood
    st.session_state.latest_lang = lang
    insert_mood(mood=mood, lang=lang)
    if st.session_state.save_chat_history:
        insert_chat_message(
            session_id=st.session_state.session_id,
            role="user",
            content=user_text,
            lang=lang,
            mood=mood,
        )

    is_crisis, crisis_reason = detect_crisis(user_text)

    with st.chat_message("assistant"):
        if is_crisis:
            if lang == "ta":
                crisis_reply = (
                    "நீங்கள் இப்போது கடினமான உணர்வுகளுடன் போராடுகிறீர்கள் என்று நான் உணர்கிறேன். "
                    "நீங்கள் தனியாக இல்லை. உடனே நம்பகமான ஒருவரிடம் பேசுங்கள்.\n\n"
                    "**அவசர உதவி:** Tele-MANAS Helpline: **14416**\n"
                    "உங்கள் கல்லூரி கவுன்சிலர் அல்லது அருகிலுள்ள மருத்துவ உதவியை தொடர்பு கொள்ளவும்."
                )
            else:
                crisis_reply = (
                    "I’m really sorry you’re going through this. You matter, and you are not alone. "
                    "Please reach out to immediate support right now.\n\n"
                    "**Emergency Support:** Tele-MANAS Helpline: **14416**\n"
                    "Please contact your college counselor or a trusted person nearby."
                )
            st.warning(crisis_reply)
            st.caption(f"Detected concern: {crisis_reason}")
            assistant_text = crisis_reply
        else:
            with st.spinner("Mana Thozhan is typing..."):
                try:
                    assistant_text = generate_ai_response(
                        user_message=user_text,
                        lang=lang,
                        mood=mood,
                        privacy_note=get_privacy_note(),
                    )
                except RuntimeError as api_error:
                    error_msg = str(api_error)
                    if "quota" in error_msg.lower():
                        st.error(
                            " **API Quota Reached**: Gemini free tier limit exceeded. "
                            "Please wait a moment and try again, or set `HF_TOKEN` in `.env` "
                            "to use LLaMA fallback."
                        )
                    else:
                        st.error(f"API Error: {error_msg}")
                    assistant_text = (
                        "I'm experiencing temporary connectivity issues. "
                        "Please wait a moment and try again, or contact support. "
                        "In the meantime, I'm here to listen—feel free to share more."
                    )

            stream_typing_effect(assistant_text, lang=lang)

            quick_tip = get_quick_support_tip(lang=lang, mood=mood)
            st.info(quick_tip)
            assistant_text = f"{assistant_text}\n\n{quick_tip}"

        mood_line = (
            f"**Detected Mood:** {mood}"
            if lang == "en"
            else f"**கண்டறியப்பட்ட மனநிலை:** {mood}"
        )
        st.caption(mood_line)
        if typing_signal_reason:
            if lang == "ta":
                st.caption("இந்த மனநிலைக்கான முடிவில் typing pattern signal-மும் கருதப்பட்டது.")
            else:
                st.caption("Typing pattern signal also considered for this mood.")
        if voice_signal_reason:
            if lang == "ta":
                st.caption("இந்த மனநிலைக்கான முடிவில் voice signal-மும் பாதுகாப்பாக கருதப்பட்டது.")
            else:
                st.caption("Voice signal also considered with safety guardrails.")

    st.session_state.messages.append({"role": "assistant", "content": assistant_text})
    if st.session_state.save_chat_history:
        insert_chat_message(
            session_id=st.session_state.session_id,
            role="assistant",
            content=assistant_text,
            lang=lang,
            mood=mood,
        )


def maybe_process_voice_input() -> None:
    """
    Voice input interface using Whisper for Tamil + English speech-to-text.
    """
    st.subheader(" Voice Input")
    st.caption("Speak in Tamil or English and we'll transcribe it to text.")
    speech_lang = st.selectbox(
        "Speech language",
        options=["Auto", "Tamil", "English"],
        index=0,
        help="Select Tamil for better Tamil voice-to-text accuracy.",
    )
    show_voice_diagnostics = st.checkbox(
        "Show voice diagnostics (for calibration)",
        value=False,
        help="Use this when testing slow/normal/noisy samples to tune thresholds safely.",
    )

    voice_thresholds = get_voice_thresholds()

    col1, col2 = st.columns([3, 1])
    with col1:
        audio_blob = st.audio_input("Tap mic to record (click again to stop)")
    with col2:
        if st.button("Clear Recording"):
            st.rerun()

    if not audio_blob:
        st.info(" Use the microphone above to record your message in Tamil or English.")
        return

    speech_lang_map = {"Auto": "auto", "Tamil": "ta", "English": "en"}
    language_hint = speech_lang_map.get(speech_lang, "auto")

    with st.spinner(" Transcribing your voice..."):
        success, text, detected_lang = transcribe_audio(audio_blob, language_hint=language_hint)

    if success:
        st.success(f" Transcribed ({detected_lang.upper() if detected_lang != 'unknown' else 'Unknown language'})")
        st.markdown(f"> *\"{text}\"*")

        voice_analysis = analyze_voice_signals(audio_blob, text, thresholds=voice_thresholds)
        if voice_analysis.get("usable"):
            confidence = float(voice_analysis.get("confidence", 0.0))
            st.caption(f"Voice confidence: {int(confidence * 100)}% (used conservatively to reduce false detection).")
        else:
            issue = voice_analysis.get("quality_issue") or voice_analysis.get("parse_issue")
            if issue:
                st.caption("Voice quality was low, so mood relies mainly on text to avoid false detection.")
        
        if show_voice_diagnostics:
            with st.expander("Voice diagnostics", expanded=True):
                st.write(
                    {
                        "duration_sec": round(float(voice_analysis.get("duration_sec", 0.0)), 2),
                        "words_per_min": round(float(voice_analysis.get("words_per_min") or 0.0), 1),
                        "pause_ratio": round(float(voice_analysis.get("pause_ratio") or 0.0), 3),
                        "energy_var": round(float(voice_analysis.get("energy_var") or 0.0), 3),
                        "stress_cues": int(voice_analysis.get("stress_cues", 0)),
                        "calm_cues": int(voice_analysis.get("calm_cues", 0)),
                        "confidence": round(float(voice_analysis.get("confidence", 0.0)), 3),
                        "usable": bool(voice_analysis.get("usable", False)),
                        "quality_issue": voice_analysis.get("quality_issue"),
                        "parse_issue": voice_analysis.get("parse_issue"),
                    }
                )
                st.caption(
                    "Safety rule: slow speaking alone should not create Stress/Anxiety. "
                    "Upgrade happens only with multiple stress cues and enough confidence."
                )

        if st.button(" Send this message", key="voice_send"):
            process_user_message(
                text,
                voice_analysis=voice_analysis,
                voice_thresholds=voice_thresholds,
            )
    else:
        st.error(f" {text}")
        st.caption(
            "Tips: Speak clearly, reduce background noise, and ensure microphone is working."
        )


def main() -> None:
    setup_page()
    init_db()
    init_session_state()

    st.markdown(f'<div class="mana-title">{APP_TITLE}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="privacy-note">{get_privacy_note()}</div>', unsafe_allow_html=True)

    render_sidebar()
    render_chat_history()

    # Chat input or voice toggle
    col1, col2 = st.columns([5, 1])
    with col1:
        user_text = st.chat_input("Share what you are feeling...")
        if user_text:
            process_user_message(user_text)

    with col2:
        use_voice = st.checkbox("", help="Use voice input", label_visibility="collapsed")

    # Voice input section (optional)
    if use_voice:
        st.divider()
        maybe_process_voice_input()


if __name__ == "__main__":
    main()