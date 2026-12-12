"""Игровая логика «Мафии». Здесь нет ничего про Telegram — только правила.

Так игру легко тестировать и потом переносить в другие интерфейсы
(например, в Mini App).
"""
from __future__ import annotations

import asyncio
import random
from collections import Counter
from dataclasses import dataclass, field
from enum import Enum


class Role(str, Enum):
    CIVILIAN = "civilian"
    MAFIA = "mafia"
    COMMISSAR = "commissar"
    DOCTOR = "doctor"
    MANIAC = "maniac"
    LOVER = "lover"


class Phase(str, Enum):
    LOBBY = "lobby"
    NIGHT = "night"
    DAY = "day"
    VOTE = "vote"
    LAST = "last"  # «последний вздох» выбывшего игрока
    OVER = "over"


ROLE_TITLES = {
    Role.CIVILIAN: "👤 Мирный житель",
    Role.MAFIA: "🔫 Мафия",
    Role.COMMISSAR: "🕵️ Комиссар",
    Role.DOCTOR: "💉 Доктор",
    Role.MANIAC: "🔪 Маньяк",
    Role.LOVER: "💋 Любовница",
}


def roles_for(n: int, maniac_min: int = 8, lover_min: int = 9) -> list[Role]:
    """Набор ролей под число игроков.

    4–6 игроков: 1 мафия, комиссар, остальные мирные
    7–9 игроков: 2 мафии, комиссар, доктор, остальные мирные
    10+ игроков: 3 мафии, комиссар, доктор, остальные мирные
    От maniac_min игроков одного мирного заменяет маньяк, от lover_min — ещё одного любовница.
    """
    if n < 2:
        raise ValueError("Нужно минимум 2 игрока")
    mafia = 1 if n <= 6 else 2 if n <= 9 else 3
    commissar = 1 if n >= 3 else 0
    doctor = 1 if n >= 7 else 0
    maniac = 1 if n >= maniac_min else 0
    roles = [Role.MAFIA] * mafia + [Role.COMMISSAR] * commissar + [Role.DOCTOR] * doctor
    roles += [Role.MANIAC] * maniac
    roles += [Role.LOVER] * (1 if n >= lover_min else 0)
    roles += [Role.CIVILIAN] * (n - len(roles))
    return roles


@dataclass
class Player:
    id: int
    name: str
    role: Role = Role.CIVILIAN
    alive: bool = True


