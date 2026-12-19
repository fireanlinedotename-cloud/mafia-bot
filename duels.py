"""Игры на двоих в личке с ботом: приглашение по ссылке или случайный соперник.

Состояние партий хранится в памяти. Каждый игрок видит своё сообщение, которое бот редактирует
после каждого хода, поэтому чат остаётся чистым и скрытая информация
(например, где прячется мафия) не утекает сопернику.
"""
from __future__ import annotations

import asyncio
import html
import logging
import os
import random
import secrets
from dataclasses import dataclass, field
from urllib.parse import quote

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

import botai
import twoplayer as tp

log = logging.getLogger("duels")
router = Router()


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


BOT_USERNAME = ""
TURN_SECONDS = _env_int("DUEL_TURN_SECONDS", 90)      # время на ход
INVITE_SECONDS = _env_int("DUEL_INVITE_SECONDS", 900)  # сколько живёт приглашение
QUEUE_SECONDS = _env_int("DUEL_QUEUE_SECONDS", 300)    # сколько ждём случайного соперника
REMATCH_SECONDS = _env_int("DUEL_REMATCH_SECONDS", 600)
BOT_DELAY = 0.8     # пауза перед ходом бота, чтобы это выглядело живо
BOT_UID = -1        # условный «игрок»-бот; у настоящих пользователей Telegram ID положительные
BOT_NAME = "🤖 Бот"

KEYCAPS = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣"]

RULES = {
    "mafia": (
        f"Город из {tp.HOUSES} домов по кругу. Один играет мафией, второй комиссаром, роли выпадают случайно.\n\n"
        "🥷 <b>Мафия</b> тайно выбирает дом. Каждую ночь она может убить жителя в своём или соседнем доме, "
        "после чего перебегает на дом в любую сторону или остаётся. Но труп выдаёт, где она была.\n"
        "🕵️ <b>Комиссар</b> днём делает одно из двух: <i>опрос</i> дома (узнаёт, мафия в нём или по соседству) "
        f"либо <i>арест</i>. Ордеров всего {tp.ARRESTS}, промах стоит одного.\n\n"
        f"Мафия побеждает, убив {tp.KILLS_TO_WIN} жителей или исчерпав ордера. Комиссар побеждает арестом "
        f"или если мафия не успела за {tp.MAX_DAYS} суток. Бот сам считает, где мафия могла остаться."
    ),
    "duel": (
        f"У каждого {tp.Duel.HP} жизни и ни одной пули. Каждый раунд оба тайно выбирают:\n"
        "🔫 <b>Выстрел</b> (нужна пуля) — ранит, если враг не блокирует;\n"
        "🛡 <b>Блок</b> — отбивает выстрел, но не больше двух раз подряд;\n"
        f"🔄 <b>Перезарядка</b> — плюс одна пуля (до {tp.Duel.MAX_BULLETS}).\n"
        "Оба выстрелили — оба ранены. Побеждает тот, у кого остались жизни."
    ),
    "c4": "Фишки падают в колонки. Первый, кто выстроит четыре в ряд по горизонтали, вертикали или диагонали, побеждает.",
}


@dataclass
class Match:
    id: str
    game: str
    players: list[int] = field(default_factory=list)
    names: list[str] = field(default_factory=list)
    swap: int = 0                      # роли и первый ход чередуются при реванше
    state: object = None
    msg: dict[int, int] = field(default_factory=dict)  # user_id -> message_id
    status: str = "waiting"            # waiting | playing | over | closed
    token: int = 0
    note: str = ""
    confirm: set[int] = field(default_factory=set)     # у кого открыт вопрос «точно сдаться?»
    rematch: set[int] = field(default_factory=set)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


matches: dict[str, Match] = {}
user_match: dict[int, str] = {}
queue: dict[str, dict] = {}
_background: set[asyncio.Task] = set()


def spawn(coro) -> None:
    task = asyncio.create_task(coro)
    _background.add(task)
    task.add_done_callback(_background.discard)


def esc(text: str) -> str:
    return html.escape(text)


# ---------------------------------------------------------------- отрисовка
def hearts(n: int, total: int) -> str:
    n = max(n, 0)
    return "❤️" * n + "🖤" * (total - n)


def bullets(n: int, total: int) -> str:
    return "🔸" * n + "▫️" * (total - n)


