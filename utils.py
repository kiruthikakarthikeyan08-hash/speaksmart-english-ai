"""Text-to-speech, audio handling and UI helpers."""
import html
from io import BytesIO

import streamlit as st
from gtts import gTTS

CSS = """<style>
.card{border:2px solid #8884;border-bottom-width:5px;border-radius:18px;padding:22px;
      font-size:1.35rem;font-weight:700;margin:8px 0 14px}
.badge{background:#ffc800;color:#3c3c3c;border-radius:12px;padding:8px 12px;font-weight:800;
       display:inline-block;margin:0 6px 8px 0}
.banner{border-radius:14px;padding:14px 18px;margin:10px 0;color:#1f1f1f}
.good{background:#d7ffb8;border-left:8px solid #58cc02}
.bad{background:#ffdfe0;border-left:8px solid #ff4b4b}
.stButton button{border-radius:14px;border-bottom-width:4px;font-weight:800}
.stButton button[kind="primary"]{background:#58cc02;border-color:#46a302;color:#173300}
</style>"""


@st.cache_data(show_spinner=False, max_entries=200)
def _tts(text: str) -> bytes:
    buffer = BytesIO()
    gTTS(text=text, lang="en").write_to_fp(buffer)
    return buffer.getvalue()


def speak(text: str, autoplay: bool = False) -> None:
    """Play English audio, warning instead of crashing if gTTS fails."""
    try:
        st.audio(_tts(text), format="audio/mp3", autoplay=autoplay)
    except Exception:
        st.warning("Audio is unavailable. Check your internet connection.")


def audio_bytes(recording) -> bytes | None:
    """Return WAV bytes, or None for a missing or empty recording."""
    data = recording.getvalue() if recording else b""
    return data if len(data) > 1000 else None


def banner(text: str, good: bool) -> None:
    """Show a green or red feedback box."""
    safe = html.escape(text).replace("\n", "<br>")
    st.markdown(f'<div class="banner {"good" if good else "bad"}">{safe}</div>',
                unsafe_allow_html=True)
