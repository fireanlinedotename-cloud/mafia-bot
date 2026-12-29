"""Telegram-бот «Мафия» для групповых чатов (aiogram 3)."""
from __future__ import annotations

import asyncio
import html
import logging
import os
import random
import time
from pathlib import Path

import aiohttp
from aiohttp import web
from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatMemberStatus, ChatType, ParseMode
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (BotCommand, CallbackQuery, ChatPermissions, FSInputFile,
                           InlineKeyboardMarkup, MenuButtonWebApp, Message, WebAppInfo)
from aiogram.utils.keyboard import InlineKeyboardBuilder

import duels
from game import ROLE_TITLES, Game, Phase, Player, Role
from settings import ChatSettings
from stats import Stats

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("mafia")


def env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


BOT_TOKEN = os.getenv("BOT_TOKEN", "")
MIN_PLAYERS = max(3, env_int("MIN_PLAYERS", 4))
MAX_PLAYERS = env_int("MAX_PLAYERS", 15)
NIGHT_SECONDS = env_int("NIGHT_SECONDS", 60)
DAY_SECONDS = env_int("DAY_SECONDS", 120)
VOTE_SECONDS = env_int("VOTE_SECONDS", 45)
SOFT_START = os.getenv("SOFT_START", "0") == "1"
DB_PATH = os.getenv("DB_PATH", "mafia.db")
MANIAC_MIN_PLAYERS = env_int("MANIAC_MIN_PLAYERS", 8)  # 0 или большое число — без маньяка
LOVER_MIN_PLAYERS = env_int("LOVER_MIN_PLAYERS", 9)  # 0 — без любовницы
LAST_BREATH = os.getenv("LAST_BREATH", "1") == "1"  # «последний вздох» выбывшего
LAST_VOTE_SECONDS = env_int("LAST_VOTE_SECONDS", 20)
LAST_WRITE_SECONDS = env_int("LAST_WRITE_SECONDS", 45)
LAST_MAX_CHARS = env_int("LAST_MAX_CHARS", 300)

ASSETS = Path(__file__).parent / "assets"
WEBAPP_DIR = Path(__file__).parent / "webapp"


def _webapp_url() -> str:
    """Адрес Mini App: WEBAPP_URL или автоматический адрес сервиса на Render (нужен https)."""
    explicit = os.getenv("WEBAPP_URL", "").strip()
    if explicit:
        return explicit
    base = os.getenv("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
    return f"{base}/app/" if base.startswith("https://") else ""


WEBAPP_URL = _webapp_url()
# Самопинг: бесплатный Render усыпляет сервис через 15 минут без входящих запросов,
# поэтому бот сам раз в KEEPALIVE_INTERVAL секунд стучится на свой публичный адрес.
KEEPALIVE_URL = os.getenv("KEEPALIVE_URL") or os.getenv("RENDER_EXTERNAL_URL") or ""
KEEPALIVE_INTERVAL = max(30, env_int("KEEPALIVE_INTERVAL", 600))
STARTED_AT = time.time()
BOT_USERNAME = ""
BOT_ID = 0
STATS: Stats | None = None
SETTINGS: ChatSettings | None = None

router = Router()
games: dict[int, Game] = {}
_anim_ids: dict[str, str] = {}  # кэш file_id, чтобы не заливать ролики повторно
_background: set[asyncio.Task] = set()


# ---------------------------------------------------------------- helpers
def mention(p: Player) -> str:
    return f'<a href="tg://user?id={p.id}">{html.escape(p.name)}</a>'


def short(p: Player) -> str:
    return p.name[:24]


def alive_list(game: Game) -> str:
    return "\n".join(f"{i}. {mention(p)}" for i, p in enumerate(game.alive(), 1))


def spawn(coro) -> None:
    task = asyncio.create_task(coro)
    _background.add(task)
    task.add_done_callback(_background.discard)


async def send_anim(bot: Bot, chat_id: int, key: str, caption: str) -> None:
    """Отправляет ролик дня/ночи. Если не вышло — просто текст."""
    try:
        file_id = _anim_ids.get(key)
        if file_id:
            await bot.send_animation(chat_id, file_id, caption=caption)
        else:
            msg = await bot.send_animation(chat_id, FSInputFile(ASSETS / f"{key}.mp4"), caption=caption)
            if msg.animation:
                _anim_ids[key] = msg.animation.file_id
    except Exception:  # noqa: BLE001 — анимация не должна ломать игру
        log.exception("не удалось отправить анимацию %s", key)
        await bot.send_message(chat_id, caption)


async def can_manage(bot: Bot, game: Game, user_id: int) -> bool:
    if user_id == game.host_id:
        return True
    try:
        member = await bot.get_chat_member(game.chat_id, user_id)
    except TelegramAPIError:
        return False
    return member.status in (ChatMemberStatus.CREATOR, ChatMemberStatus.ADMINISTRATOR)


FULL_PERMISSIONS = ChatPermissions(
    can_send_messages=True, can_send_audios=True, can_send_documents=True, can_send_photos=True,
    can_send_videos=True, can_send_video_notes=True, can_send_voice_notes=True, can_send_polls=True,
    can_send_other_messages=True, can_add_web_page_previews=True,
)


async def check_mute_rights(bot: Bot, game: Game) -> None:
    """Выясняет, может ли бот глушить выбывших, и подсказывает, как это включить."""
    try:
        member = await bot.get_chat_member(game.chat_id, BOT_ID)
        game.can_mute = bool(getattr(member, "can_restrict_members", False))
    except TelegramAPIError:
        game.can_mute = False
    if not game.can_mute:
        await bot.send_message(
            game.chat_id,
            "💡 Сделайте меня админом с правом «Блокировка участников» — тогда выбывшие игроки "
            "не смогут писать в чат, и игра станет честнее. Пока играем по честному слову.",
        )


async def mute_player(bot: Bot, game: Game, p: Player) -> None:
    """Выбывший игрок получает личное сообщение и (если можно) теряет право писать в чат."""
    try:
        await bot.send_message(p.id, "💀 Ты выбыл из игры. Теперь ты зритель: не подсказывай живым!")
    except TelegramAPIError:
        pass
    if not game.can_mute:
        return
    try:
        await bot.restrict_chat_member(game.chat_id, p.id, permissions=ChatPermissions(can_send_messages=False))
        game.muted.add(p.id)
    except TelegramAPIError:
        log.info("не удалось заглушить %s (возможно, он админ)", p.id)


async def unmute_all(bot: Bot, game: Game) -> None:
    """Возвращает право писать всем, кого заглушил бот (права чата по умолчанию)."""
    if not game.muted:
        return
    perms = None
    try:
        perms = (await bot.get_chat(game.chat_id)).permissions
    except TelegramAPIError:
        pass
    for uid in list(game.muted):
        try:
            await bot.restrict_chat_member(game.chat_id, uid, permissions=perms or FULL_PERMISSIONS)
        except TelegramAPIError:
            log.warning("не удалось вернуть право писать игроку %s", uid)
    game.muted.clear()


async def safe_edit(bot: Bot, chat_id: int, message_id: int | None, text: str,
                    markup: InlineKeyboardMarkup | None = None) -> None:
    if message_id is None:
        return
    try:
        await bot.edit_message_text(text, chat_id=chat_id, message_id=message_id, reply_markup=markup)
    except TelegramBadRequest:
        pass  # «message is not modified» и подобное


# ---------------------------------------------------------------- лобби
def lobby_text(game: Game) -> str:
    lines = [
        f"🎭 <b>Мафия</b> — набор игроков ({len(game.players)}/{MAX_PLAYERS})",
        f"Для старта нужно минимум {MIN_PLAYERS}.",
        "",
    ]
    lines += [f"• {mention(p)}" for p in game.players.values()] or ["Пока никого."]
    lines += ["", "Нажми «Присоединиться». Если бот не может написать тебе в личку, "
                  "сначала открой его и нажми Start."]
    return "\n".join(lines)


def lobby_markup() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="➕ Присоединиться / выйти", callback_data="lobby:join")
    b.button(text="▶️ Старт", callback_data="lobby:start")
    if BOT_USERNAME:
        b.button(text="🤖 Открыть бота", url=f"https://t.me/{BOT_USERNAME}")
    b.adjust(2, 1)
    return b.as_markup()


