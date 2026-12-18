"""Правила игр на двоих: «Дуэль», «Мини-мафия», «Четыре в ряд». Без Telegram.

У каждой игры одинаковый набор для оболочки бота:
    pending()  — какие игроки (0/1) должны сейчас сделать ход;
    over       — игра закончена;
    winner     — индекс победителя (0/1) или None при ничьей;
    forfeit(p) — игрок p сдался или не успел.
"""
from __future__ import annotations

import random

# ------------------------------------------------------------------ Дуэль


class Duel:
    """Револьверная дуэль: каждый ход оба тайно выбирают выстрел, блок или перезарядку."""

    HP = 3
    MAX_BULLETS = 3
    MAX_BLOCKS = 2   # подряд
    MAX_ROUNDS = 20

    def __init__(self) -> None:
        self.hp = [self.HP, self.HP]
        self.bullets = [0, 0]
        self.blocks = [0, 0]
        self.round = 1
        self.choice: list[str | None] = [None, None]
        self.last: dict | None = None
        self.over = False
        self.winner: int | None = None

    def legal(self, p: int) -> list[str]:
        moves = []
        if self.bullets[p] > 0:
            moves.append("shoot")
        if self.blocks[p] < self.MAX_BLOCKS:
            moves.append("block")
        if self.bullets[p] < self.MAX_BULLETS:
            moves.append("reload")
        return moves

    def pending(self) -> list[int]:
        return [] if self.over else [p for p in (0, 1) if self.choice[p] is None]

    def choose(self, p: int, move: str) -> str | None:
        if self.over:
            return "Партия уже закончена"
        if self.choice[p] is not None:
            return "Ход уже сделан"
        if move not in self.legal(p):
            return "Так сейчас нельзя"
        self.choice[p] = move
        return None

    def ready(self) -> bool:
        return not self.over and None not in self.choice

    def resolve(self) -> dict:
        """Разыгрывает раунд, когда оба выбрали. Возвращает итог раунда."""
        assert self.ready()
        moves = (self.choice[0], self.choice[1])
        dmg = [0, 0]
        for p in (0, 1):
            if moves[p] == "shoot":
                self.bullets[p] -= 1
                if moves[1 - p] != "block":
                    dmg[1 - p] += 1
        for p in (0, 1):
            if moves[p] == "reload":
                self.bullets[p] = min(self.MAX_BULLETS, self.bullets[p] + 1)
            self.blocks[p] = self.blocks[p] + 1 if moves[p] == "block" else 0
            self.hp[p] -= dmg[p]
        self.last = {"moves": moves, "dmg": dmg, "round": self.round}
        self.round += 1
        self.choice = [None, None]
        if self.hp[0] <= 0 or self.hp[1] <= 0:
            self.over = True
            self.winner = None if (self.hp[0] <= 0 and self.hp[1] <= 0) else (0 if self.hp[1] <= 0 else 1)
        elif self.round > self.MAX_ROUNDS:
            self.over = True
            self.winner = None if self.hp[0] == self.hp[1] else (0 if self.hp[0] > self.hp[1] else 1)
        return self.last

    def forfeit(self, p: int | None) -> None:
        self.over = True
        self.winner = None if p is None else 1 - p


# ------------------------------------------------------------------ Мини-мафия

HOUSES = 8
KILLS_TO_WIN = 5
ARRESTS = 3
MAX_DAYS = 8


def dist(a: int, b: int) -> int:
    d = abs(a - b) % HOUSES
    return min(d, HOUSES - d)


