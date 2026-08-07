import io
import os
import wave
from typing import Dict, Optional, Tuple

import numpy as np


DEFAULT_THRESHOLDS = {
    "min_duration_sec": 1.2,
    "min_mean_rms": 0.0035,
    "usable_confidence": 0.65,
    "blend_min_confidence": 0.75,
    "stress_min_wpm": 165.0,
    "stress_max_pause_ratio": 0.12,
    "stress_min_energy_var": 0.60,
    "calm_max_wpm": 90.0,
    "calm_min_pause_ratio": 0.32,
    "calm_max_energy_var": 0.36,
    "min_stress_cues_for_upgrade": 2,
    "min_calm_cues_for_downgrade": 2,
}



def _env_float(name: str, default_value: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default_value
    try:
        return float(raw)
    except ValueError:
        return default_value


def _env_int(name: str, default_value: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default_value
    try:
        return int(raw)
    except ValueError:
        return default_value


def get_voice_thresholds() -> Dict[str, float]:
    return {
        "min_duration_sec": _env_float("VOICE_MIN_DURATION_SEC", DEFAULT_THRESHOLDS["min_duration_sec"]),
        "min_mean_rms": _env_float("VOICE_MIN_MEAN_RMS", DEFAULT_THRESHOLDS["min_mean_rms"]),
        "usable_confidence": _env_float("VOICE_USABLE_CONFIDENCE", DEFAULT_THRESHOLDS["usable_confidence"]),
        "blend_min_confidence": _env_float(
            "VOICE_BLEND_MIN_CONFIDENCE", DEFAULT_THRESHOLDS["blend_min_confidence"]
        ),
        "stress_min_wpm": _env_float("VOICE_STRESS_MIN_WPM", DEFAULT_THRESHOLDS["stress_min_wpm"]),
        "stress_max_pause_ratio": _env_float(
            "VOICE_STRESS_MAX_PAUSE_RATIO", DEFAULT_THRESHOLDS["stress_max_pause_ratio"]
        ),
        "stress_min_energy_var": _env_float(
            "VOICE_STRESS_MIN_ENERGY_VAR", DEFAULT_THRESHOLDS["stress_min_energy_var"]
        ),
        "calm_max_wpm": _env_float("VOICE_CALM_MAX_WPM", DEFAULT_THRESHOLDS["calm_max_wpm"]),
        "calm_min_pause_ratio": _env_float(
            "VOICE_CALM_MIN_PAUSE_RATIO", DEFAULT_THRESHOLDS["calm_min_pause_ratio"]
        ),
        "calm_max_energy_var": _env_float(
            "VOICE_CALM_MAX_ENERGY_VAR", DEFAULT_THRESHOLDS["calm_max_energy_var"]
        ),
        "min_stress_cues_for_upgrade": _env_int(
            "VOICE_MIN_STRESS_CUES_FOR_UPGRADE", DEFAULT_THRESHOLDS["min_stress_cues_for_upgrade"]
        ),
        "min_calm_cues_for_downgrade": _env_int(
            "VOICE_MIN_CALM_CUES_FOR_DOWNGRADE", DEFAULT_THRESHOLDS["min_calm_cues_for_downgrade"]
        ),
    }


def _safe_word_count(text: str) -> int:
    if not text or not text.strip():
        return 0
    return len([token for token in text.strip().split() if token])


def _read_wav_mono(audio_obj) -> Tuple[Optional[np.ndarray], Optional[int], Optional[str]]:
    try:
        if hasattr(audio_obj, "getvalue"):
            raw_bytes = audio_obj.getvalue()
        elif isinstance(audio_obj, (bytes, bytearray)):
            raw_bytes = bytes(audio_obj)
        else:
            return None, None, "unsupported_audio_object"

        with wave.open(io.BytesIO(raw_bytes), "rb") as wav_file:
            sample_rate = wav_file.getframerate()
            channels = wav_file.getnchannels()
            sampwidth = wav_file.getsampwidth()
            frame_count = wav_file.getnframes()
            pcm_bytes = wav_file.readframes(frame_count)

        if sample_rate <= 0 or frame_count <= 0:
            return None, None, "empty_audio"

        if sampwidth == 2:
            dtype = np.int16
            norm = 32768.0
        elif sampwidth == 4:
            dtype = np.int32
            norm = 2147483648.0
        elif sampwidth == 1:
            dtype = np.uint8
            norm = 128.0
        else:
            return None, None, "unsupported_sample_width"

        audio = np.frombuffer(pcm_bytes, dtype=dtype)
        if audio.size == 0:
            return None, None, "empty_audio"

        if sampwidth == 1:
            audio = (audio.astype(np.float32) - 128.0) / norm
        else:
            audio = audio.astype(np.float32) / norm

        if channels > 1:
            audio = audio.reshape(-1, channels).mean(axis=1)

        return audio, sample_rate, None
    except wave.Error:
        return None, None, "invalid_wav_format"
    except Exception:
        return None, None, "audio_parse_error"


def analyze_voice_signals(audio_obj, transcript_text: str, thresholds: Optional[Dict[str, float]] = None) -> Dict[str, object]:
    """
    Analyze lightweight voice signals from WAV audio.

    Design goals:
    - Never classify distress from one cue alone (especially slow speech).
    - Avoid false positives when mic quality is poor or speech is very short.
    - Return confidence and caution flags for downstream safe fusion.
    """
    cfg = thresholds or get_voice_thresholds()
    audio, sample_rate, parse_issue = _read_wav_mono(audio_obj)

    result: Dict[str, object] = {
        "usable": False,
        "confidence": 0.0,
        "parse_issue": parse_issue,
        "duration_sec": 0.0,
        "words_per_min": None,
        "pause_ratio": None,
        "energy_var": None,
        "stress_cues": 0,
        "calm_cues": 0,
        "quality_issue": None,
    }

    if audio is None or sample_rate is None:
        return result

    duration_sec = float(len(audio) / sample_rate)
    result["duration_sec"] = duration_sec
    if duration_sec < float(cfg["min_duration_sec"]):
        result["quality_issue"] = "too_short"
        return result

    words = _safe_word_count(transcript_text)
    duration_min = max(duration_sec / 60.0, 1e-6)
    words_per_min = words / duration_min if words > 0 else 0.0
    result["words_per_min"] = float(words_per_min)

    frame_len = max(int(sample_rate * 0.03), 1)
    frame_count = len(audio) // frame_len
    if frame_count < 8:
        result["quality_issue"] = "insufficient_frames"
        return result

    clipped = audio[: frame_count * frame_len]
    frames = clipped.reshape(frame_count, frame_len)
    rms = np.sqrt(np.mean(np.square(frames), axis=1) + 1e-10)

    silence_threshold = max(float(np.percentile(rms, 15)) * 1.6, 0.005)
    pause_ratio = float(np.mean(rms < silence_threshold))
    mean_rms = float(np.mean(rms))
    std_rms = float(np.std(rms))
    energy_var = float(std_rms / (mean_rms + 1e-9))

    result["pause_ratio"] = pause_ratio
    result["energy_var"] = energy_var

    if mean_rms < float(cfg["min_mean_rms"]):
        result["quality_issue"] = "very_low_volume"
        return result

    confidence = 0.55
    if duration_sec >= 3.0:
        confidence += 0.2
    if words >= 4:
        confidence += 0.15
    if result["quality_issue"] is None:
        confidence += 0.1
    result["confidence"] = float(min(confidence, 1.0))
    result["usable"] = result["confidence"] >= float(cfg["usable_confidence"])

    stress_cues = 0
    calm_cues = 0

    if words_per_min >= float(cfg["stress_min_wpm"]):
        stress_cues += 1
    if pause_ratio <= float(cfg["stress_max_pause_ratio"]):
        stress_cues += 1
    if energy_var >= float(cfg["stress_min_energy_var"]):
        stress_cues += 1

    if words_per_min <= float(cfg["calm_max_wpm"]):
        calm_cues += 1
    if pause_ratio >= float(cfg["calm_min_pause_ratio"]):
        calm_cues += 1
    if energy_var <= float(cfg["calm_max_energy_var"]):
        calm_cues += 1

    result["stress_cues"] = stress_cues
    result["calm_cues"] = calm_cues
    return result


def blend_mood_with_voice_signals(
    base_mood: str,
    voice_analysis: Optional[Dict[str, object]],
    thresholds: Optional[Dict[str, float]] = None,
) -> Tuple[str, str]:
    """
    Conservatively blend voice cues with text mood.

    Safety rule: slow speaking alone MUST NOT trigger distress labels.
    """
    cfg = thresholds or get_voice_thresholds()

    if not voice_analysis:
        return base_mood, ""

    if not voice_analysis.get("usable"):
        return base_mood, ""

    confidence = float(voice_analysis.get("confidence", 0.0))
    if confidence < float(cfg["blend_min_confidence"]):
        return base_mood, ""

    stress_cues = int(voice_analysis.get("stress_cues", 0))
    calm_cues = int(voice_analysis.get("calm_cues", 0))

    if (
        base_mood in {"Neutral", "Happy"}
        and stress_cues >= int(cfg["min_stress_cues_for_upgrade"])
        and calm_cues == 0
    ):
        if stress_cues >= 3:
            return "Stress", "voice_high_arousal"
        return "Anxiety", "voice_tension_pattern"

    if (
        base_mood in {"Stress", "Anxiety"}
        and calm_cues >= int(cfg["min_calm_cues_for_downgrade"])
        and stress_cues == 0
    ):
        return "Neutral", "voice_calm_pattern"

    return base_mood, ""
