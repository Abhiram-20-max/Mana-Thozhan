import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

DB_PATH = Path(__file__).resolve().parent.parent / "mood_data.db"


def init_db() -> None:
    connection = sqlite3.connect(DB_PATH)
    cursor = connection.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS mood_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            mood TEXT NOT NULL,
            lang TEXT NOT NULL
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            lang TEXT,
            mood TEXT
        )
        """
    )
    connection.commit()
    connection.close()


def insert_mood(mood: str, lang: str) -> None:
    connection = sqlite3.connect(DB_PATH)
    cursor = connection.cursor()
    cursor.execute(
        "INSERT INTO mood_history (timestamp, mood, lang) VALUES (?, ?, ?)",
        (datetime.now().isoformat(timespec="seconds"), mood, lang),
    )
    connection.commit()
    connection.close()


def load_mood_history(limit: int = 50) -> List[Tuple[str, str, str]]:
    connection = sqlite3.connect(DB_PATH)
    cursor = connection.cursor()
    cursor.execute(
        """
        SELECT timestamp, mood, lang
        FROM mood_history
        ORDER BY id DESC
        LIMIT ?
        """,
        (limit,),
    )
    rows = cursor.fetchall()
    connection.close()
    return list(reversed(rows))


def insert_chat_message(
    session_id: str,
    role: str,
    content: str,
    lang: Optional[str] = None,
    mood: Optional[str] = None,
) -> None:
    connection = sqlite3.connect(DB_PATH)
    cursor = connection.cursor()
    cursor.execute(
        """
        INSERT INTO chat_history (session_id, timestamp, role, content, lang, mood)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            session_id,
            datetime.now().isoformat(timespec="seconds"),
            role,
            content,
            lang,
            mood,
        ),
    )
    connection.commit()
    connection.close()