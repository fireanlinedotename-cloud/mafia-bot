"""Игра против бота: ходы бота, полные партии, реванш, кнопка в Telegram.

Запуск:  python tests/test_duels_bot.py
"""
import asyncio
import os
import random
import sys
import types

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import botai as B  # noqa: E402
import duels as D  # noqa: E402
import twoplayer as T  # noqa: E402

D.BOT_DELAY = 0


class FakeBot:
    def __init__(self):
        self.mid = 1000
        self.texts = {}
        self.sent_to = []

    async def send_message(self, chat_id, text, reply_markup=None, **kw):
        self.mid += 1
        self.sent_to.append(chat_id)
        self.texts[(chat_id, self.mid)] = text
        return types.SimpleNamespace(message_id=self.mid)

    async def edit_message_text(self, text, chat_id=None, message_id=None, reply_markup=None, **kw):
        self.sent_to.append(chat_id)
        self.texts[(chat_id, message_id)] = text
        return True

    def last_text(self, uid):
        items = [(k, v) for k, v in self.texts.items() if k[0] == uid]
        return max(items, key=lambda kv: kv[0][1])[1] if items else ""


def reset():
    D.matches.clear(); D.user_match.clear(); D.queue.clear()


class FakeCb:
    def __init__(self, data, uid=7, name="Аня"):
        self.data = data
        self.from_user = types.SimpleNamespace(id=uid, full_name=name)
        self.answers = []
        self.edits = []

        async def edit_text(text, reply_markup=None, **kw):
            self.edits.append(text)

        self.message = types.SimpleNamespace(chat=types.SimpleNamespace(type=D.ChatType.PRIVATE),
                                             message_id=55, edit_text=edit_text)

    async def answer(self, text="", show_alert=False):
        self.answers.append((text, show_alert))


async def start_vs_bot(bot, game, uid=7):
    cb = FakeCb(f"duel:bot:{game}", uid)
    await D.cb_duel(cb, bot)
    mid = D.user_match[uid]
    return D.matches[mid], cb


# ---------------------------------------------------------------- ИИ
def test_c4_ai_tactics():
    s = T.Connect4()
    # у бота (игрок 1) три в ряд в нижней строке: должен достроить четвёртую
    for col, who in ((0, 1), (1, 1), (2, 1)):
        s.grid[5][col] = who
    s.turn = 1
    assert B.c4_move(s, 1) == ("c", "3")
    # у соперника (игрок 0) три в ряд, у бота ничего: должен заблокировать
    s = T.Connect4()
    for col in (0, 1, 2):
        s.grid[5][col] = 0
    s.turn = 1
    assert B.c4_move(s, 1) == ("c", "3")
    # не подставляет победный ход соперника сверху: в колонке 3 поверх хода бота соперник бы выиграл
    for _ in range(200):
        s = T.Connect4()
        s.grid[5] = [1, 1, 1, None, 1, 1, 1]
        s.grid[4] = [0, 0, 0, None, None, None, None]
        s.turn = 1
        col = int(B.c4_move(s, 1)[1])
        assert s.free(col)
    s = T.Connect4()
    s.grid[5] = [1, 1, 1, None, 1, 1, 1]
    s.grid[4] = [0, 0, 0, None, None, None, None]
    s.turn = 1
    assert B.c4_move(s, 1) == ("c", "3")           # бот сам выигрывает на дне колонки 3, это важнее


def test_duel_ai_is_legal_and_reasonable():
    rnd = random.Random(2)
    d = T.Duel()
    for _ in range(300):
        for me in (0, 1):
            act, arg = B.duel_move(d, me, rnd)
            assert act == "m" and arg in "sbr"
            mv = {"s": "shoot", "b": "block", "r": "reload"}[arg]
            assert mv in d.legal(me)
    d = T.Duel()
    d.bullets = [0, 0]
    picks = {B.duel_move(d, 0, rnd)[1] for _ in range(100)}
    assert "s" not in picks                      # без пуль не стреляет
    d.bullets = [2, 0]; d.blocks = [0, T.Duel.MAX_BLOCKS]
    assert B.duel_move(d, 0, rnd) == ("m", "s")  # враг больше не может блокировать