class MiniMafia:
    """Мафия прячется в кольце из восьми домов, комиссар её ищет.

    Скрыто только положение мафии. Всё остальное (убийства, опросы, аресты) видят оба.
    Бот ведёт для комиссара список домов, где мафия может быть по открытым данным.
    """

    def __init__(self, mafia: int) -> None:
        self.mafia = mafia            # индекс игрока-мафии
        self.det = 1 - mafia
        self.phase = "hide"           # hide -> kill -> move -> day -> kill ...
        self.pos: int | None = None
        self.dead: set[int] = set()
        self.possible: set[int] = set(range(HOUSES))
        self.kills = 0
        self.arrests = ARRESTS
        self.day = 1
        self.log: list[str] = []
        self.over = False
        self.winner: int | None = None
        self.reason = ""

    # -------- служебное
    def pending(self) -> list[int]:
        if self.over:
            return []
        return [self.mafia] if self.phase in ("hide", "kill", "move") else [self.det]

    def reach(self) -> list[int]:
        """Дома, где мафия может убить жителя этой ночью."""
        if self.pos is None:
            return []
        return [h for h in range(HOUSES) if dist(h, self.pos) <= 1 and h not in self.dead]

    def _say(self, text: str) -> None:
        self.log.append(text)

    def _finish(self, winner: int, reason: str) -> None:
        self.over = True
        self.winner = winner
        self.reason = reason
        self.phase = "over"

    # -------- ночь мафии
    def hide(self, h: int) -> str | None:
        if self.phase != "hide":
            return "Сейчас нельзя"
        if not 0 <= h < HOUSES:
            return "Нет такого дома"
        self.pos = h
        self.phase = "kill"
        self._say("Город засыпает. Мафия заняла укрытие.")
        return None

    def kill(self, target: int | None) -> str | None:
        if self.phase != "kill":
            return "Сейчас нельзя"
        if target is None:
            self._say(f"Ночь {self.day}: тихо, никто не пострадал.")
        else:
            if target not in self.reach():
                return "Туда не дотянуться"
            self.dead.add(target)
            self.kills += 1
            self.possible = {p for p in self.possible if dist(p, target) <= 1}
            self._say(f"Ночь {self.day}: найден труп в доме {target + 1}.")
            if self.kills >= KILLS_TO_WIN:
                self._finish(self.mafia, f"Мафия убила {KILLS_TO_WIN} жителей.")
                return None
        self.phase = "move"
        return None

    def move(self, delta: int) -> str | None:
        if self.phase != "move":
            return "Сейчас нельзя"
        if delta not in (-1, 0, 1):
            return "Так нельзя"
        self.pos = (self.pos + delta) % HOUSES
        self.possible = {q for q in range(HOUSES) if any(dist(q, p) <= 1 for p in self.possible)}
        self.phase = "day"
        return None

    # -------- день комиссара
    def interrogate(self, y: int) -> str | None:
        if self.phase != "day":
            return "Сейчас нельзя"
        if not 0 <= y < HOUSES:
            return "Нет такого дома"
        noisy = dist(self.pos, y) <= 1
        if noisy:
            self.possible = {p for p in self.possible if dist(p, y) <= 1}
        else:
            self.possible = {p for p in self.possible if dist(p, y) >= 2}
        self._say(f"День {self.day}: опрос дома {y + 1} — {'шумно, мафия рядом' if noisy else 'тихо'}.")
        self._next_day()
        return None

    def arrest(self, y: int) -> str | None:
        if self.phase != "day":
            return "Сейчас нельзя"
        if not 0 <= y < HOUSES:
            return "Нет такого дома"
        if self.pos == y:
            self._say(f"День {self.day}: арест в доме {y + 1} — мафия взята!")
            self._finish(self.det, "Комиссар арестовал мафию.")
            return None
        self.arrests -= 1
        self.possible.discard(y)
        self._say(f"День {self.day}: арест в доме {y + 1} — пусто. Ордеров осталось: {self.arrests}.")
        if self.arrests <= 0:
            self._finish(self.mafia, "У комиссара кончились ордера.")
            return None
        self._next_day()
        return None

    def _next_day(self) -> None:
        self.day += 1
        if self.day > MAX_DAYS:
            self._finish(self.det, f"Мафия не успела убить {KILLS_TO_WIN} жителей за {MAX_DAYS} суток.")
        else:
            self.phase = "kill"

    def forfeit(self, p: int | None) -> None:
        self.over = True
        self.winner = None if p is None else 1 - p
        self.phase = "over"
        self.reason = "Соперник сдался или не ответил."


# ------------------------------------------------------------------ Четыре в ряд


class Connect4:
    ROWS, COLS = 6, 7

    def __init__(self, first: int = 0) -> None:
        self.grid: list[list[int | None]] = [[None] * self.COLS for _ in range(self.ROWS)]
        self.turn = first
        self.over = False
        self.winner: int | None = None
        self.win_cells: list[tuple[int, int]] = []
        self.last: tuple[int, int] | None = None

    def pending(self) -> list[int]:
        return [] if self.over else [self.turn]

    def free(self, col: int) -> bool:
        return self.grid[0][col] is None

    def drop(self, p: int, col: int) -> str | None:
        if self.over:
            return "Партия уже закончена"
        if p != self.turn:
            return "Сейчас ход соперника"
        if not 0 <= col < self.COLS:
            return "Нет такой колонки"
        if not self.free(col):
            return "Колонка заполнена"
        row = max(r for r in range(self.ROWS) if self.grid[r][col] is None)
        self.grid[row][col] = p
        self.last = (row, col)
        cells = self._win_from(row, col, p)
        if cells:
            self.over, self.winner, self.win_cells = True, p, cells
        elif all(self.grid[0][c] is not None for c in range(self.COLS)):
            self.over, self.winner = True, None
        else:
            self.turn = 1 - p
        return None

    def _win_from(self, r: int, c: int, p: int) -> list[tuple[int, int]]:
        for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
            line = [(r, c)]
            for sign in (1, -1):
                rr, cc = r + dr * sign, c + dc * sign
                while 0 <= rr < self.ROWS and 0 <= cc < self.COLS and self.grid[rr][cc] == p:
                    line.append((rr, cc))
                    rr, cc = rr + dr * sign, cc + dc * sign
            if len(line) >= 4:
                return line
        return []

    def forfeit(self, p: int | None) -> None:
        self.over = True
        self.winner = None if p is None else 1 - p


# ------------------------------------------------------------------ каталог игр

GAMES = {
    "mafia": ("🕵️ Мини-мафия", "Мафия против комиссара: прятки по кольцу из восьми домов."),
    "duel": ("🔫 Дуэль", "Выстрел, блок или перезарядка: оба выбирают тайно."),
    "c4": ("🔴 Четыре в ряд", "Классика: собери четыре фишки в линию."),
}


def new_state(game: str, swap: int = 0):
    """Новое состояние игры. swap меняется при реванше, чтобы роли и первый ход чередовались."""
    if game == "duel":
        return Duel()
    if game == "mafia":
        return MiniMafia(mafia=swap % 2)
    if game == "c4":
        return Connect4(first=swap % 2)
    raise ValueError(game)
