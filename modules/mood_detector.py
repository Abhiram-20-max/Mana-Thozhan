from functools import lru_cache

import numpy as np
import torch
from transformers import AutoModel, AutoTokenizer, pipeline

EN_TO_MOOD = {
    "joy": "Happy",
    "love": "Happy",
    "anger": "Stress",
    "fear": "Anxiety",
    "sadness": "Sadness",
    "surprise": "Neutral",
}

TAMIL_SEEDS = {
    "Stress": [
        "எனக்கு படிப்பு அழுத்தம் அதிகமாக இருக்கிறது",
        "தலைக்கு மிகவும் அழுத்தமாக உள்ளது",
    ],
    "Anxiety": [
        "எனக்கு பயமாக உள்ளது",
        "என்ன நடக்கும் என்று பதட்டமாக இருக்கிறது",
    ],
    "Sadness": [
        "நான் மிகவும் சோகமாக இருக்கிறேன்",
        "எனக்கு மனம் உடைந்தது போல இருக்கிறது",
    ],
    "Neutral": [
        "நான் சராசரியாக இருக்கிறேன்",
        "இன்று சாதாரண நாள்",
    ],
    "Happy": [
        "நான் இன்று மிகவும் சந்தோஷமாக இருக்கிறேன்",
        "எனக்கு நம்பிக்கை இருக்கிறது",
    ],
}


@lru_cache(maxsize=1)
def _get_en_emotion_pipeline():
    return pipeline(
        "text-classification",
        model="j-hartmann/emotion-english-distilroberta-base",
        top_k=None,
    )


@lru_cache(maxsize=1)
def _get_indicbert():
    tokenizer = AutoTokenizer.from_pretrained("ai4bharat/indic-bert")
    model = AutoModel.from_pretrained("ai4bharat/indic-bert")
    model.eval()
    return tokenizer, model


def _mean_pooling(last_hidden_state: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
    mask = attention_mask.unsqueeze(-1).expand(last_hidden_state.size()).float()
    sum_embeddings = torch.sum(last_hidden_state * mask, dim=1)
    sum_mask = torch.clamp(mask.sum(dim=1), min=1e-9)
    return sum_embeddings / sum_mask


def _encode_tamil_text(text: str) -> np.ndarray:
    tokenizer, model = _get_indicbert()
    encoded = tokenizer(text, return_tensors="pt", truncation=True, max_length=128)
    with torch.no_grad():
        output = model(**encoded)
    pooled = _mean_pooling(output.last_hidden_state, encoded["attention_mask"])
    return pooled[0].cpu().numpy()


@lru_cache(maxsize=1)
def _get_tamil_prototypes():
    prototypes = {}
    for mood, seed_list in TAMIL_SEEDS.items():
        vectors = [_encode_tamil_text(seed) for seed in seed_list]
        prototypes[mood] = np.mean(vectors, axis=0)
    return prototypes


def _cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    denom = (np.linalg.norm(vec_a) * np.linalg.norm(vec_b)) + 1e-9
    return float(np.dot(vec_a, vec_b) / denom)


def _detect_mood_tamil(text: str) -> str:
    try:
        text_vec = _encode_tamil_text(text)
        prototypes = _get_tamil_prototypes()
        best_mood = "Neutral"
        best_score = -1.0
        for mood, prototype in prototypes.items():
            score = _cosine_similarity(text_vec, prototype)
            if score > best_score:
                best_score = score
                best_mood = mood
        return best_mood
    except Exception:
        return "Neutral"


def _detect_mood_english(text: str) -> str:
    try:
        clf = _get_en_emotion_pipeline()
        result = clf(text)
        if isinstance(result, list) and result and isinstance(result[0], list):
            candidates = result[0]
        else:
            candidates = result if isinstance(result, list) else []

        if not candidates:
            return "Neutral"

        best = max(candidates, key=lambda item: item.get("score", 0.0))
        label = str(best.get("label", "")).lower()
        return EN_TO_MOOD.get(label, "Neutral")
    except Exception:
        return "Neutral"


def detect_mood(text: str, lang: str = "en") -> str:
    if not text or not text.strip():
        return "Neutral"

    if lang == "ta":
        return _detect_mood_tamil(text)

    return _detect_mood_english(text)