async def refresh_lobby(bot: Bot, game: Game) -> None:
    await safe_edit(bot, game.chat_id, game.lobby_message_id, lobby_text(game), lobby_markup())


# ---------------------------------------------------------------- ход игры
def role_intro(game: Game, p: Player) -> str:
    text = f"Твоя роль: <b>{ROLE_TITLES[p.role]}</b>\n\n"
    if p.role == Role.MAFIA:
        mates = [html.escape(m.name) for m in game.players.values() if m.role == Role.MAFIA and m.id != p.id]
        text += "Каждую ночь мафия выбирает жертву. Днём не выдавай себя."
        if mates:
            text += "\nТвои союзники: " + ", ".join(mates)
    elif p.role == Role.COMMISSAR:
        text += "Каждую ночь ты проверяешь одного игрока и узнаёшь, мафия он или нет."
    elif p.role == Role.DOCTOR:
        text += "Каждую ночь ты спасаешь одного игрока — можно и себя."
    elif p.role == Role.MANIAC:
        text += ("Ты играешь сам за себя. Каждую ночь убиваешь одного игрока. Комиссар увидит тебя как "
                 "«не мафию». Ты побеждаешь, если мафии не осталось, а живых — ты и не больше одного "
                 "другого игрока.")
    elif p.role == Role.LOVER:
        text += ("Ты играешь за город. Каждую ночь навещаешь одного игрока — и он не может выполнить своё "
                 "ночное действие. Два раза подряд к одному и тому же ходить нельзя.")
    else:
        text += "Ночью ты спишь. Днём вычисляй мафию и голосуй."
    return text


def roles_summary(game: Game) -> str:
    """Состав ролей для объявления в чате (без имён)."""
    counts: dict[Role, int] = {}
    for p in game.players.values():
        counts[p.role] = counts.get(p.role, 0) + 1
    parts = []
    for role in (Role.MAFIA, Role.MANIAC, Role.COMMISSAR, Role.DOCTOR, Role.LOVER, Role.CIVILIAN):
        if counts.get(role):
            parts.append(f"{ROLE_TITLES[role]} — {counts[role]}")
    return "Роли в игре: " + ", ".join(parts)


async def launch_game(bot: Bot, game: Game) -> None:
    game.start()
    await safe_edit(bot, game.chat_id, game.lobby_message_id,
                    "🎭 <b>Мафия</b> — игра началась! Роли отправлены в личные сообщения.")
    for p in game.players.values():
        try:
            await bot.send_message(p.id, role_intro(game, p))
        except TelegramAPIError:
            log.warning("не удалось отправить роль игроку %s", p.id)
            await bot.send_message(game.chat_id, f"⚠️ {mention(p)}, не получилось написать тебе в личку. "
                                                 "Открой бота и нажми Start, иначе пропустишь свои ночные действия.")
    await check_mute_rights(bot, game)
    await bot.send_message(
        game.chat_id,
        f"Игроков: {len(game.players)}.\n{roles_summary(game)}\n\n{alive_list(game)}",
    )
    await begin_night(bot, game)


def night_prompt(p: Player) -> str:
    if p.role == Role.MAFIA:
        return "🔫 <b>Мафия, выбери жертву:</b>"
    if p.role == Role.COMMISSAR:
        return "🕵️ <b>Комиссар, кого проверим этой ночью?</b>"
    if p.role == Role.MANIAC:
        return "🔪 <b>Маньяк, кого убьёшь этой ночью?</b>"
    if p.role == Role.LOVER:
        return "💋 <b>Любовница, к кому придёшь этой ночью?</b>"
    return "💉 <b>Доктор, кого спасаем этой ночью?</b>"