MOVE_NAMES = {"shoot": "выстрел", "block": "блок", "reload": "перезарядка"}
MOVE_BUTTONS = {"shoot": ("🔫 Выстрел", "s"), "block": ("🛡 Блок", "b"), "reload": ("🔄 Перезарядка", "r")}


def duel_last_text(s: tp.Duel, p: int) -> str:
    mv, dmg = s.last["moves"], s.last["dmg"]
    line = f"Раунд {s.last['round']}: ты — {MOVE_NAMES[mv[p]]}, соперник — {MOVE_NAMES[mv[1 - p]]}."
    if dmg[p] and dmg[1 - p]:
        tail = "Оба ранены."
    elif dmg[p]:
        tail = "Ты ранен."
    elif dmg[1 - p]:
        tail = "Попадание: соперник ранен."
    elif "shoot" in mv:
        tail = "Пуля ушла в блок."
    else:
        tail = "Никто не пострадал."
    return f"{line} {tail}"


def result_line(m: Match, p: int) -> str:
    s = m.state
    if s.winner is None:
        head = "🤝 <b>Ничья.</b>"
    elif s.winner == p:
        head = "🏆 <b>Победа!</b>"
    else:
        head = "💀 <b>Поражение.</b>"
    return head + (f" {esc(m.note)}" if m.note else "")


def render_duel(m: Match, p: int) -> list[str]:
    s: tp.Duel = m.state
    op = 1 - p
    lines = [
        f"🔫 <b>Дуэль</b> · раунд {min(s.round, s.MAX_ROUNDS)}",
        "",
        f"Ты: {hearts(s.hp[p], s.HP)}  пули {bullets(s.bullets[p], s.MAX_BULLETS)}",
        f"{esc(m.names[op])}: {hearts(s.hp[op], s.HP)}  пули {bullets(s.bullets[op], s.MAX_BULLETS)}",
    ]
    if s.last:
        lines += ["", duel_last_text(s, p)]
    return lines


def render_mafia(m: Match, p: int) -> list[str]:
    s: tp.MiniMafia = m.state
    op = 1 - p
    role = "🥷 Мафия" if p == s.mafia else "🕵️ Комиссар"
    lines = [
        f"🕵️ <b>Мини-мафия</b> · сутки {min(s.day, tp.MAX_DAYS)} из {tp.MAX_DAYS}",
        f"Ты — {role}. Соперник: {esc(m.names[op])}",
        f"☠ Жертвы: {s.kills}/{tp.KILLS_TO_WIN} · 🚔 Ордера: {s.arrests}/{tp.ARRESTS}",
    ]
    if s.pos is not None:
        lines += ["", "".join(KEYCAPS[: tp.HOUSES]), "".join("💀" if h in s.dead else "🏠" for h in range(tp.HOUSES))]
        if p == s.mafia:
            lines.append("".join("🥷" if h == s.pos else "▫️" for h in range(tp.HOUSES)))
            lines.append(f"Комиссар подозревает дома: {', '.join(str(h + 1) for h in sorted(s.possible))}")
        else:
            lines.append("".join("❓" if h in s.possible else "▫️" for h in range(tp.HOUSES)))
            lines.append(f"Где может прятаться мафия: {', '.join(str(h + 1) for h in sorted(s.possible))}")
    if s.log:
        lines += ["", *s.log[-5:]]
    if s.over and s.pos is not None:
        lines += ["", f"Мафия пряталась в доме {s.pos + 1}. {s.reason}"]
    return lines


def render_c4(m: Match, p: int) -> list[str]:
    s: tp.Connect4 = m.state
    sym = {None: "⚪", 0: "🔴", 1: "🟡"}
    win = {0: "🟥", 1: "🟨"}
    cells = set(s.win_cells)
    rows = []
    for r in range(s.ROWS):
        rows.append("".join(win[s.grid[r][c]] if (r, c) in cells else sym[s.grid[r][c]] for c in range(s.COLS)))
    lines = [
        "🔴 <b>Четыре в ряд</b>",
        f"Ты — {sym[p]}, {esc(m.names[1 - p])} — {sym[1 - p]}",
        "",
        *rows,
        "".join(KEYCAPS[: s.COLS]),
    ]
    if s.last:
        lines.append(f"Последний ход: колонка {s.last[1] + 1}")
    return lines


