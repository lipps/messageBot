import logging
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Tuple

from .models import Message


class MessageRepository:
    def __init__(self, db_path: str):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                uid TEXT PRIMARY KEY,
                conversation TEXT,
                sender TEXT,
                content TEXT,
                timestamp TEXT,
                rule_name TEXT,
                keywords TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        self._conn.commit()

    def save_message(self, message: Message) -> None:
        keywords = ",".join(message.keywords)
        try:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO messages(uid, conversation, sender, content, timestamp, rule_name, keywords)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    message.uid,
                    message.conversation,
                    message.sender,
                    message.content,
                    message.timestamp.isoformat(),
                    message.rule_name,
                    keywords,
                ),
            )
            self._conn.commit()
        except sqlite3.Error as exc:
            logging.exception("Failed to save message %s: %s", message.uid, exc)

    def exists(self, uid: str) -> bool:
        cursor = self._conn.execute("SELECT 1 FROM messages WHERE uid = ? LIMIT 1", (uid,))
        return cursor.fetchone() is not None

    def recent_summary(self, hours: int = 24) -> List[Tuple[str, int]]:
        cutoff = datetime.now() - timedelta(hours=hours)
        cursor = self._conn.execute(
            """
            SELECT conversation, COUNT(*)
            FROM messages
            WHERE timestamp >= ?
            GROUP BY conversation
            ORDER BY COUNT(*) DESC
            """,
            (cutoff.isoformat(),),
        )
        return cursor.fetchall()