async def begin_night(bot: Bot, game: Game) -> None:
    game.begin_night()
    caption = (
        f"🌙 <b>Ночь {game.round}</b>\n"
        "Город засыпает. Те, у кого есть ночные роли, — проверьте личные сообщения от бота.\n\n"
        f"Живые ({len(game.alive())}):\n{alive_list(game)}"
    )
    await send_anim(bot, game.chat_id, "night", caption)

    for p in game.alive():
        targets = game.night_targets(p)
        if not targets:
            continue
        kb = InlineKeyboardBuilder()
        for t in targets:
            kb.button(text=short(t), callback_data=f"night:{game.chat_id}:{t.id}")
        kb.adjust(2)
        try:
            await bot.send_message(p.id, night_prompt(p), reply_markup=kb.as_markup())
        except TelegramAPIError:
            log.warning("не удалось отправить ночное меню игроку %s", p.id)

    spawn(phase_timer(bot, game, game.token, game.night_seconds, end_night))


async def phase_timer(bot: Bot, game: Game, token: int, seconds: int, action) -> None:
    await asyncio.sleep(seconds)
    async with game.lock:
        if game.token != token or game.phase == Phase.OVER:
            return
        try:
            await action(bot, game)
        except Exception:  # noqa: BLE001
            log.exception("ошибка в таймере фазы")


async def deliver_night_reports(bot: Bot, game: Game) -> None:
    """Личные итоги ночи: кого навестила любовница и результат проверки комиссара."""
    blocked = game.players.get(game.lover_target) if game.lover_target is not None else None
    if blocked:
        note = "💋 Этой ночью к тебе наведалась любовница."
        if blocked.role in (Role.MAFIA, Role.COMMISSAR, Role.DOCTOR, Role.MANIAC):
            note += " Твоё ночное действие не сработало."
        try:
            await bot.send_message(blocked.id, note)
        except TelegramAPIError:
            pass
    if game.has_role(Role.LOVER):  # без любовницы комиссар получает результат сразу
        report = game.check_report()
        if report:
            commissar, target, is_mafia = report
            verdict = "МАФИЯ 🔫" if is_mafia else "не мафия ✅"
            try:
                await bot.send_message(commissar.id, f"🕵️ Результат проверки: <b>{html.escape(target.name)}</b> — {verdict}")
            except TelegramAPIError:
                pass


async def end_night(bot: Bot, game: Game) -> None:
    victims = game.resolve_night()
    await deliver_night_reports(bot, game)
    game.begin_day()
    if not victims:
        news = "Этой ночью никто не погиб."
    elif len(victims) == 1:
        news = f"Этой ночью был убит {mention(victims[0])} — {ROLE_TITLES[victims[0].role]}."
    else:
        news = "Этой ночью погибли:\n" + "\n".join(f"• {mention(v)} — {ROLE_TITLES[v.role]}" for v in victims)
    await send_anim(bot, game.chat_id, "day", f"☀️ <b>День {game.round}</b>\n{news}")

    for v in victims:
        await mute_player(bot, game, v)
    winner = game.winner()
    if winner:
        await finish(bot, game, winner)
        return
    if victims and game.last_breath:
        game.last_queue = [v.id for v in victims[1:]]
        await begin_last(bot, game, victims[0], after="discussion")
        return
    await start_discussion(bot, game)


async def start_discussion(bot: Bot, game: Game) -> None:
    game.begin_day()
    msg = await bot.send_message(
        game.chat_id,
        f"💬 Обсуждайте! До голосования {game.day_seconds} сек. Если все готовы — жмите кнопку ниже.\n\n"
        f"Живые ({len(game.alive())}):\n{alive_list(game)}",
        reply_markup=skip_markup(game),
    )
    game.day_message_id = msg.message_id
    spawn(phase_timer(bot, game, game.token, game.day_seconds, begin_vote))


# ---------------------------------------------------------------- последний вздох
LAST_INTROS = [
    "🕯 <b>Последний вздох</b>\n{m} покидает игру, но ещё дышит — и, кажется, хочет сказать что-то напоследок.",
    "⚰️ <b>Последнее слово</b>\nСвет в глазах {m} меркнет, губы ещё шевелятся… Что прозвучит напоследок?",
    "🌫 <b>Из тумана доносится шёпот</b>\n{m} цепляется за жизнь ради одной последней фразы.",
]
LAST_DELIVERED = [
    "🕯 <b>Последний вздох — {m}</b>\n\nДрожащие губы шепчут:\n\n<blockquote>«{t}»</blockquote>\nИ наступает тишина.",
    "⚰️ <b>Последние слова — {m}</b>\n\nКак эхо из-под земли, звучит:\n\n<blockquote>«{t}»</blockquote>\nСвет гаснет навсегда.",
    "🌫 <b>Голос {m} из тумана</b>\n\n<blockquote>«{t}»</blockquote>\nГолос затихает… Город запомнит эти слова.",
]
LAST_DENIED = [
    "🤐 Город решил не слушать. Последние слова {m} остались несказанными.",
    "🔇 Большинство против. {m} уходит молча — тишина тоже ответ.",
]
LAST_TIMEOUT = [
    "⌛ Время вышло. Последние слова {m} растворились в тишине.",
    "🌑 У {m} не нашлось слов — или не хватило сил. Занавес.",
]


def last_vote_text(game: Game) -> str:
    yes, no = game.last_counts()
    return (
        f"{game.last_intro}\n\n"
        f"Выслушаем? Решает город — голосуют все живые ({LAST_VOTE_SECONDS} сек).\n\n"
        f"👂 Выслушать: {yes}   ·   🤐 Не нужно: {no}\n"
        f"Проголосовали: {len(game.last_votes)}/{len(game.alive())}"
    )


