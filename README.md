# Mana Thozhan – A Gen-AI Mental Health Chat Companion for College Students

Hackathon-ready multilingual mental health chatbot (Tamil + English) built with Streamlit, Gemini API, Transformers + IndicBERT, crisis detection, and SQLite mood tracking.

## 1) Folder Structure

```text
mana-thozhan/
├─ app.py
├─ requirements.txt
├─ .env.example
├─ mood_data.db                 # auto-created on first run
└─ modules/
   ├─ __init__.py
   ├─ ai_engine.py
   ├─ coping.py
   ├─ crisis_detector.py
   ├─ database.py
   ├─ language_utils.py
   └─ mood_detector.py
```

## 2) Quick Start (Local)

1. **Open terminal in project folder**
2. **Create virtual env (recommended)**

   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   ```

3. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

4. **Configure API keys**

   - Copy `.env.example` to `.env`
   - Add your key:

   ```env
   GEMINI_API_KEY=your_real_key
   HF_TOKEN=optional_hf_token
   ```

5. **Run app**

   ```bash
   streamlit run app.py
   ```

## 3) Gemini API Setup

1. Go to Google AI Studio.
2. Generate API key.
3. Put it in `.env` as `GEMINI_API_KEY`.
4. App uses Gemini (`gemini-1.5-flash`) as primary response model.

### LLaMA 3 Fallback

- If Gemini fails, app tries Hugging Face hosted LLaMA 3 (`meta-llama/Meta-Llama-3-8B-Instruct`) when `HF_TOKEN` is provided.
- If both fail, app returns a safe supportive fallback response.

## 4) Required Feature Coverage

- ChatGPT-style Streamlit chat interface
- Anonymous session (no login)
- Tamil + English language detection and same-language response
- Mood detection after every message
- Lightweight typing-pattern refinement (message timing + length only, no keystroke logging)
- Emotion labels: Stress, Anxiety, Sadness, Neutral, Happy
- Crisis keyword detection with Tele-MANAS 14416 escalation
- SQLite stores mood label, language, timestamp; chat text is stored only if user enables chat-history saving
- Sidebar mood dashboard with matplotlib
- Optional voice input with Whisper
- Conservative voice-signal refinement (pace/pauses/energy variation) with false-positive guardrails
- Privacy note in UI

## 5) Deployment

### A) Streamlit Cloud

1. Push this project to GitHub.
2. In Streamlit Cloud, create a new app from repo.
3. Set **Main file path** as `app.py`.
4. Add secrets in Streamlit Cloud settings:

   - `GEMINI_API_KEY`
   - `HF_TOKEN` (optional)

5. Deploy.

### B) Hugging Face Spaces (Streamlit)

1. Create a new Space with **SDK = Streamlit**.
2. Upload all project files.
3. In Space settings → Variables, add:

   - `GEMINI_API_KEY`
   - `HF_TOKEN` (optional)

4. Commit and run.

## 6) Notes for Low-End Laptop Stability

- English emotion model and IndicBERT load lazily and are cached.
- Whisper voice module is optional and guarded with try/except.
- If model download is slow initially, keep internet enabled for first run.

## 7) Privacy Statement

The app is anonymous and privacy-first:

- No login
- No personal profile storage
- Chat message storage is OFF by default
- If user enables consent toggle, messages are stored locally in SQLite on that device
- Mood labels + timestamps are stored in local SQLite for dashboard

## 8) Future Scope

- WhatsApp integration (official API + moderation layer)
- College portal integration for counselor handoff
- Personalized check-in reminders
- Counselor admin dashboard with consent-based analytics

## 9) Voice Mood Safety Notes

- Voice is first transcribed to text, then mood is detected from text.
- A lightweight voice-signal analyzer can refine mood only when audio confidence is high.
- Slow speaking alone does not trigger stress/anxiety labels.
- If audio quality is weak (too short/too quiet/parse issue), the app falls back to text-first mood inference.

### Calibration workflow (recommended)

1. Run the app and enable voice input.
2. Turn on **Show voice diagnostics (for calibration)**.
3. Record 3 sample types:
   - Normal calm speech
   - Naturally slow speech
   - Same speech with background noise
4. Verify diagnostics and outcomes:
   - Slow speech alone should not elevate to Stress/Anxiety.
   - Low-quality/noisy audio should show fallback behavior.
5. Tune thresholds in `.env` and restart app.

### Voice threshold environment variables

Use these optional variables in `.env` (defaults are safe and conservative):

- `VOICE_MIN_DURATION_SEC` (default `1.2`)
- `VOICE_MIN_MEAN_RMS` (default `0.0035`)
- `VOICE_USABLE_CONFIDENCE` (default `0.65`)
- `VOICE_BLEND_MIN_CONFIDENCE` (default `0.75`)
- `VOICE_STRESS_MIN_WPM` (default `165`)
- `VOICE_STRESS_MAX_PAUSE_RATIO` (default `0.12`)
- `VOICE_STRESS_MIN_ENERGY_VAR` (default `0.60`)
- `VOICE_CALM_MAX_WPM` (default `90`)
- `VOICE_CALM_MIN_PAUSE_RATIO` (default `0.32`)
- `VOICE_CALM_MAX_ENERGY_VAR` (default `0.36`)
- `VOICE_MIN_STRESS_CUES_FOR_UPGRADE` (default `2`)
- `VOICE_MIN_CALM_CUES_FOR_DOWNGRADE` (default `2`)