def render(m: Match, p: int) -> tuple[str, InlineKeyboardMarkup | None]:
    uid = m.players[p]
    body = {"duel": render_duel, "mafia": render_mafia, "c4": render_c4}[m.game](m, p)
    s = m.state
    kb = InlineKeyboardBuilder()
    sizes: list[int] = []

    if m.status in ("over", "closed"):
        body = body + ["", result_line(m, p)]
        if m.status == "over":
            if uid in m.rematch:
                body.append("Ждём ответа соперника…")
            elif m.players[1 - p] in m.rematch:
                body.append("Соперник предлагает реванш.")
            if uid not in m.rematch:
                kb.button(text="🔁 Реванш", callback_data=f"d:{m.id}:rm")
                sizes.append(1)
            kb.button(text="⚔️ Другая игра", callback_data="duel:menu")
            sizes.append(1)
        return "\n".join(body), (kb.as_markup() if sizes else None)

    pending = s.pending()
    if uid in m.confirm:
        body += ["", "Точно сдаться? Партия будет засчитана как поражение."]
        kb.button(text="Да, сдаюсь", callback_data=f"d:{m.id}:y")
        kb.button(text="Продолжить", callback_data=f"d:{m.id}:n")
        return "\n".join(body), _markup(kb, [2])

    if p in pending:
        body += ["", f"⏱ Твой ход (до {TURN_SECONDS} с)"]
        sizes += _move_buttons(m, p, kb)
    else:
        body += ["", "Ходит соперник…" if pending else ""]
        if m.game == "duel" and s.choice[p] is not None:
            body[-1] = "Ход принят. Ждём соперника…"
    kb.button(text="🏳 Сдаться", callback_data=f"d:{m.id}:x")
    sizes.append(1)
    return "\n".join(body), _markup(kb, sizes)