def last_vote_markup() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="👂 Выслушать", callback_data="last:y")
    kb.button(text="🤐 Не нужно", callback_data="last:n")
    return kb.as_markup()


async def begin_last(bot: Bot, game: Game, victim: Player, after: str) -> None:
    game.begin_last(victim.id, after)
    # текст интро выбирается один раз, чтобы при обновлении счётчика он не прыгал
    intro = random.choice(LAST_INTROS).format(m=mention(victim))
    game.last_intro = intro
    msg = await bot.send_message(game.chat_id, last_vote_text(game), reply_markup=last_vote_markup())
    game.last_message_id = msg.message_id
    spawn(phase_timer(bot, game, game.token, LAST_VOTE_SECONDS, last_vote_timeout))


async def last_vote_timeout(bot: Bot, game: Game) -> None:
    if game.last_stage == "vote":
        await resolve_last_vote(bot, game, bool(game.last_result(timed_out=True)))
    elif game.last_stage == "write":
        await last_write_timeout(bot, game)


async def resolve_last_vote(bot: Bot, game: Game, yes: bool) -> None:
    victim = game.players[game.last_player]
    if game.last_message_id:
        try:
            await bot.edit_message_reply_markup(chat_id=game.chat_id, message_id=game.last_message_id,
                                                reply_markup=None)
        except TelegramBadRequest:
            pass
    if not yes:
        await bot.send_message(game.chat_id, random.choice(LAST_DENIED).format(m=mention(victim)))
        await continue_after_last(bot, game)
        return
    try:
        await bot.send_message(
            victim.id,
            f"🕯 Город согласился тебя выслушать. Отправь мне <b>одно сообщение</b> "
            f"(до {LAST_MAX_CHARS} символов) — оно прозвучит в общем чате. У тебя {LAST_WRITE_SECONDS} сек.",
        )
    except TelegramAPIError:
        await bot.send_message(game.chat_id, random.choice(LAST_TIMEOUT).format(m=mention(victim)))
        await continue_after_last(bot, game)
        return
    game.last_stage = "write"
    game.token += 1
    await bot.send_message(
        game.chat_id,
        f"🤫 Город согласился. Тишина в зале… Слово предоставляется {mention(victim)}.",
    )
    spawn(phase_timer(bot, game, game.token, LAST_WRITE_SECONDS, last_vote_timeout))


async def last_write_timeout(bot: Bot, game: Game) -> None:
    victim = game.players[game.last_player]
    try:
        await bot.send_message(victim.id, "⌛ Время вышло — слова не прозвучали.")
    except TelegramAPIError:
        pass
    await bot.send_message(game.chat_id, random.choice(LAST_TIMEOUT).format(m=mention(victim)))
    await continue_after_last(bot, game)


async def deliver_last_words(bot: Bot, game: Game, text: str) -> None:
    victim = game.players[game.last_player]
    await bot.send_message(
        game.chat_id,
        random.choice(LAST_DELIVERED).format(m=mention(victim), t=html.escape(text)),
    )
    await continue_after_last(bot, game)


async def continue_after_last(bot: Bot, game: Game) -> None:
    after = game.last_after
    game.last_stage = ""
    game.last_player = None
    if game.last_queue:  # погибло двое — слово следующему
        await begin_last(bot, game, game.players[game.last_queue.pop(0)], after)
        return
    if after == "night":
        await begin_night(bot, game)
    else:
        await start_discussion(bot, game)


async def accept_last_words(bot: Bot, message: Message) -> None:
    """Личное сообщение от выбывшего игрока, которому город дал последнее слово."""
    uid = message.from_user.id
    game = next((g for g in games.values()
                 if g.phase == Phase.LAST and g.last_stage == "write" and g.last_player == uid), None)
    if game is None:
        return
    async with game.lock:
        if game.phase != Phase.LAST or game.last_stage != "write" or game.last_player != uid:
            return
        text = " ".join((message.text or "").split())
        if not text:
            return
        if len(text) > LAST_MAX_CHARS:
            text = text[: LAST_MAX_CHARS - 1].rstrip() + "…"
        await message.answer("✅ Твои слова переданы.")
        await deliver_last_words(bot, game, text)


def skip_markup(game: Game) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=f"⏩ К голосованию ({len(game.skip_votes)}/{game.skip_needed()})", callback_data="skip:go")
    return kb.as_markup()


def vote_text(game: Game) -> str:
    lines = [f"🗳 <b>Голосование, день {game.round}</b>", f"Время: {game.vote_seconds} сек. Кого изгоняем?", ""]
    by_target: dict[int, list[str]] = {}
    for voter_id, target_id in game.votes.items():
        by_target.setdefault(target_id, []).append(html.escape(game.players[voter_id].name))
    for p in game.alive():
        voters = by_target.get(p.id, [])
        lines.append(f"• {mention(p)} — {len(voters)}" + (f" ({', '.join(voters)})" if voters else ""))
    skipped = by_target.get(0, [])
    lines.append(f"• Никого — {len(skipped)}" + (f" ({', '.join(skipped)})" if skipped else ""))
    lines.append(f"\nПроголосовали: {len(game.votes)}/{len(game.alive())}")
    return "\n".join(lines)


def vote_markup(game: Game) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for p in game.alive():
        kb.button(text=short(p), callback_data=f"vote:{p.id}")
    kb.button(text="🤷 Никого", callback_data="vote:0")
    kb.adjust(2)
    return kb.as_markup()


async def begin_vote(bot: Bot, game: Game) -> None:
    game.begin_vote()
    if game.day_message_id:
        try:
            await bot.edit_message_reply_markup(chat_id=game.chat_id, message_id=game.day_message_id,
                                                reply_markup=None)
        except TelegramBadRequest:
            pass
    msg = await bot.send_message(game.chat_id, vote_text(game), reply_markup=vote_markup(game))
    game.vote_message_id = msg.message_id
    spawn(phase_timer(bot, game, game.token, game.vote_seconds, end_vote))