# ---------------------------------------------------------------- партии
async def human_move(bot, m, uid, rnd):
    """Случайный допустимый ход человека."""
    s = m.state
    p = m.players.index(uid)
    if m.game == "duel":
        mv = rnd.choice(s.legal(p))
        return await D.handle_action(bot, m, uid, "m", D.MOVE_BUTTONS[mv][1])
    if m.game == "c4":
        col = rnd.choice([c for c in range(s.COLS) if s.free(c)])
        return await D.handle_action(bot, m, uid, "c", str(col))
    if s.phase == "hide":
        a = ("h", str(rnd.randrange(T.HOUSES)))
    elif s.phase == "kill":
        reach = s.reach()
        a = ("k", str(rnd.choice(reach)) if reach and rnd.random() < 0.7 else "n")
    elif s.phase == "move":
        a = ("v", rnd.choice("-0+"))
    else:
        a = (rnd.choice("qqa"), str(rnd.randrange(T.HOUSES)))
    return await D.handle_action(bot, m, uid, *a)


async def test_full_games_vs_bot():
    rnd = random.Random(5)
    for game in T.GAMES:
        for _ in range(40):
            reset(); bot = FakeBot()
            m, cb = await start_vs_bot(bot, game)
            assert m.players.count(D.BOT_UID) == 1 and D.user_match == {7: m.id}
            for _ in range(500):
                if m.status != "playing":
                    break
                await D.bot_reply(bot, 7)                    # бот ходит, если очередь за ним
                if m.status != "playing":
                    break
                if m.players.index(7) in m.state.pending():
                    err = await human_move(bot, m, 7, rnd)
                    assert err is None, (game, err)
            assert m.status == "over", game
            assert D.BOT_UID not in set(bot.sent_to), "боту сообщения не отправляются"
            assert not D.user_match
            # реванш: бот соглашается сразу, начинается новая партия
            assert await D.handle_action(bot, m, 7, "rm") is None
            assert m.status == "closed"
            new = D.matches[D.user_match[7]]
            assert new.id != m.id and new.status == "playing" and new.swap == m.swap + 1
            await D.bot_reply(bot, 7)
            await D.handle_action(bot, new, 7, "x"); await D.handle_action(bot, new, 7, "y")
            assert new.status == "over" and new.state.winner == new.players.index(D.BOT_UID)


async def test_bot_moves_first_and_hides_secret():
    """Если очередь за ботом (c4 / мафия), он ходит сам; у человека-комиссара нет положения мафии."""
    for _ in range(30):
        reset(); bot = FakeBot()
        m, _cb = await start_vs_bot(bot, "mafia")
        await D.bot_reply(bot, 7)
        s = m.state
        me = m.players.index(7)
        if me == s.det:
            assert s.pos is not None and s.phase == "day"       # бот-мафия спряталась, убила/ушла
            assert "🥷" not in bot.last_text(7)
        else:
            assert s.pending() == [me]


async def test_busy_and_menu_button():
    reset(); bot = FakeBot()
    m, _ = await start_vs_bot(bot, "c4")
    cb = FakeCb("duel:bot:duel")
    await D.cb_duel(cb, bot)
    assert cb.answers and cb.answers[0][1] is True and "уже идёт" in cb.answers[0][0]
    assert str(D.intro_markup("c4")).count("duel:bot:c4") == 1
    reset()


async def test_timeout_vs_bot():
    old = D.TURN_SECONDS
    D.TURN_SECONDS = 0.05
    try:
        reset(); bot = FakeBot()
        m, _ = await start_vs_bot(bot, "c4")
        await D.bot_reply(bot, 7)
        await asyncio.sleep(0.2)
        assert m.status == "over"
        assert m.state.winner == m.players.index(D.BOT_UID) or m.state.winner is None
    finally:
        D.TURN_SECONDS = old


async def main():
    test_c4_ai_tactics()
    test_duel_ai_is_legal_and_reasonable()
    await test_full_games_vs_bot()
    await test_bot_moves_first_and_hides_secret()
    await test_busy_and_menu_button()
    await test_timeout_vs_bot()
    for t in list(D._background):
        t.cancel()
    print("OK: игра против бота")


asyncio.run(main())