def _rows(n: int, per: int) -> list[int]:
    """Раскладка n кнопок по рядам не длиннее per."""
    rows = [per] * (n // per)
    if n % per:
        rows.append(n % per)
    return rows


def _markup(kb: InlineKeyboardBuilder, sizes: list[int]) -> InlineKeyboardMarkup:
    kb.adjust(*sizes)
    return kb.as_markup()


def _move_buttons(m: Match, p: int, kb: InlineKeyboardBuilder) -> list[int]:
    """Кнопки хода для игрока p; возвращает раскладку по рядам."""
    s = m.state
    if m.game == "duel":
        legal = s.legal(p)
        for mv in legal:
            label, code = MOVE_BUTTONS[mv]
            kb.button(text=label, callback_data=f"d:{m.id}:m:{code}")
        return [len(legal)]
    if m.game == "c4":
        for c in range(s.COLS):
            kb.button(text=str(c + 1) if s.free(c) else "·", callback_data=f"d:{m.id}:c:{c}")
        return [s.COLS]
    # мини-мафия
    if s.phase == "hide":
        for h in range(tp.HOUSES):
            kb.button(text=f"🏠 {h + 1}", callback_data=f"d:{m.id}:h:{h}")
        return [4, 4]
    if s.phase == "kill":
        reach = s.reach()
        for h in reach:
            kb.button(text=f"🔪 Дом {h + 1}", callback_data=f"d:{m.id}:k:{h}")
        kb.button(text="🤫 Не убивать", callback_data=f"d:{m.id}:k:n")
        return _rows(len(reach), 3) + [1]
    if s.phase == "move":
        left, right = (s.pos - 1) % tp.HOUSES, (s.pos + 1) % tp.HOUSES
        kb.button(text=f"⬅ Дом {left + 1}", callback_data=f"d:{m.id}:v:-")
        kb.button(text=f"⏺ Остаться ({s.pos + 1})", callback_data=f"d:{m.id}:v:0")
        kb.button(text=f"Дом {right + 1} ➡", callback_data=f"d:{m.id}:v:+")
        return [3]
    for h in range(tp.HOUSES):
        kb.button(text=f"🔍{h + 1}", callback_data=f"d:{m.id}:q:{h}")
    for h in range(tp.HOUSES):
        kb.button(text=f"🚔{h + 1}", callback_data=f"d:{m.id}:a:{h}")
    return [4, 4, 4, 4]


# ---------------------------------------------------------------- отправка и обновление
async def _put(bot: Bot, m: Match, uid: int, text: str, markup: InlineKeyboardMarkup | None) -> None:
    if uid == BOT_UID:
        return
    mid = m.msg.get(uid)
    if mid:
        try:
            await bot.edit_message_text(text, chat_id=uid, message_id=mid, reply_markup=markup)
            return
        except TelegramBadRequest as e:
            if "not modified" in str(e).lower():
                return
        except TelegramAPIError:
            pass
    try:
        sent = await bot.send_message(uid, text, reply_markup=markup)
        m.msg[uid] = sent.message_id
    except TelegramAPIError:
        log.warning("не удалось отправить сообщение игроку %s", uid)


async def refresh(bot: Bot, m: Match, only: tuple[int, ...] = (0, 1)) -> None:
    for p in only:
        text, markup = render(m, p)
        # подсказка к текущему шагу мини-мафии
        await _put(bot, m, m.players[p], text + _hint(m, p), markup)


def _hint(m: Match, p: int) -> str:
    if m.game != "mafia" or m.status != "playing" or m.players[p] in m.confirm:
        return ""
    s: tp.MiniMafia = m.state
    if p not in s.pending():
        return ""
    return {
        "hide": "\nВыбери дом, где спрячешься. Это знаешь только ты.",
        "kill": "\nНочь. Убей жителя в своём или соседнем доме. Труп покажет комиссару, где ты был.",
        "move": "\nКуда уйдёшь до утра?",
        "day": "\nДень. 🔍 опрос: узнаешь, мафия в доме или рядом. 🚔 арест: бьёт точно в дом, промах стоит ордера.",
    }.get(s.phase, "")


def arm(bot: Bot, m: Match) -> None:
    m.token += 1
    spawn(_turn_timer(bot, m, m.token))


async def _turn_timer(bot: Bot, m: Match, token: int) -> None:
    await asyncio.sleep(TURN_SECONDS)
    async with m.lock:
        if m.token != token or m.status != "playing":
            return
        pend = m.state.pending()
        if len(pend) == 1:
            m.state.forfeit(pend[0])
            note = "Время на ход вышло."
        else:
            m.state.forfeit(None)
            note = "Оба молчали."
        await end_match(bot, m, note)


async def end_match(bot: Bot, m: Match, note: str = "") -> None:
    m.status = "over"
    m.token += 1
    m.note = note
    m.confirm.clear()
    for uid in m.players:
        if user_match.get(uid) == m.id:
            user_match.pop(uid)
    await refresh(bot, m)
    spawn(_close_later(bot, m))


async def _close_later(bot: Bot, m: Match) -> None:
    await asyncio.sleep(REMATCH_SECONDS)
    if m.status == "over":
        m.status = "closed"
        matches.pop(m.id, None)
        await refresh(bot, m)


async def start_match(bot: Bot, m: Match) -> None:
    m.status = "playing"
    m.state = tp.new_state(m.game, m.swap)
    for uid in m.players:
        if uid != BOT_UID:
            user_match[uid] = m.id
    matches[m.id] = m
    await refresh(bot, m)
    arm(bot, m)


# ---------------------------------------------------------------- действия игроков
def _apply(m: Match, p: int, act: str, arg: str) -> str | None:
    s = m.state
    try:
        if m.game == "duel":
            mv = {"s": "shoot", "b": "block", "r": "reload"}.get(arg)
            if act != "m" or mv is None:
                return "Неизвестное действие"
            return s.choose(p, mv)
        if m.game == "c4":
            if act != "c":
                return "Неизвестное действие"
            return s.drop(p, int(arg))
        if p not in s.pending():
            return "Сейчас не твой ход"
        if act == "h":
            return s.hide(int(arg))
        if act == "k":
            return s.kill(None if arg == "n" else int(arg))
        if act == "v":
            return s.move({"-": -1, "0": 0, "+": 1}[arg])
        if act == "q":
            return s.interrogate(int(arg))
        if act == "a":
            return s.arrest(int(arg))
    except (ValueError, KeyError):
        pass
    return "Неизвестное действие"


async def handle_action(bot: Bot, m: Match, uid: int, act: str, arg: str = "") -> str | None:
    """Обрабатывает нажатие. Возвращает текст предупреждения для игрока или None."""
    async with m.lock:
        if uid not in m.players:
            return "Это не твоя партия"
        p = m.players.index(uid)
        if m.status == "over":
            return await _rematch(bot, m, p) if act == "rm" else "Партия уже закончена"
        if m.status != "playing":
            return "Партия уже закрыта"
        s = m.state
        if act == "x":
            m.confirm.add(uid)
            await refresh(bot, m, (p,))
            return None
        if act == "n":
            m.confirm.discard(uid)
            await refresh(bot, m, (p,))
            return None
        if act == "y":
            if uid not in m.confirm:
                return "Окно подтверждения уже закрыто"
            s.forfeit(p)
            await end_match(bot, m, "Игрок сдался.")
            return None
        m.confirm.discard(uid)
        err = _apply(m, p, act, arg)
        if err:
            return err
        await _after_move(bot, m)
        return None


async def _after_move(bot: Bot, m: Match) -> None:
    """Общий хвост хода (человека или бота): разыграть раунд дуэли, закончить партию или обновить экраны."""
    s = m.state
    if m.game == "duel" and s.ready():
        s.resolve()
    if s.over:
        await end_match(bot, m, getattr(s, "reason", ""))
    else:
        await refresh(bot, m)
        arm(bot, m)


async def bot_reply(bot: Bot, uid: int) -> None:
    """Если соперник человека — бот и очередь за ним, делает ход (или несколько подряд).

    Вызывается после ответа на нажатие, чтобы кнопка не «висела» из-за паузы бота.
    """
    for _ in range(40):
        mid = user_match.get(uid)
        m = matches.get(mid) if mid else None
        if m is None or BOT_UID not in m.players or m.status != "playing":
            return
        b = m.players.index(BOT_UID)
        if b not in m.state.pending():
            return
        if BOT_DELAY:
            await asyncio.sleep(BOT_DELAY)
        async with m.lock:
            if m.status != "playing" or b not in m.state.pending():
                return
            act, arg = botai.choose(m.game, m.state, b)
            err = _apply(m, b, act, arg)
            if err:  # бот не должен ошибаться; если всё же ошибся — не зависаем
                log.error("бот выбрал недопустимый ход %s %s: %s", act, arg, err)
                m.state.forfeit(b)
                await end_match(bot, m, "Бот запутался и сдался.")
                return
            await _after_move(bot, m)


async def _rematch(bot: Bot, m: Match, p: int) -> str | None:
    uid = m.players[p]
    if user_match.get(uid) not in (None, m.id):
        return "У тебя уже идёт другая партия"
    m.rematch.add(uid)
    if BOT_UID in m.players:
        m.rematch.add(BOT_UID)  # бот всегда согласен на реванш
    if len(m.rematch) < 2:
        await refresh(bot, m)
        return None
    new = Match(id=secrets.token_hex(3), game=m.game, players=list(m.players), names=list(m.names), swap=m.swap + 1)
    m.status = "closed"
    matches.pop(m.id, None)
    await refresh(bot, m)
    await start_match(bot, new)
    return None


# ---------------------------------------------------------------- приглашения и подбор
def menu_markup() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for key, (title, _desc) in tp.GAMES.items():
        b.button(text=title, callback_data=f"duel:new:{key}")
    b.adjust(1)
    return b.as_markup()


MENU_TEXT = "⚔️ <b>Игра на двоих</b>\nВыбери игру. Соперника можно позвать по ссылке или найти случайного."


def intro_text(game: str) -> str:
    title, desc = tp.GAMES[game]
    return f"{title}\n{desc}\n\n{RULES[game]}"


def intro_markup(game: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="👥 Позвать друга", callback_data=f"duel:inv:{game}")
    b.button(text="🎲 Случайный соперник", callback_data=f"duel:rnd:{game}")
    b.button(text="🤖 Против бота", callback_data=f"duel:bot:{game}")
    b.button(text="« К списку игр", callback_data="duel:menu")
    b.adjust(1)
    return b.as_markup()


def drop_waiting(uid: int) -> None:
    """Снимает приглашения и очереди пользователя (идущую партию не трогает)."""
    mid = user_match.get(uid)
    m = matches.get(mid) if mid else None
    if m and m.status == "waiting":
        matches.pop(m.id, None)
        user_match.pop(uid, None)
        m.status = "closed"
    for g, q in list(queue.items()):
        if q["uid"] == uid:
            queue.pop(g)


def busy(uid: int) -> bool:
    mid = user_match.get(uid)
    m = matches.get(mid) if mid else None
    return bool(m and m.status == "playing")


async def open_invite(bot: Bot, uid: int, name: str, game: str, message_id: int | None) -> Match:
    drop_waiting(uid)
    m = Match(id=secrets.token_hex(3), game=game, players=[uid], names=[name], swap=random.randrange(2))
    if message_id:
        m.msg[uid] = message_id
    matches[m.id] = m
    user_match[uid] = m.id
    spawn(_expire_invite(bot, m))
    return m


def invite_link(m: Match) -> str:
    return f"https://t.me/{BOT_USERNAME}?start=duel_{m.id}"


def invite_text(m: Match) -> str:
    title = tp.GAMES[m.game][0]
    return (f"{title}\nПриглашение готово. Отправь ссылку другу — он нажмёт её, и партия начнётся сразу.\n\n"
            f"<code>{invite_link(m)}</code>\n\nСсылка живёт {INVITE_SECONDS // 60} мин.")


def invite_markup(m: Match) -> InlineKeyboardMarkup:
    link = invite_link(m)
    share = f"https://t.me/share/url?url={quote(link)}&text={quote('Сыграем? ' + tp.GAMES[m.game][0])}"
    b = InlineKeyboardBuilder()
    b.button(text="📤 Отправить другу", url=share)
    b.button(text="❌ Отменить", callback_data=f"duel:cancel:{m.id}")
    b.adjust(1)
    return b.as_markup()


async def _expire_invite(bot: Bot, m: Match) -> None:
    await asyncio.sleep(INVITE_SECONDS)
    if m.status == "waiting":
        matches.pop(m.id, None)
        m.status = "closed"
        if user_match.get(m.players[0]) == m.id:
            user_match.pop(m.players[0], None)
        mid = m.msg.get(m.players[0])
        if mid:
            try:
                await bot.edit_message_text("⌛ Приглашение истекло.", chat_id=m.players[0], message_id=mid,
                                            reply_markup=menu_markup())
            except TelegramAPIError:
                pass


async def join_match(bot: Bot, m: Match, uid: int, name: str) -> str | None:
    """Второй игрок принял приглашение. Возвращает текст ошибки или None."""
    async with m.lock:
        if m.status != "waiting":
            return "Приглашение устарело или партия уже идёт."
        if uid == m.players[0]:
            return "Это твоя собственная ссылка. Отправь её другу."
        drop_waiting(uid)
        if busy(uid):
            return "У тебя уже идёт партия. Закончи её или сдайся."
        m.players.append(uid)
        m.names.append(name)
        await start_match(bot, m)
    return None


async def find_random(bot: Bot, uid: int, name: str, game: str, message_id: int | None) -> Match | None:
    """Ищет случайного соперника. Возвращает начатую партию или None, если пока встали в очередь."""
    drop_waiting(uid)
    q = queue.get(game)
    if q and q["uid"] != uid:
        queue.pop(game)
        m = Match(id=secrets.token_hex(3), game=game, players=[q["uid"], uid], names=[q["name"], name],
                  swap=random.randrange(2))
        if q.get("mid"):
            m.msg[q["uid"]] = q["mid"]
        if message_id:
            m.msg[uid] = message_id
        async with m.lock:
            await start_match(bot, m)
        return m
    token = secrets.token_hex(3)
    queue[game] = {"uid": uid, "name": name, "mid": message_id, "token": token}
    spawn(_expire_queue(bot, game, token))
    return None


async def _expire_queue(bot: Bot, game: str, token: str) -> None:
    await asyncio.sleep(QUEUE_SECONDS)
    q = queue.get(game)
    if q and q["token"] == token:
        queue.pop(game)
        if q.get("mid"):
            try:
                await bot.edit_message_text("⌛ Соперник не нашёлся. Позови друга по ссылке или попробуй позже.",
                                            chat_id=q["uid"], message_id=q["mid"], reply_markup=intro_markup(game))
            except TelegramAPIError:
                pass


# ---------------------------------------------------------------- обработчики Telegram
async def _edit(cb: CallbackQuery, text: str, markup: InlineKeyboardMarkup | None) -> None:
    try:
        await cb.message.edit_text(text, reply_markup=markup)
    except TelegramBadRequest:
        pass


@router.message(Command("duel"), F.chat.type == ChatType.PRIVATE)
async def cmd_duel(message: Message) -> None:
    drop_waiting(message.from_user.id)
    await message.answer(MENU_TEXT, reply_markup=menu_markup())


@router.message(CommandStart(deep_link=True, magic=F.args.startswith("duel_")), F.chat.type == ChatType.PRIVATE)
async def on_invite(message: Message, command: CommandObject, bot: Bot) -> None:
    m = matches.get(command.args[len("duel_"):])
    if m is None:
        await message.answer("Приглашение устарело. Попроси друга прислать новую ссылку.")
        return
    err = await join_match(bot, m, message.from_user.id, message.from_user.full_name)
    if err:
        await message.answer(err)


@router.callback_query(F.data.startswith("duel:"))
async def cb_duel(cb: CallbackQuery, bot: Bot) -> None:
    parts = cb.data.split(":")
    action = parts[1]
    arg = parts[2] if len(parts) > 2 else ""
    uid = cb.from_user.id
    if cb.message is None or cb.message.chat.type != ChatType.PRIVATE:
        await cb.answer("Игры на двоих работают в личке с ботом", show_alert=True)
        return

    if action == "menu":
        if busy(uid):
            await cb.answer("Сначала закончи текущую партию.", show_alert=True)
            return
        drop_waiting(uid)
        await _edit(cb, MENU_TEXT, menu_markup())
        await cb.answer()
        return

    if action == "new" and arg in tp.GAMES:
        if busy(uid):
            await cb.answer("Сначала закончи текущую партию.", show_alert=True)
            return
        drop_waiting(uid)
        await _edit(cb, intro_text(arg), intro_markup(arg))
        await cb.answer()
        return

    if action == "bot" and arg in tp.GAMES:
        if busy(uid):
            await cb.answer("У тебя уже идёт партия. Закончи её или сдайся.", show_alert=True)
            return
        drop_waiting(uid)
        m = Match(id=secrets.token_hex(3), game=arg, players=[uid, BOT_UID],
                  names=[cb.from_user.full_name, BOT_NAME], swap=random.randrange(2))
        if random.random() < 0.5:  # чтобы человек не всегда был первым игроком
            m.players.reverse()
            m.names.reverse()
        m.msg[uid] = cb.message.message_id
        async with m.lock:
            await start_match(bot, m)
        await cb.answer()
        await bot_reply(bot, uid)
        return

    if action in ("inv", "rnd") and arg in tp.GAMES:
        if busy(uid):
            await cb.answer("У тебя уже идёт партия. Закончи её или сдайся.", show_alert=True)
            return
        if action == "inv":
            m = await open_invite(bot, uid, cb.from_user.full_name, arg, cb.message.message_id)
            await _edit(cb, invite_text(m), invite_markup(m))
        else:
            started = await find_random(bot, uid, cb.from_user.full_name, arg, cb.message.message_id)
            if started is None:
                b = InlineKeyboardBuilder()
                b.button(text="👥 Позвать друга вместо этого", callback_data=f"duel:inv:{arg}")
                b.button(text="❌ Отменить поиск", callback_data="duel:menu")
                b.adjust(1)
                await _edit(cb, f"{tp.GAMES[arg][0]}\n🔎 Ищу соперника… Подожду до {QUEUE_SECONDS // 60} мин.", b.as_markup())
        await cb.answer()
        return

    if action == "cancel":
        m = matches.get(arg)
        if m and m.status == "waiting" and m.players[0] == uid:
            drop_waiting(uid)
            await _edit(cb, MENU_TEXT, menu_markup())
        await cb.answer()
        return

    await cb.answer()


@router.callback_query(F.data.startswith("d:"))
async def cb_game(cb: CallbackQuery, bot: Bot) -> None:
    parts = cb.data.split(":")
    if len(parts) < 3:
        await cb.answer()
        return
    m = matches.get(parts[1])
    if m is None:
        await cb.answer("Эта партия уже закрыта", show_alert=True)
        return
    err = await handle_action(bot, m, cb.from_user.id, parts[2], parts[3] if len(parts) > 3 else "")
    await cb.answer(err or "", show_alert=bool(err))
    if not err:
        await bot_reply(bot, cb.from_user.id)
