# SpeakSmart English AI
A gamified English-learning app: AI lessons, speaking evaluation, tutor feedback and voice roleplay.

## Setup (Python 3.10+)
    python -m venv .venv
    .venv\Scripts\activate          # Windows
    source .venv/bin/activate       # macOS / Linux
    pip install -r requirements.txt
    copy .env.example .env          # macOS / Linux: cp .env.example .env

Put your key from Google AI Studio in `.env` as `GEMINI_API_KEY`. Never commit `.env`.

    streamlit run app.py

Allow microphone access when the browser asks (use `localhost` or HTTPS).

## Rules
- Text answer +10 XP, spoken answer +15 XP, lesson completion +25 XP.
- 3 hearts per lesson. Score 3/5 in Practice Weak Words to refill.

## Notes
- The model is set by `GEMINI_MODEL`; `gemini-2.5-flash` is deprecated.
- gTTS and Gemini both need internet. Voice recordings are sent to Google.
- Profiles have no passwords: this is for local use.