async def end_vote(bot: Bot, game: Game) -> None:
    executed = game.resolve_vote()
    if game.vote_message_id:
        try:
            await bot.edit_message_reply_markup(chat_id=game.chat_id, message_id=game.vote_message_id,
                                                reply_markup=None)
        except TelegramBadRequest:
            pass
    if executed:
        await bot.send_message(
            game.chat_id,
            f"⚖️ Город принял решение: {mention(executed)} изгнан. Он был — {ROLE_TITLES[executed.role]}.",
        )
    else:
        await bot.send_message(game.chat_id, "⚖️ Голоса разошлись — сегодня никого не изгнали.")

    if executed:
        await mute_player(bot, game, executed)
    winner = game.winner()
    if winner:
        await finish(bot, game, winner)
        return
    if executed and game.last_breath:
        game.last_queue = []
        await begin_last(bot, game, executed, after="night")
        return
    await begin_night(bot, game)


async def finish(bot: Bot, game: Game, winner: str) -> None:
    game.phase = Phase.OVER
    games.pop(game.chat_id, None)
    await unmute_all(bot, game)
    if STATS:
        try:
            STATS.record_game([
                (p.id, p.name, p.role == Role.MAFIA, game.is_winner(p, winner))
                for p in game.players.values()
            ])
        except Exception:  # noqa: BLE001
            log.exception("не удалось сохранить статистику")
    titles = {
        "city": "🏆 <b>Победа города!</b> Вся мафия обезврежена.",
        "mafia": "🔫 <b>Победа мафии!</b> Город больше не может ей противостоять.",
        "maniac": "🔪 <b>Победа маньяка!</b> Он остался единственным, кто знает, чем закончилась эта история.",
        "draw": "🤝 <b>Ничья!</b> Победителей нет.",
    }
    title = titles[winner]
    roster = "\n".join(
        f"{'✅' if p.alive else '💀'} {mention(p)} — {ROLE_TITLES[p.role]}" for p in game.players.values()
    )
    await bot.send_message(game.chat_id, f"{title}\n\n{roster}\n\nСыграем ещё? Напиши /game")


# ---------------------------------------------------------------- команды
RULES = (
    "🎭 <b>Правила мафии</b>\n\n"
    "Игроки делятся на мафию и мирных жителей. Мафия хочет перебить город, город — найти всю мафию.\n\n"
    "🌙 <b>Ночь:</b> мафия выбирает жертву, комиссар проверяет игрока, доктор спасает одного. "
    "Все выбирают кнопками в личных сообщениях.\n"
    "☀️ <b>День:</b> бот объявляет, кто погиб. Игроки обсуждают и голосуют, кого изгнать.\n\n"
    "Побеждает город, если мафии не осталось, и мафия, если её стало не меньше, чем остальных.\n\n"
    "Если все готовы раньше таймера, больше половины живых могут нажать «К голосованию».\n"
    "🕯 Когда игрок выбывает, живые решают голосованием, дать ли ему «последний вздох» — "
    "одно прощальное сообщение, которое бот прочитает в чате.\n"
    "Статистика: /stats, рейтинг: /top. Настройки чата (для админов): /settings.\n"
    "⚔️ Игры на двоих (мини-мафия, дуэль, четыре в ряд) в личке с ботом: /duel.\n\n"
    "Роли: 4–6 игроков — 1 мафия и комиссар; 7–9 — 2 мафии, комиссар и доктор; 10+ — 3 мафии.\n"
    "🔪 От 8 игроков появляется маньяк: он играет сам за себя и убивает каждую ночь. "
    "Побеждает, если мафии не осталось, а живых — он и не больше одного другого игрока.\n"
    "💋 От 9 игроков появляется любовница (играет за город): каждую ночь она навещает одного игрока, "
    "и тот не может выполнить своё ночное действие."
)


def group_link() -> str:
    """Ссылка «добавить бота в группу»: сразу просит нужные права админа и при добавлении запускает набор."""
    return f"https://t.me/{BOT_USERNAME}?startgroup=play&admin=restrict_members"


def play_markup() -> InlineKeyboardMarkup | None:
    if not BOT_USERNAME:
        return None
    b = InlineKeyboardBuilder()
    b.button(text="🎲 Сыграть с друзьями", url=group_link())
    if WEBAPP_URL:
        b.button(text="🎮 Мини-игры", web_app=WebAppInfo(url=WEBAPP_URL))
    b.button(text="⚔️ Игра на двоих", callback_data="duel:menu")
    b.adjust(1)
    return b.as_markup()


@router.message(CommandStart(), F.chat.type == ChatType.PRIVATE)
async def cmd_start(message: Message) -> None:
    await message.answer(
        "👋 Привет! Я веду игру в мафию в групповых чатах.\n\n"
        "Нажми кнопку ниже, выбери группу — я сам запущу набор игроков. "
        "Остальным участникам нужно будет нажать «Присоединиться» и один раз открыть меня, чтобы я мог "
        "прислать роль в личку.\n\n"
        "Правила: /rules",
        reply_markup=play_markup(),
    )


@router.message(Command("rules", "help"))
async def cmd_rules(message: Message) -> None:
    await message.answer(RULES)


SETTING_TOGGLES = ("maniac", "lover", "last")
SETTING_OPTIONS = {"night": (30, 60, 90), "day": (60, 120, 180), "vote": (30, 45, 60)}


def default_settings() -> dict:
    return {
        "maniac": MANIAC_MIN_PLAYERS != 0,
        "lover": LOVER_MIN_PLAYERS != 0,
        "last": LAST_BREATH,
        "night": NIGHT_SECONDS,
        "day": DAY_SECONDS,
        "vote": VOTE_SECONDS,
    }


def get_settings(chat_id: int) -> dict:
    return SETTINGS.get(chat_id) if SETTINGS else default_settings()


