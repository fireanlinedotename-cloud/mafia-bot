"""Статистика игроков в SQLite (стандартная библиотека, ничего ставить не нужно)."""
from __future__ import annotations

import sqlite3
import threading
from dataclasses import dataclass


@dataclass
class Row:
    user_id: int
    name: str
    games: int
    wins: int
    mafia_games: int
    mafia_wins: int

    @property
    def winrate(self) -> int:
        return round(100 * self.wins / self.games) if self.games else 0


class Stats:
    def __init__(self, path: str = "mafia.db") -> None:
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock, self._conn:
            self._conn.execute(
                """CREATE TABLE IF NOT EXISTS stats (
                       user_id INTEGER PRIMARY KEY,
                       name TEXT NOT NULL,
                       games INTEGER NOT NULL DEFAULT 0,
                       wins INTEGER NOT NULL DEFAULT 0,
                       mafia_games INTEGER NOT NULL DEFAULT 0,
                       mafia_wins INTEGER NOT NULL DEFAULT 0
                   )"""
            )

    def record_game(self, players: list[tuple[int, str, bool, bool]]) -> None:
        """players: (user_id, имя, был_мафией, победил)."""
        with self._lock, self._conn:
            for user_id, name, was_mafia, won in players:
                self._conn.execute(
                    """INSERT INTO stats (user_id, name, games, wins, mafia_games, mafia_wins)
                       VALUES (?, ?, 1, ?, ?, ?)
                       ON CONFLICT(user_id) DO UPDATE SET
                           name = excluded.name,
                           games = games + 1,
                           wins = wins + excluded.wins,
                           mafia_games = mafia_games + excluded.mafia_games,
                           mafia_wins = mafia_wins + excluded.mafia_wins""",
                    (user_id, name, int(won), int(was_mafia), int(was_mafia and won)),
                )

    def get(self, user_id: int) -> Row | None:
        with self._lock:
            cur = self._conn.execute(
                "SELECT user_id, name, games, wins, mafia_games, mafia_wins FROM stats WHERE user_id = ?",
                (user_id,),
            )
            row = cur.fetchone()
        return Row(*row) if row else None

    def top(self, limit: int = 10) -> list[Row]:
        with self._lock:
            cur = self._conn.execute(
                """SELECT user_id, name, games, wins, mafia_games, mafia_wins FROM stats
                   ORDER BY wins DESC, games ASC, user_id ASC LIMIT ?""",
                (limit,),
            )
            rows = cur.fetchall()
        return [Row(*r) for r in rows]