@dataclass
class Game:
    chat_id: int
    host_id: int
    soft_start: bool = False  # в первую ночь мафия никого не убивает
    maniac_min: int = 8  # с какого числа игроков в игре есть маньяк
    lover_min: int = 9  # с какого числа игроков в игре есть любовница
    night_seconds: int = 60
    day_seconds: int = 120
    vote_seconds: int = 45
    last_breath: bool = True  # «последний вздох» выбывшего
    players: dict[int, Player] = field(default_factory=dict)
    phase: Phase = Phase.LOBBY
    round: int = 0  # номер текущей ночи/дня
    token: int = 0  # меняется при каждой смене фазы, чтобы старые таймеры не срабатывали
    lobby_message_id: int | None = None
    vote_message_id: int | None = None
    day_message_id: int | None = None
    skip_votes: set[int] = field(default_factory=set)  # кто хочет сразу голосовать
    muted: set[int] = field(default_factory=set)  # кого бот заглушил в чате
    can_mute: bool = False
    last_player: int | None = None  # чьё «последнее слово» решается сейчас
    last_stage: str = ""  # "vote" — город решает, "write" — игрок пишет
    last_after: str = "night"  # что делать дальше: "discussion" или "night"
    last_votes: dict[int, bool] = field(default_factory=dict)
    last_message_id: int | None = None
    last_intro: str = ""
    last_queue: list[int] = field(default_factory=list)  # очередь «последних вздохов»
    mafia_votes: dict[int, int] = field(default_factory=dict)  # мафиози -> жертва
    check_target: int | None = None
    heal_target: int | None = None
    maniac_target: int | None = None
    lover_target: int | None = None  # кого навещает любовница этой ночью
    lover_last: int | None = None  # кого навещала в прошлую ночь
    votes: dict[int, int] = field(default_factory=dict)  # голосующий -> цель (0 = никого)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    def has_role(self, role: Role) -> bool:
        return any(p.role == role for p in self.players.values())

    # ---------- выборки ----------
    def alive(self) -> list[Player]:
        return [p for p in self.players.values() if p.alive]

    def alive_by(self, role: Role) -> list[Player]:
        return [p for p in self.alive() if p.role == role]

    # ---------- старт ----------
    def start(self) -> None:
        ids = list(self.players)
        roles = roles_for(len(ids), self.maniac_min, self.lover_min)
        random.shuffle(roles)
        for pid, role in zip(ids, roles):
            self.players[pid].role = role
            self.players[pid].alive = True
        self.round = 0

    # ---------- смена фаз ----------
    def begin_night(self) -> None:
        self.round += 1
        self.phase = Phase.NIGHT
        self.token += 1
        self.mafia_votes = {}
        self.check_target = None
        self.heal_target = None
        self.maniac_target = None
        self.lover_last = self.lover_target
        self.lover_target = None

    def begin_day(self) -> None:
        self.phase = Phase.DAY
        self.token += 1
        self.skip_votes = set()

    def begin_vote(self) -> None:
        self.phase = Phase.VOTE
        self.token += 1
        self.votes = {}

    # ---------- ночь ----------
    def night_targets(self, player: Player) -> list[Player]:
        alive = self.alive()
        if player.role == Role.MAFIA:
            return [p for p in alive if p.role != Role.MAFIA]
        if player.role in (Role.COMMISSAR, Role.MANIAC):
            return [p for p in alive if p.id != player.id]
        if player.role == Role.DOCTOR:
            return alive
        if player.role == Role.LOVER:
            return [p for p in alive if p.id != player.id and p.id != self.lover_last]
        return []

    def night_action(self, pid: int, target_id: int) -> str | None:
        """Записывает ночной выбор. Возвращает текст ошибки или None."""
        me = self.players.get(pid)
        target = self.players.get(target_id)
        if me is None or not me.alive:
            return "Ты не участвуешь в игре"
        if target is None or not target.alive:
            return "Этот игрок уже выбыл"
        if me.role == Role.MAFIA:
            if pid in self.mafia_votes:
                return "Ты уже сделал выбор"
            if target.role == Role.MAFIA:
                return "Нельзя выбрать своего"
            self.mafia_votes[pid] = target_id
        elif me.role == Role.COMMISSAR:
            if self.check_target is not None:
                return "Сегодня ты уже проверял"
            if target_id == pid:
                return "Себя проверять не нужно"
            self.check_target = target_id
        elif me.role == Role.DOCTOR:
            if self.heal_target is not None:
                return "Сегодня ты уже лечил"
            self.heal_target = target_id
        elif me.role == Role.MANIAC:
            if self.maniac_target is not None:
                return "Сегодня ты уже выбрал жертву"
            if target_id == pid:
                return "Себя убивать не нужно"
            self.maniac_target = target_id
        elif me.role == Role.LOVER:
            if self.lover_target is not None:
                return "Сегодня ты уже выбрала"
            if target_id == pid:
                return "К себе в гости не ходят"
            if target_id == self.lover_last:
                return "Два раза подряд к одному и тому же нельзя"
            self.lover_target = target_id
        else:
            return "Тебе не нужно ничего выбирать"
        return None

    def check_report(self) -> tuple[Player, Player, bool] | None:
        """Результат проверки комиссара: (комиссар, проверенный, мафия ли он) или None, если сорвана/не было."""
        commissar = next((p for p in self.players.values() if p.role == Role.COMMISSAR), None)
        if commissar is None or self.check_target is None or self.is_blocked(commissar.id):
            return None
        target = self.players[self.check_target]
        return commissar, target, target.role == Role.MAFIA

    def is_blocked(self, pid: int) -> bool:
        return self.lover_target is not None and self.lover_target == pid

    def night_done(self) -> bool:
        if any(p.id not in self.mafia_votes for p in self.alive_by(Role.MAFIA)):
            return False
        if self.alive_by(Role.COMMISSAR) and self.check_target is None:
            return False
        if self.alive_by(Role.DOCTOR) and self.heal_target is None:
            return False
        if self.alive_by(Role.MANIAC) and self.maniac_target is None:
            return False
        lovers = self.alive_by(Role.LOVER)
        if lovers and self.lover_target is None and self.night_targets(lovers[0]):
            return False
        return True

    def resolve_night(self) -> list[Player]:
        """Подводит итог ночи, возвращает погибших (0–2 человека).

        Мафия и маньяк убивают независимо друг от друга. Доктор защищает
        выбранного игрока от любого из них. Игрок, которого навестила любовница,
        в эту ночь ничего не делает: его выбор не засчитывается.
        """
        if self.soft_start and self.round == 1:
            return []
        blocked = self.players.get(self.lover_target) if self.lover_target is not None else None
        blocked_role = blocked.role if blocked else None
        mafia_votes = {k: v for k, v in self.mafia_votes.items() if blocked is None or k != blocked.id}
        maniac_target = None if blocked_role == Role.MANIAC else self.maniac_target
        heal_target = None if blocked_role == Role.DOCTOR else self.heal_target
        targets: list[int] = []
        if mafia_votes:
            counts = Counter(mafia_votes.values())
            top = max(counts.values())
            targets.append(random.choice([t for t, c in counts.items() if c == top]))
        if maniac_target is not None:
            targets.append(maniac_target)
        victims: list[Player] = []
        for tid in dict.fromkeys(targets):  # без повторов, порядок сохраняется
            if tid == heal_target:
                continue
            victim = self.players[tid]
            if victim.alive:
                victim.alive = False
                victims.append(victim)
        return victims

    # ---------- последний вздох ----------
    def begin_last(self, player_id: int, after: str) -> None:
        self.phase = Phase.LAST
        self.token += 1
        self.last_player = player_id
        self.last_stage = "vote"
        self.last_after = after
        self.last_votes = {}

    def last_cast(self, voter_id: int, yes: bool) -> str | None:
        voter = self.players.get(voter_id)
        if voter is None or not voter.alive:
            return "Решают только живые игроки"
        self.last_votes[voter_id] = yes
        return None

    def last_counts(self) -> tuple[int, int]:
        yes = sum(1 for v in self.last_votes.values() if v)
        return yes, len(self.last_votes) - yes

    def last_result(self, timed_out: bool = False) -> bool | None:
        """True — выслушать, False — не слушать, None — решение ещё не принято.

        Большинство живых «за» — выслушать сразу. Если «против» набралось не меньше
        половины — не слушать (ничья тоже «не слушать»). По истечении времени решает
        простое большинство из проголосовавших.
        """
        n = len(self.alive())
        yes, no = self.last_counts()
        if yes * 2 > n:
            return True
        if no * 2 >= n:
            return False
        if timed_out:
            return yes > no
        return None

    # ---------- досрочное голосование ----------
    def skip_needed(self) -> int:
        return len(self.alive()) // 2 + 1

    def cast_skip(self, pid: int) -> str | None:
        p = self.players.get(pid)
        if p is None or not p.alive:
            return "Решать, когда голосовать, могут только живые игроки"
        self.skip_votes.add(pid)
        return None

    def skip_enough(self) -> bool:
        return len(self.skip_votes) >= self.skip_needed()

    # ---------- голосование ----------
    def cast_vote(self, voter_id: int, target_id: int) -> str | None:
        voter = self.players.get(voter_id)
        if voter is None or not voter.alive:
            return "Голосуют только живые игроки"
        if target_id != 0:
            target = self.players.get(target_id)
            if target is None or not target.alive:
                return "Этот игрок уже выбыл"
            if target_id == voter_id:
                return "За себя голосовать нельзя"
        self.votes[voter_id] = target_id
        return None

    def all_voted(self) -> bool:
        return all(p.id in self.votes for p in self.alive())

    def resolve_vote(self) -> Player | None:
        """Возвращает изгнанного. При ничьей или «никого» — None."""
        if not self.votes:
            return None
        counts = Counter(self.votes.values())
        top = max(counts.values())
        leaders = [t for t, c in counts.items() if c == top]
        if len(leaders) != 1 or leaders[0] == 0:
            return None
        victim = self.players[leaders[0]]
        victim.alive = False
        return victim

    # ---------- победа ----------
    def winner(self) -> str | None:
        """"city", "mafia", "maniac", "draw" или None, если игра продолжается."""
        alive = self.alive()
        if not alive:
            return "draw"
        m = len(self.alive_by(Role.MAFIA))
        k = len(self.alive_by(Role.MANIAC))
        c = len(alive) - m - k  # мирные, комиссар, доктор
        if m == 0 and k == 0:
            return "city"
        if m == 0 and c <= 1:
            return "maniac"
        if m == 1 and k == 1 and c == 0:
            return "draw"  # дуэль мафии и маньяка: оба убивают ночью
        if m >= 1 and m >= c + k:
            return "mafia"
        return None

    @staticmethod
    def is_winner(player: Player, winner: str) -> bool:
        if winner == "mafia":
            return player.role == Role.MAFIA
        if winner == "maniac":
            return player.role == Role.MANIAC
        if winner == "city":
            return player.role not in (Role.MAFIA, Role.MANIAC)
        return False