def toggle_setting(settings: dict, key: str) -> dict:
    """Переключает флаг или переходит к следующему варианту времени."""
    s = dict(settings)
    if key in SETTING_TOGGLES:
        s[key] = not s[key]
    elif key in SETTING_OPTIONS:
        options = SETTING_OPTIONS[key]
        s[key] = options[(options.index(s[key]) + 1) % len(options)] if s[key] in options else options[0]
    return s


def settings_text(s: dict) -> str:
    return (
        "⚙️ <b>Настройки игры в этом чате</b>\n"
        "Нажимай кнопки, чтобы переключать. Изменения работают со следующей партии.\n\n"
        "Роли «маньяк» и «любовница» появляются, когда игроков хватает "
        f"(маньяк — от {MANIAC_MIN_PLAYERS or 8}, любовница — от {LOVER_MIN_PLAYERS or 9})."
    )


def settings_markup(s: dict) -> InlineKeyboardMarkup:
    onoff = lambda v: "вкл" if v else "выкл"  # noqa: E731
    b = InlineKeyboardBuilder()
    b.button(text=f"🔪 Маньяк: {onoff(s['maniac'])}", callback_data="set:maniac")
    b.button(text=f"💋 Любовница: {onoff(s['lover'])}", callback_data="set:lover")
    b.button(text=f"🕯 Последний вздох: {onoff(s['last'])}", callback_data="set:last")
    b.button(text=f"🌙 Ночь: {s['night']} с", callback_data="set:night")
    b.button(text=f"☀️ Обсуждение: {s['day']} с", callback_data="set:day")
    b.button(text=f"🗳 Голосование: {s['vote']} с", callback_data="set:vote")
    b.adjust(1, 1, 1, 3)
    return b.as_markup()


def new_game(chat_id: int, host_id: int) -> Game:
    """Партия с настройками чата (или значениями по умолчанию)."""
    s = get_settings(chat_id)
    return Game(
        chat_id=chat_id, host_id=host_id, soft_start=SOFT_START,
        maniac_min=(MANIAC_MIN_PLAYERS or 8) if s["maniac"] else 10**6,
        lover_min=(LOVER_MIN_PLAYERS or 9) if s["lover"] else 10**6,
        night_seconds=s["night"], day_seconds=s["day"], vote_seconds=s["vote"], last_breath=s["last"],
    )


async def is_chat_admin(bot: Bot, chat_id: int, user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(chat_id, user_id)
    except TelegramAPIError:
        return False
    return member.status in (ChatMemberStatus.CREATOR, ChatMemberStatus.ADMINISTRATOR)


@router.message(Command("settings"))
async def cmd_settings(message: Message, bot: Bot) -> None:
    if message.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
        await message.answer("У каждого чата свои настройки — открой /settings в группе.")
        return
    if not await is_chat_admin(bot, message.chat.id, message.from_user.id):
        await message.reply("Менять настройки могут только админы чата.")
        return
    s = get_settings(message.chat.id)
    await message.answer(settings_text(s), reply_markup=settings_markup(s))


@router.callback_query(F.data.startswith("set:"))
async def cb_settings(cb: CallbackQuery, bot: Bot) -> None:
    key = cb.data.split(":", 1)[1]
    if key not in SETTING_TOGGLES and key not in SETTING_OPTIONS:
        await cb.answer()
        return
    chat_id = cb.message.chat.id
    if not await is_chat_admin(bot, chat_id, cb.from_user.id):
        await cb.answer("Менять настройки могут только админы чата", show_alert=True)
        return
    s = toggle_setting(get_settings(chat_id), key)
    if SETTINGS:
        SETTINGS.save(chat_id, s)
    await cb.answer("Сохранено")
    await safe_edit(bot, chat_id, cb.message.message_id, settings_text(s), settings_markup(s))


async def open_lobby(message: Message) -> None:
    if message.chat.id in games:
        await message.reply("В этом чате игра уже идёт или собирается. Остановить: /cancel")
        return
    game = new_game(message.chat.id, message.from_user.id)
    games[message.chat.id] = game
    msg = await message.answer(lobby_text(game), reply_markup=lobby_markup())
    game.lobby_message_id = msg.message_id


@router.message(Command("game"))
async def cmd_game(message: Message, bot: Bot) -> None:
    if message.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
        await message.answer("Мафия играется в группах. Нажми кнопку — выберешь чат с друзьями, "
                             "а набор игроков я запущу сам.", reply_markup=play_markup())
        return
    await open_lobby(message)


@router.message(CommandStart(), F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}))
async def cmd_start_group(message: Message, command: CommandObject) -> None:
    """Бота добавили в группу по кнопке «Сыграть с друзьями» — сразу открываем набор."""
    if command.args == "play":
        await open_lobby(message)


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, bot: Bot) -> None:
    game = games.get(message.chat.id)
    if not game:
        await message.reply("Сейчас нет активной игры.")
        return
    if not await can_manage(bot, game, message.from_user.id):
        await message.reply("Остановить игру может её создатель или админ чата.")
        return
    game.phase = Phase.OVER
    games.pop(message.chat.id, None)
    await unmute_all(bot, game)
    await message.answer("🛑 Игра отменена. Новая: /game")


# ---------------------------------------------------------------- кнопки лобби
@router.callback_query(F.data == "lobby:join")
async def cb_join(cb: CallbackQuery, bot: Bot) -> None:
    game = games.get(cb.message.chat.id)
    if not game or game.phase != Phase.LOBBY:
        await cb.answer("Набор уже закрыт", show_alert=True)
        return
    user = cb.from_user
    async with game.lock:
        if user.id in game.players:
            del game.players[user.id]
            await cb.answer("Ты вышел из игры")
        else:
            if len(game.players) >= MAX_PLAYERS:
                await cb.answer("Мест больше нет", show_alert=True)
                return
            try:
                await bot.send_message(
                    user.id,
                    f"✅ Ты в игре в чате «{html.escape(cb.message.chat.title or 'группа')}». "
                    "Жди старта — роль придёт сюда.",
                )
            except (TelegramForbiddenError, TelegramBadRequest):
                await cb.answer("Сначала открой бота (кнопка «Открыть бота»), нажми Start и вернись сюда.",
                                show_alert=True)
                return
            game.players[user.id] = Player(user.id, user.full_name)
            await cb.answer("Ты в игре!")
        await refresh_lobby(bot, game)


