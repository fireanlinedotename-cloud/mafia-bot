"""Простой соперник-бот для игр на двоих. Чистые функции без Telegram: выбирают ход по состоянию игры.

Каждая функция возвращает пару (действие, аргумент) в том же виде, в каком её присылают кнопки
(см. duels._apply), поэтому бот ходит через тот же код, что и человек, и не может сжульничать.
Бот видит только то, что видел бы игрок на его месте.
"""
from __future__ import annotations

import random

import twoplayer as tp

MOVE_CODES = {"shoot": "s", "block": "b", "reload": "r"}


def c4_move(s: tp.Connect4, me: int, rnd: random.Random = random) -> tuple[str, str]:
    """Выигрывает, если может; иначе блокирует чужую победу; не подставляет победный ход над собой."""
    cols = [c for c in range(s.COLS) if s.free(c)]

    def row(c: int) -> int:
        return max(r for r in range(s.ROWS) if s.grid[r][c] is None)

    for c in cols:
        if s._win_from(row(c), c, me):
            return "c", str(c)
    other = 1 - me
    for c in cols:
        if s._win_from(row(c), c, other):
            return "c", str(c)
    safe = [c for c in cols if row(c) == 0 or not s._win_from(row(c) - 1, c, other)]
    pool = safe or cols
    mid = s.COLS // 2
    return "c", str(min(pool, key=lambda c: abs(c - mid) + rnd.random() * 1.5))


def duel_move(s: tp.Duel, me: int, rnd: random.Random = random) -> tuple[str, str]:
    """Случайный выбор со смещением: стреляет, когда враг без пуль, блокирует, когда у него пули."""
    other = 1 - me
    legal = s.legal(me)
    if "shoot" in legal and s.blocks[other] >= s.MAX_BLOCKS:
        return "m", MOVE_CODES["shoot"]            # враг не может блокировать в этот раз
    weights = []
    for mv in legal:
        if mv == "shoot":
            w = 3.0 if s.bullets[other] == 0 else 2.0
        elif mv == "block":
            w = 3.0 if s.bullets[other] > 0 else 0.5
            if s.hp[me] == 1 and s.bullets[other] > 0:
                w = 5.0
        else:
            w = 3.0 if s.bullets[me] == 0 else (1.5 if s.bullets[me] < s.MAX_BULLETS else 1.0)
        weights.append(w)
    mv = rnd.choices(legal, weights)[0]
    return "m", MOVE_CODES[mv]


def mafia_move(s: tp.MiniMafia, me: int, rnd: random.Random = random) -> tuple[str, str]:
    if me == s.mafia:
        if s.phase == "hide":
            return "h", str(rnd.randrange(tp.HOUSES))
        if s.phase == "kill":
            reach = s.reach()
            if reach and rnd.random() < 0.75:
                return "k", str(rnd.choice(reach))
            return "k", "n"
        return "v", "0" if rnd.random() < 0.3 else rnd.choice("-+")
    # комиссар: опрашивает дом, который лучше всего делит список подозреваемых; арестует, когда их мало
    pos = sorted(s.possible)
    if len(pos) <= 2:
        return "a", str(rnd.choice(pos))
    best = max(range(tp.HOUSES),
               key=lambda y: min(sum(tp.dist(p, y) <= 1 for p in pos),
                                 sum(tp.dist(p, y) >= 2 for p in pos)) + rnd.random() * 0.1)
    return "q", str(best)


def choose(game: str, s, me: int, rnd: random.Random = random) -> tuple[str, str]:
    if game == "c4":
        return c4_move(s, me, rnd)
    if game == "duel":
        return duel_move(s, me, rnd)
    return mafia_move(s, me, rnd)
