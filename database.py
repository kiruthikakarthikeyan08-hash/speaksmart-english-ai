"""SQLite persistence: profiles, XP, streaks, history and weak words."""
import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Iterator

DB_PATH = Path(__file__).with_name("speaksmart.db")


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """Open a connection, commit on success and always close."""
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        with con:
            yield con
    finally:
        con.close()


def init_db() -> None:
    """Create tables if they do not exist."""
    with connect() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY, language TEXT,
            level TEXT, xp INTEGER DEFAULT 0, streak INTEGER DEFAULT 0, last_day TEXT);
        CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, username TEXT,
            topic TEXT, score INTEGER, day TEXT);
        CREATE TABLE IF NOT EXISTS weak_words(username TEXT, word TEXT,
            misses INTEGER DEFAULT 1, PRIMARY KEY(username, word));
        """)


def list_users() -> list[str]:
    """Return all usernames."""
    with connect() as con:
        return [r[0] for r in con.execute("SELECT username FROM users ORDER BY 1")]


def get_user(name: str) -> dict:
    """Fetch a profile, creating it on first use. A lapsed streak reads as 0."""
    with connect() as con:
        con.execute("INSERT OR IGNORE INTO users(username,language,level) VALUES(?,?,?)",
                    (name, "English Only", "A1 - Beginner"))
        user = dict(con.execute("SELECT * FROM users WHERE username=?", (name,)).fetchone())
    if user["last_day"] not in {str(date.today()), str(date.today() - timedelta(1))}:
        user["streak"] = 0
    return user


def save_prefs(name: str, language: str, level: str) -> None:
    """Save support language and CEFR level."""
    with connect() as con:
        con.execute("UPDATE users SET language=?, level=? WHERE username=?",
                    (language, level, name))


def add_xp(name: str, points: int) -> None:
    """Add XP to a user."""
    with connect() as con:
        con.execute("UPDATE users SET xp=xp+? WHERE username=?", (points, name))


def complete_lesson(name: str, topic: str, score: int) -> None:
    """Record a lesson, award the 25 XP bonus and update the streak."""
    today = str(date.today())
    user = get_user(name)
    streak = user["streak"] if user["last_day"] == today else user["streak"] + 1
    with connect() as con:
        con.execute("UPDATE users SET xp=xp+25, streak=?, last_day=? WHERE username=?",
                    (streak, today, name))
        con.execute("INSERT INTO history(username,topic,score,day) VALUES(?,?,?,?)",
                    (name, topic, score, today))


def get_history(name: str, limit: int = 5) -> list[dict]:
    """Return recent lessons, newest first."""
    with connect() as con:
        rows = con.execute("SELECT day,topic,score FROM history WHERE username=? "
                           "ORDER BY id DESC LIMIT ?", (name, limit))
        return [dict(r) for r in rows]


def add_weak(name: str, word: str) -> None:
    """Log a missed word or phrase."""
    word = word.strip().lower()
    if word:
        with connect() as con:
            con.execute("INSERT INTO weak_words(username,word) VALUES(?,?) ON CONFLICT"
                        "(username,word) DO UPDATE SET misses=misses+1", (name, word))


def remove_weak(name: str, word: str) -> None:
    """Remove a word the user has now mastered."""
    with connect() as con:
        con.execute("DELETE FROM weak_words WHERE username=? AND word=?",
                    (name, word.strip().lower()))


def get_weak(name: str, limit: int = 20) -> list[str]:
    """Return the most frequently missed words."""
    with connect() as con:
        rows = con.execute("SELECT word FROM weak_words WHERE username=? "
                           "ORDER BY misses DESC LIMIT ?", (name, limit))
        return [r[0] for r in rows]
