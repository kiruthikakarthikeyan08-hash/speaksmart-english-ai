"""SpeakSmart English AI: Streamlit entry point."""
import html
import sqlite3

import streamlit as st

import ai_engine as ai
import database as db
from utils import CSS, audio_bytes, banner, speak

LANGUAGES = ["English Only", "Tamil", "Hindi", "Telugu", "Spanish"]
LEVELS = ["A1 - Beginner", "A2 - Elementary", "B1 - Intermediate", "B2 - Upper-Intermediate"]
TOPICS = ["Self-Introduction & Small Talk", "Job Interview Prep", "Ordering at a Restaurant",
          "Office & Email English", "Travel & Airport", "Custom topic"]
SCENARIOS = {
    "HR Job Interview": "Welcome! Could you tell me about yourself?",
    "Doctor's Appointment": "Hello, what brings you in today?",
    "Coffee Shop Order": "Hi there! What can I get for you?",
    "Networking Event": "Hi, I don't think we've met. What do you do?"}
S = st.session_state


def new_quiz(topic: str, practice: bool = False) -> None:
    """Generate a lesson, or a practice quiz that refills hearts."""
    weak = db.get_weak(S.name, 3)
    with st.spinner("Building your exercises..."):
        exercises = ai.generate_lesson(topic, S.level, weak, practice)
    if practice and S.quiz and not S.quiz["practice"]:
        S.saved = S.quiz
    elif not practice:
        S.saved, S.hearts = None, 3
    S.lid += 1
    S.quiz = dict(ex=exercises, i=0, score=0, result=None, topic=topic,
                  practice=practice, done=False, id=S.lid)


def record(ex: dict, correct: bool, message: str, words: list[str]) -> None:
    """Apply XP, hearts and weak words, then redraw."""
    q = S.quiz
    if correct:
        q["score"] += 1
        db.add_xp(S.name, 15 if ex["type"] == "speaking_practice" else 10)
        if q["practice"]:
            db.remove_weak(S.name, ex["key_word"])
    else:
        if not q["practice"]:
            S.hearts -= 1
        for word in words:
            db.add_weak(S.name, word)
    q["result"] = (correct, message)
    st.rerun()


def advance() -> None:
    """Move to the next question, awarding completion once."""
    q = S.quiz
    q["result"] = None
    if q["i"] < 4:
        q["i"] += 1
        return
    q["done"] = True
    if not q["practice"]:
        db.complete_lesson(S.name, q["topic"], q["score"])
    elif q["score"] >= 3:
        S.hearts = 3


def lesson_tab() -> None:
    """Lesson picker and quiz loop."""
    topic = st.selectbox("Topic", TOPICS)
    if topic == "Custom topic":
        topic = st.text_input("Your topic").strip()
    if st.button("Generate New Lesson", type="primary", disabled=not topic):
        new_quiz(topic)
        st.rerun()
    q = S.quiz
    if not q:
        st.info("Pick a topic and generate your first lesson.")
        return
    if q["done"]:
        st.success(f"Finished! You scored {q['score']}/5.")
        if not q["practice"]:
            st.write("You earned a 25 XP completion bonus.")
        else:
            st.write("Hearts refilled." if q["score"] >= 3 else "Score 3/5 to refill hearts.")
            if S.saved and st.button("Return to lesson"):
                S.quiz, S.saved = S.saved, None
                st.rerun()
        return
    if S.hearts <= 0 and not q["practice"] and not q["result"]:
        st.error("Out of hearts. Use 'Practice Weak Words' in the sidebar to refill.")
        return

    i, ex, key = q["i"], q["ex"][q["i"]], f"{q['id']}_{q['i']}"
    kind = ex["type"]
    st.progress((i + 1) / 5, text=f"Question {i + 1} of 5")
    st.caption(kind.replace("_", " ").capitalize())
    st.markdown(f'<div class="card">{html.escape(ex["question"])}</div>', unsafe_allow_html=True)
    if kind != "speaking_practice":
        st.caption(f"Hint: {ex['hint']}")
    if st.button("🔊 Listen to Pronunciation", key="tts" + key):
        # Read the answer only after submission, so audio never gives it away
        reveal = q["result"] and kind != "multiple_choice" and kind != "fill_in_the_blank"
        text = ex["answer"] if reveal else ex["question"]
        if q["result"] and "___" in ex["question"]:
            text = ex["question"].replace("___", ex["answer"])
        speak(text.replace("___", "blank"), autoplay=True)

    if q["result"]:
        correct, message = q["result"]
        banner(message, correct)
        if st.button("Finish" if i == 4 else "Next", type="primary"):
            advance()
            st.rerun()
        return

    if kind == "speaking_practice":
        data = audio_bytes(st.audio_input("Record your voice", key="mic" + key))
        if st.button("Check my speaking", type="primary", key="go" + key):
            if not data:
                st.warning("Record the sentence first.")
                return
            with st.spinner("Listening..."):
                r = ai.evaluate_speech(data, ex["question"], S.language)
            message = (f"Score: {r.accuracy_score}/100\nYou said: {r.transcribed_text}\n"
                       f"AI Tutor: {r.pronunciation_feedback}")
            record(ex, r.is_accurate, message, r.missed_words or [ex["key_word"]])
        return

    if kind == "multiple_choice":
        given = st.radio("Choose one", ex["options"], index=None, key="a" + key)
    else:
        label = "Corrected sentence" if kind == "sentence_correction" else "Missing word"
        given = st.text_input(label, key="a" + key)
    if st.button("Check answer", type="primary", key="go" + key):
        if not (given or "").strip():
            st.warning("Enter an answer first.")
            return
        with st.spinner("Checking..."):
            r = ai.check_answer(ex, given, S.language)
        message = ("Correct! Well done." if r.is_correct else
                   f"Correct answer: {ex['answer']}\nAI Tutor: {r.explanation}")
        record(ex, r.is_correct, message, [ex["key_word"]])


