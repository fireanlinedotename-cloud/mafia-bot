"""«Смотритель»: сообщения от Матвеича в личку.

Бот пишет только тем, кто сам разрешил это в игре: не больше трёх сообщений в сутки,
ночью молчит, отключается кнопкой под сообщением или командой /uvolitsya.
Подключается из settings.py вызовом install(), main.py менять не нужно.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import html
import json
import logging
import os
import sqlite3
import time
from urllib.parse import parse_qsl

from aiogram import Bot, Dispatcher, F, Router
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo
from aiohttp import web

log = logging.getLogger("keeper")
router = Router(name="keeper")

DAY_LIMIT = 3
QUIET_FROM, QUIET_TO = 23, 9      # по часам игрока
LEAVE_DELAY = 180                 # «ты куда?» после выхода посреди чаепития
EVENING_DELAY = 3 * 3600          # весточка после пройденной главы
AUTH_MAX_AGE = 24 * 3600
ANSWER_WINDOW = 24 * 3600

TEXTS = {
    "hello": "Матвеич на связи. Записал тебя в смену. Если что — напишу.",
    "leave": "Ты куда? Я же чайник только поставил.",
    "evening": "Не сплю. Кто-то ходит по берегу и пишет на песке твоё имя. Я не открываю.",
}
REPLIES = [
    "Записал в журнал. Лампа аж ярче стала, не пойму отчего.",
    "Услышал. Приходи, чай ещё тёплый.",
    "Вот и ладно. Когда отвечают, тут не так темно.",
]

_bot: Bot | None = None
_db: sqlite3.Connection | None = None
_task: asyncio.Task | None = None


def db() -> sqlite3.Connection:
    global _db
    if _db is None:
        _db = sqlite3.connect(os.getenv("KEEPER_DB", "keeper.db"), check_same_thread=False)
        with _db:
            _db.execute(
                "CREATE TABLE IF NOT EXISTS players (id INTEGER PRIMARY KEY, data TEXT NOT NULL)"
            )
    return _db


def load(user_id: int) -> dict:
    row = db().execute("SELECT data FROM players WHERE id = ?", (user_id,)).fetchone()
    data = {"on": False, "tz": 0, "sent": [], "pending": None, "waiting": 0, "replies": 0, "last_reply": ""}
    if row:
        data.update(json.loads(row[0]))
    return data


def save(user_id: int, data: dict) -> None:
    with db():
        db().execute(
            "INSERT INTO players (id, data) VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET data = excluded.data",
            (user_id, json.dumps(data, ensure_ascii=False)),
        )


def check_init_data(init_data: str, token: str, now: float | None = None) -> dict | None:
    """Пользователь из Telegram.WebApp.initData, если подпись настоящая и свежая."""
    try:
        pairs = dict(parse_qsl(init_data, strict_parsing=True))
        sign = pairs.pop("hash")
        check = "\n".join(f"{k}={pairs[k]}" for k in sorted(pairs))
        secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
        if not token or not hmac.compare_digest(hmac.new(secret, check.encode(), hashlib.sha256).hexdigest(), sign):
            return None
        if (now or time.time()) - int(pairs["auth_date"]) > AUTH_MAX_AGE:
            return None
        user = json.loads(pairs["user"])
        return user if isinstance(user.get("id"), int) else None
    except (KeyError, ValueError, TypeError, AttributeError):
        return None


def after_quiet(when: float, tz: int) -> float:
    """Переносит время отправки на утро, если у игрока ночь. tz — минуты от UTC (восток с плюсом)."""
    local = when + tz * 60
    hour = int(local // 3600) % 24
    if QUIET_TO <= hour < QUIET_FROM:
        return when
    day = local - local % 86400
    morning = day + QUIET_TO * 3600 + (86400 if hour >= QUIET_FROM else 0)
    return morning - tz * 60


def may_send(data: dict, now: float) -> bool:
    data["sent"] = [t for t in data["sent"] if now - t < 86400]
    return data["on"] and len(data["sent"]) < DAY_LIMIT


def webapp_url() -> str:
    base = os.getenv("WEBAPP_URL", "").strip()
    if not base:
        render = os.getenv("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
        base = f"{render}/app/" if render.startswith("https://") else ""
    return base.rsplit("/", 1)[0] + "/" if base else ""


def buttons() -> InlineKeyboardMarkup:
    rows = []
    if webapp_url():
        rows.append([InlineKeyboardButton(text="Вернуться на маяк", web_app=WebAppInfo(url=webapp_url() + "tea.html"))])
    rows.append([InlineKeyboardButton(text="Не писать мне", callback_data="kp:off")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def deliver(user_id: int, kind: str) -> bool:
    data = load(user_id)
    now = time.time()
    if _bot is None or not may_send(data, now):
        return False
    try:
        await _bot.send_message(user_id, TEXTS[kind], reply_markup=buttons())
    except TelegramForbiddenError:
        data.update(on=False, pending=None)
        save(user_id, data)
        return False
    except TelegramAPIError as e:
        log.warning("не отправилось: %s", e)
        return False
    data["sent"].append(now)
    data["waiting"] = now
    save(user_id, data)
    return True


async def tick(now: float | None = None) -> None:
    now = now or time.time()
    for user_id, raw in db().execute("SELECT id, data FROM players").fetchall():
        pending = json.loads(raw).get("pending")
        if pending and pending["at"] <= now:
            data = load(user_id)
            data["pending"] = None
            save(user_id, data)
            await deliver(user_id, pending["kind"])


async def scheduler() -> None:
    while True:
        try:
            await tick()
        except Exception:  # noqa: BLE001 — сбой рассылки не должен ронять бота
            log.exception("ошибка рассылки")
        await asyncio.sleep(20)


@router.startup()
async def on_startup(bot: Bot) -> None:
    global _bot, _task
    _bot = bot
    if _task is None or _task.done():
        _task = asyncio.create_task(scheduler())


async def api(request: web.Request) -> web.Response:
    if request.content_length and request.content_length > 8192:
        return web.json_response({"ok": False}, status=413)
    try:
        body = json.loads(await request.text())
        event = body["event"]
    except (ValueError, KeyError, TypeError):
        return web.json_response({"ok": False}, status=400)
    user = check_init_data(str(body.get("initData", "")), os.getenv("BOT_TOKEN", ""))
    if not user:
        return web.json_response({"ok": False}, status=403)
    user_id = user["id"]
    data = load(user_id)
    tz = body.get("tz")
    if isinstance(tz, int) and -840 <= tz <= 840:
        data["tz"] = tz
    now = time.time()
    if event == "allow":
        first = not data["on"]
        data["on"] = True
        save(user_id, data)
        if first:
            await deliver(user_id, "hello")
        data = load(user_id)
    elif event == "off":
        data.update(on=False, pending=None)
    elif event in ("leave", "evening") and data["on"]:
        delay = LEAVE_DELAY if event == "leave" else EVENING_DELAY
        data["pending"] = {"kind": event, "at": after_quiet(now + delay, data["tz"])}
    elif event == "back" and data["pending"] and data["pending"]["kind"] == "leave":
        data["pending"] = None
    save(user_id, data)
    return web.json_response(
        {"ok": True, "on": data["on"], "replies": data["replies"], "last": data["last_reply"]}
    )


@router.message(Command("uvolitsya"), F.chat.type == ChatType.PRIVATE)
async def cmd_quit(message: Message) -> None:
    data = load(message.from_user.id)
    data.update(on=False, pending=None, waiting=0)
    save(message.from_user.id, data)
    await message.answer("Уволен по собственному желанию. Больше не напишу.")


@router.callback_query(F.data == "kp:off")
async def on_off(call: CallbackQuery) -> None:
    data = load(call.from_user.id)
    data.update(on=False, pending=None, waiting=0)
    save(call.from_user.id, data)
    await call.answer("Матвеич больше не напишет.", show_alert=True)


@router.message(F.chat.type == ChatType.PRIVATE, F.text, ~F.text.startswith("/"))
async def on_reply(message: Message) -> None:
    """Ответ Матвеичу. Сообщение идёт и дальше — к остальным обработчикам бота."""
    data = load(message.from_user.id)
    if data["on"] and time.time() - data["waiting"] < ANSWER_WINDOW:
        data["replies"] += 1
        data["last_reply"] = message.text[:80]
        data["waiting"] = 0
        save(message.from_user.id, data)
        await message.answer(html.escape(REPLIES[(data["replies"] - 1) % len(REPLIES)]))
    raise SkipHandler


def install() -> None:
    """Добавляет /keeper рядом с /app/ и свой обработчик первым в диспетчер бота."""
    original_static = web.UrlDispatcher.add_static
    if not getattr(original_static, "with_keeper", False):
        def add_static(self, prefix, path, **kwargs):
            if prefix.rstrip("/") == "/app":
                if not any(r.resource and r.resource.canonical == "/keeper" for r in self.routes()):
                    self.add_post("/keeper", api)
            return original_static(self, prefix, path, **kwargs)

        add_static.with_keeper = True
        add_static.with_relay = getattr(original_static, "with_relay", False)
        web.UrlDispatcher.add_static = add_static

    original_include = Dispatcher.include_router
    if not getattr(original_include, "with_keeper", False):
        def include_router(self, other):
            if other is not router and router.parent_router is None:
                original_include(self, router)
            return original_include(self, other)

        include_router.with_keeper = True
        Dispatcher.include_router = include_router
