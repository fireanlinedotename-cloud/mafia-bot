"""Настройки чатов (SQLite): админ меняет параметры игры командой /settings."""
from __future__ import annotations

import json
import sqlite3
import threading

import keeper
import relay

# /relay для связи в 3D-играх подключается вместе с /app/ (см. relay.py)
relay.install()
# сообщения «Смотрителя» в личку и /keeper (см. keeper.py)
keeper.install()


class ChatSettings:
    def __init__(self, path: str, defaults: dict) -> None:
        self.defaults = dict(defaults)
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock, self._conn:
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS chat_settings (chat_id INTEGER PRIMARY KEY, data TEXT NOT NULL)"
            )

    def get(self, chat_id: int) -> dict:
        """Настройки чата: сохранённые значения поверх значений по умолчанию."""
        with self._lock:
            row = self._conn.execute(
                "SELECT data FROM chat_settings WHERE chat_id = ?", (chat_id,)
            ).fetchone()
        data = dict(self.defaults)
        if row:
            try:
                saved = json.loads(row[0])
            except ValueError:
                saved = {}
            for key, value in saved.items():
                if key in self.defaults and isinstance(value, type(self.defaults[key])):
                    data[key] = value
        return data

    def save(self, chat_id: int, data: dict) -> None:
        payload = json.dumps({k: data[k] for k in self.defaults if k in data})
        with self._lock, self._conn:
            self._conn.execute(
                """INSERT INTO chat_settings (chat_id, data) VALUES (?, ?)
                   ON CONFLICT(chat_id) DO UPDATE SET data = excluded.data""",
                (chat_id, payload),
            )