def chat_tab() -> None:
    """Voice or text roleplay."""
    scenario = st.selectbox("Scenario", list(SCENARIOS))
    if S.scenario != scenario or st.button("Restart conversation"):
        S.scenario = scenario
        S.chat = [{"role": "assistant", "text": SCENARIOS[scenario]}]
    for n, msg in enumerate(S.chat):
        with st.chat_message(msg["role"]):
            st.write(msg["text"])
            if msg["role"] == "assistant":
                speak(msg["text"], autoplay=n == S.autoplay)
            if fix := msg.get("fix"):
                with st.expander("✨ Grammar & Fluency Upgrade"):
                    st.write(f"**Corrected:** {fix['corrected']}")
                    st.write(f"**More natural:** {fix['natural_phrasing']}")
                    st.write(fix["note"])
    S.autoplay = None
    recording = st.audio_input("Speak your reply", key=f"chatmic{S.mic}")
    send = st.button("Send recording", disabled=recording is None)
    text = st.chat_input("Or type your reply")
    data = audio_bytes(recording) if send else None
    if send and not data:
        st.warning("That recording is empty. Please try again.")
    if not (text or data):
        return
    with st.spinner("Thinking..."):
        r = ai.chat_reply(scenario, S.level, S.chat, text or "", None if text else data)
    said = text or r.user_transcript.strip()
    if not said:
        st.warning("I couldn't hear any speech. Please record again.")
        return
    S.chat += [{"role": "user", "text": said},
               {"role": "assistant", "text": r.reply, "fix": r.model_dump()}]
    S.autoplay = len(S.chat) - 1
    if data and not text:
        S.mic += 1
    st.rerun()


def sidebar() -> None:
    """Onboarding and gamification dashboard."""
    with st.sidebar:
        st.header("🦉 SpeakSmart")
        users = db.list_users()
        choice = st.selectbox("Profile", ["New user", *users], index=1 if users else 0)
        name = choice
        if choice == "New user":
            name = st.text_input("Username").strip()
            if not st.button("Create profile", disabled=not name):
                st.stop()
            db.get_user(name)
            st.rerun()
        if S.name != name:
            S.update(name=name, quiz=None, saved=None, hearts=3, scenario=None)
        user = db.get_user(name)
        S.language = st.selectbox("Native support language", LANGUAGES,
                                  LANGUAGES.index(user["language"]), key="lang" + name)
        S.level = st.selectbox("English level", LEVELS,
                               LEVELS.index(user["level"]), key="lvl" + name)
        db.save_prefs(name, S.language, S.level)
        st.markdown(f'<span class="badge">⭐ {user["xp"]} XP</span>'
                    f'<span class="badge">🔥 {user["streak"]} day streak</span>'
                    f'<span class="badge">{"❤️" * S.hearts or "💔"}</span>',
                    unsafe_allow_html=True)
        st.subheader("Weak Words Bank")
        st.write(", ".join(db.get_weak(name)) or "No weak words yet.")
        if st.button("Practice Weak Words"):
            new_quiz("Review of common mistakes", practice=True)
            st.rerun()
        with st.expander("Lesson history"):
            for row in db.get_history(name):
                st.write(f"{row['day']}: {row['topic']} ({row['score']}/5)")


def main() -> None:
    """Set up state and render the page."""
    st.set_page_config(page_title="SpeakSmart English AI", page_icon="🦉")
    st.markdown(CSS, unsafe_allow_html=True)
    for key, value in dict(name=None, quiz=None, saved=None, hearts=3, lid=0,
                           scenario=None, chat=[], mic=0, autoplay=None).items():
        S.setdefault(key, value)
    try:
        db.init_db()
        sidebar()
        st.title("SpeakSmart English AI")
        lessons, partner = st.tabs(["📚 Lessons", "🎙️ AI Speaking Partner"])
        for tab, render in ((lessons, lesson_tab), (partner, chat_tab)):
            with tab:
                try:
                    render()
                except ai.AIError as err:
                    st.error(str(err))
    except ai.AIError as err:
        st.error(str(err))
    except sqlite3.Error as err:
        st.error(f"Database problem: {err}. Close other copies of the app and retry.")


main()
