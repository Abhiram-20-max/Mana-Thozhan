

import io
import os
import wave
from functools import lru_cache
from typing import Tuple

import numpy as np


@lru_cache(maxsize=1)
def _get_whisper_model(model_name: str):
    import whisper

    return whisper.load_model(model_name)


def _resolve_model_name() -> str:
    configured = os.getenv("WHISPER_MODEL", "base").strip().lower()
    allowed = {"tiny", "base", "small", "medium"}
    return configured if configured in allowed else "base"


def _normalize_lang(lang_code: str) -> str:
    mapping = {
        "ta": "ta",
        "tamil": "ta",
        "en": "en",
        "english": "en",
    }
    return mapping.get((lang_code or "").lower(), "en")


def _extract_bytes(audio_input) -> bytes:
    if audio_input is None:
        return b""

    if isinstance(audio_input, (bytes, bytearray)):
        return bytes(audio_input)

    if hasattr(audio_input, "getvalue"):
        return bytes(audio_input.getvalue())

    if hasattr(audio_input, "getbuffer"):
        return bytes(audio_input.getbuffer())

    return b""


def _wav_bytes_to_mono_16k_float32(raw_bytes: bytes) -> np.ndarray:
    with wave.open(io.BytesIO(raw_bytes), "rb") as wav_file:
        sample_rate = wav_file.getframerate()
        channels = wav_file.getnchannels()
        sample_width = wav_file.getsampwidth()
        frame_count = wav_file.getnframes()
        pcm_bytes = wav_file.readframes(frame_count)

    if sample_rate <= 0 or frame_count <= 0:
        return np.array([], dtype=np.float32)

    if sample_width == 2:
        audio = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0
    elif sample_width == 4:
        audio = np.frombuffer(pcm_bytes, dtype=np.int32).astype(np.float32) / 2147483648.0
    elif sample_width == 1:
        audio = (np.frombuffer(pcm_bytes, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    else:
        raise ValueError("Unsupported WAV sample width")

    if channels > 1:
        audio = audio.reshape(-1, channels).mean(axis=1)

    if sample_rate == 16000:
        return audio.astype(np.float32)

    duration_sec = len(audio) / float(sample_rate)
    target_len = max(int(round(duration_sec * 16000)), 1)

    old_times = np.linspace(0.0, duration_sec, num=len(audio), endpoint=False)
    new_times = np.linspace(0.0, duration_sec, num=target_len, endpoint=False)
    resampled = np.interp(new_times, old_times, audio)
    return resampled.astype(np.float32)


def transcribe_audio(audio_input, language_hint: str = "auto") -> Tuple[bool, str, str]:
    """
    Transcribe audio (Tamil/English) using Whisper.

    Args:
        audio_bytes: Raw audio file bytes from Streamlit audio input.

    Returns:
        (success: bool, text: str, lang: str)
        - success: True if transcription worked
        - text: Transcribed text (or error message if failed)
        - lang: Detected language ('en', 'ta', or 'unknown')
    """
    raw_bytes = _extract_bytes(audio_input)
    if not raw_bytes:
        return False, "No audio detected", "unknown"

    try:
        import whisper

        audio_16k = _wav_bytes_to_mono_16k_float32(raw_bytes)
        if audio_16k.size == 0:
            return False, "Audio is empty or unreadable. Please record again.", "unknown"

        model = _get_whisper_model(_resolve_model_name())

        forced_lang = None if language_hint == "auto" else language_hint
        detected_lang = "unknown"
        if forced_lang is None:
            mel = whisper.log_mel_spectrogram(whisper.pad_or_trim(audio_16k)).to(model.device)
            _, probs = model.detect_language(mel)
            detected_lang = _normalize_lang(max(probs, key=probs.get) if probs else "en")
            forced_lang = detected_lang

        decode_kwargs = {
            "language": forced_lang,
            "task": "transcribe",
            "temperature": 0.0,
            "beam_size": 3,
            "best_of": 3,
            "fp16": False,
            "condition_on_previous_text": False,
        }
        if forced_lang == "ta":
            decode_kwargs["initial_prompt"] = "இது தமிழ் பேச்சு. தமிழில் தெளிவாக எழுதவும்."

        result = model.transcribe(audio_16k, **decode_kwargs)

        text = (result.get("text", "") or "").strip()
        if detected_lang == "unknown":
            detected_lang = _normalize_lang(result.get("language", "en"))

        # Map Whisper language codes to our format
        lang = _normalize_lang(detected_lang)

        if not text:
            return False, "Could not detect clear speech. Please try again.", lang

        return True, text, lang

    except ImportError:
        return (
            False,
            "Whisper not installed. Voice input unavailable. "
            "(Run: pip install openai-whisper)",
            "unknown",
        )
    except wave.Error:
        return False, "Unsupported or invalid WAV audio format.", "unknown"
    except FileNotFoundError:
        return (
            False,
            "Audio backend file missing on system. Please reinstall dependencies.",
            "unknown",
        )
    except Exception as e:
        error_msg = f"Voice transcription error: {str(e)[:100]}"
        return False, error_msg, "unknown"