@router.callback_query(F.data == "lobby:start")
async def cb_start(cb: CallbackQuery, bot: Bot) -> None:
    game = games.get(cb.message.chat.id)
    if not game or game.phase != Phase.LOBBY:
        await cb.answer("Набор уже закрыт", show_alert=True)
        return
    async with game.lock:
        if game.phase != Phase.LOBBY:
            await cb.answer()
            return
        if not await can_manage(bot, game, cb.from_user.id):
            await cb.answer("Начать может создатель игры или админ чата", show_alert=True)
            return
        if len(game.players) < MIN_PLAYERS:
            await cb.answer(f"Нужно минимум {MIN_PLAYERS} игроков", show_alert=True)
            return
        await cb.answer("Поехали!")
        await launch_game(bot, game)


# ---------------------------------------------------------------- ночные действия (в личке)
@router.callback_query(F.data.startswith("night:"))
async def cb_night(cb: CallbackQuery, bot: Bot) -> None:
    try:
        _, chat_s, target_s = cb.data.split(":")
        chat_id, target_id = int(chat_s), int(target_s)
    except ValueError:
        await cb.answer()
        return
    game = games.get(chat_id)
    if not game:
        await cb.answer("Эта игра уже закончилась", show_alert=True)
        return
    async with game.lock:
        if game.phase != Phase.NIGHT:
            await cb.answer("Ночь уже закончилась", show_alert=True)
            return
        me = game.players.get(cb.from_user.id)
        err = game.night_action(cb.from_user.id, target_id)
        if err or me is None:
            await cb.answer(err or "Ты не в этой игре", show_alert=True)
            return
        target = game.players[target_id]
        await cb.answer("Выбор принят")

        if me.role == Role.MAFIA:
            result = f"🔫 Жертва выбрана: <b>{html.escape(target.name)}</b>"
            for mate in game.alive_by(Role.MAFIA):
                if mate.id != me.id:
                    try:
                        await bot.send_message(mate.id, f"🔫 {html.escape(me.name)} выбрал(а): "
                                                        f"<b>{html.escape(target.name)}</b>")
                    except TelegramAPIError:
                        pass
        elif me.role == Role.COMMISSAR:
            if game.has_role(Role.LOVER):  # любовница может сорвать проверку, поэтому результат придёт утром
                result = f"🕵️ Проверяем: <b>{html.escape(target.name)}</b>. Результат узнаешь утром."
            else:
                verdict = "МАФИЯ 🔫" if target.role == Role.MAFIA else "не мафия ✅"
                result = f"🕵️ Результат проверки: <b>{html.escape(target.name)}</b> — {verdict}"
        elif me.role == Role.LOVER:
            result = f"💋 Этой ночью ты навестишь: <b>{html.escape(target.name)}</b>"
        elif me.role == Role.MANIAC:
            result = f"🔪 Жертва выбрана: <b>{html.escape(target.name)}</b>"
        else:
            result = f"💉 Ты охраняешь: <b>{html.escape(target.name)}</b>"
        try:
            await cb.message.edit_text(result)
        except TelegramBadRequest:
            pass

        if game.night_done():
            await end_night(bot, game)


# ---------------------------------------------------------------- досрочное голосование
@router.callback_query(F.data == "skip:go")
async def cb_skip(cb: CallbackQuery, bot: Bot) -> None:
    game = games.get(cb.message.chat.id)
    if not game:
        await cb.answer("Игры нет", show_alert=True)
        return
    async with game.lock:
        if game.phase != Phase.DAY:
            await cb.answer("Обсуждение уже закончилось", show_alert=True)
            return
        err = game.cast_skip(cb.from_user.id)
        if err:
            await cb.answer(err, show_alert=True)
            return
        await cb.answer("Голос учтён")
        if game.skip_enough():
            await begin_vote(bot, game)
        else:
            try:
                await bot.edit_message_reply_markup(chat_id=game.chat_id, message_id=game.day_message_id,
                                                    reply_markup=skip_markup(game))
            except TelegramBadRequest:
                pass


# ---------------------------------------------------------------- последний вздох (кнопки и личка)
@router.callback_query(F.data.in_({"last:y", "last:n"}))
async def cb_last(cb: CallbackQuery, bot: Bot) -> None:
    game = games.get(cb.message.chat.id)
    if not game:
        await cb.answer("Игры нет", show_alert=True)
        return
    async with game.lock:
        if game.phase != Phase.LAST or game.last_stage != "vote":
            await cb.answer("Голосование уже закончилось", show_alert=True)
            return
        err = game.last_cast(cb.from_user.id, cb.data == "last:y")
        if err:
            await cb.answer(err, show_alert=True)
            return
        await cb.answer("Голос принят")
        result = game.last_result()
        if result is not None:
            await resolve_last_vote(bot, game, result)
        else:
            await safe_edit(bot, game.chat_id, game.last_message_id, last_vote_text(game), last_vote_markup())


@router.message(F.chat.type == ChatType.PRIVATE, F.text, ~F.text.startswith("/"))
async def on_private_text(message: Message, bot: Bot) -> None:
    await accept_last_words(bot, message)


# ---------------------------------------------------------------- статистика
@router.message(Command("stats"))
async def cmd_stats(message: Message) -> None:
    row = STATS.get(message.from_user.id) if STATS else None
    if not row:
        await message.reply("У тебя пока нет сыгранных партий. Начни: /game")
        return
    await message.reply(
        f"📊 <b>{html.escape(row.name)}</b>\n"
        f"Партий: {row.games}, побед: {row.wins} ({row.winrate}%)\n"
        f"За мафию: {row.mafia_games} партий, {row.mafia_wins} побед"
    )


@router.message(Command("top"))
async def cmd_top(message: Message) -> None:
    rows = STATS.top(10) if STATS else []
    if not rows:
        await message.reply("Рейтинг пока пуст — сыграйте первую партию: /game")
        return
    medals = ["🥇", "🥈", "🥉"]
    lines = ["🏆 <b>Лучшие игроки</b>", ""]
    for i, r in enumerate(rows):
        mark = medals[i] if i < 3 else f"{i + 1}."
        lines.append(f"{mark} {html.escape(r.name)} — {r.wins} побед из {r.games} ({r.winrate}%)")
    await message.reply("\n".join(lines))


# ---------------------------------------------------------------- голосование (в группе)
@router.callback_query(F.data.startswith("vote:"))
async def cb_vote(cb: CallbackQuery, bot: Bot) -> None:
    game = games.get(cb.message.chat.id)
    if not game:
        await cb.answer("Игры нет", show_alert=True)
        return
    try:
        target_id = int(cb.data.split(":")[1])
    except (ValueError, IndexError):
        await cb.answer()
        return
    async with game.lock:
        if game.phase != Phase.VOTE:
            await cb.answer("Голосование закончилось", show_alert=True)
            return
        err = game.cast_vote(cb.from_user.id, target_id)
        if err:
            await cb.answer(err, show_alert=True)
            return
        await cb.answer("Голос принят")
        if game.all_voted():
            await end_vote(bot, game)
        else:
            await safe_edit(bot, game.chat_id, game.vote_message_id, vote_text(game), vote_markup(game))


# ---------------------------------------------------------------- запуск
def make_web_app() -> web.Application:
    async def health(_: web.Request) -> web.Response:
        return web.Response(text="Mafia bot is running")

    async def health_json(_: web.Request) -> web.Response:
        return web.json_response({"status": "ok", "games": len(games), "uptime_sec": int(time.time() - STARTED_AT)})

    async def index(_: web.Request) -> web.StreamResponse:
        return web.FileResponse(WEBAPP_DIR / "index.html", headers={"Cache-Control": "no-cache"})

    async def cache_heavy(request: web.Request, response: web.StreamResponse) -> None:
        # звуки и модели не перекачиваются при каждом заходе: трафик хостинга ограничен
        path = request.path
        if response.status not in (200, 206, 304) or not path.startswith("/app/"):
            return
        if path.startswith("/app/voice/"):  # имя записи уникально, она не меняется
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        elif path.endswith((".mp3", ".glb")) or path.startswith("/app/vendor/"):
            response.headers["Cache-Control"] = "public, max-age=604800"

    app = web.Application()
    app.on_response_prepare.append(cache_heavy)
    app.router.add_get("/", health)
    app.router.add_get("/health", health_json)
    app.router.add_get("/app", index)
    app.router.add_get("/app/", index)
    app.router.add_static("/app/", WEBAPP_DIR)  # games.js и прочие файлы Mini App
    return app


async def start_web() -> None:
    """Мини-сервер: отвечает хостингу вроде Render и отдаёт Mini App с играми."""
    port = env_int("PORT", 0)
    if not port:
        return
    runner = web.AppRunner(make_web_app())
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", port).start()
    log.info("web-сервер на порту %s", port)


async def keepalive(url: str, interval: float) -> None:
    """Регулярно обращается к собственному публичному адресу, чтобы Render не усыплял сервис."""
    timeout = aiohttp.ClientTimeout(total=15)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        while True:
            try:
                async with session.get(url) as resp:
                    await resp.read()
            except Exception as e:  # noqa: BLE001 — сбой пинга не должен ронять бота
                log.debug("самопинг не удался: %s", e)
            await asyncio.sleep(interval)


async def main() -> None:
    global BOT_USERNAME, BOT_ID, STATS, SETTINGS
    if not BOT_TOKEN:
        raise SystemExit("Задай переменную окружения BOT_TOKEN (токен от @BotFather)")
    bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    me = await bot.get_me()
    BOT_USERNAME, BOT_ID = me.username or "", me.id
    duels.BOT_USERNAME = BOT_USERNAME
    STATS = Stats(DB_PATH)
    SETTINGS = ChatSettings(DB_PATH, default_settings())
    dp = Dispatcher()
    dp.include_router(duels.router)  # раньше основного: ссылки-приглашения /start duel_… должны попасть сюда
    dp.include_router(router)
    await bot.set_my_commands([
        BotCommand(command="game", description="Начать набор в мафию"),
        BotCommand(command="cancel", description="Остановить игру"),
        BotCommand(command="duel", description="Игры на двоих"),
        BotCommand(command="settings", description="Настройки игры (для админов)"),
        BotCommand(command="stats", description="Моя статистика"),
        BotCommand(command="top", description="Рейтинг игроков"),
        BotCommand(command="rules", description="Правила"),
    ])
    if WEBAPP_URL:
        try:
            await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="🎮 Игры", web_app=WebAppInfo(url=WEBAPP_URL)))
        except TelegramAPIError:
            log.warning("не удалось поставить кнопку меню Mini App")
    await start_web()
    if env_int("PORT", 0) and KEEPALIVE_URL and os.getenv("KEEPALIVE", "1") == "1":
        spawn(keepalive(KEEPALIVE_URL, KEEPALIVE_INTERVAL))
        log.info("самопинг включён: %s каждые %s с", KEEPALIVE_URL, KEEPALIVE_INTERVAL)
    else:
        log.info("самопинг выключен (нет PORT или адреса сервиса)")
    log.info("бот @%s запущен (Mini App: %s)", BOT_USERNAME, WEBAPP_URL or "выключен")
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    asyncio.run(main())
