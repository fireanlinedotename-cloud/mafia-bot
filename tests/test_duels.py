"""Проверка игр на двоих: правила, поток партии через бота-пустышку и маршрутизация Telegram.

Запуск:  python tests/test_duels.py
"""
import asyncio
import datetime
import os
import random
import sys
import types

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import duels as D  # noqa: E402
import twoplayer as T  # noqa: E402


# ---------------------------------------------------------------- правила
def test_duel_rules():
    d = T.Duel()
    assert d.legal(0) == ["block", "reload"]                      # пуль нет — стрелять нельзя
    assert d.choose(0, "shoot") == "Так сейчас нельзя"
    d.choose(0, "reload"); d.choose(1, "reload")
    r = d.resolve()
    assert d.bullets == [1, 1] and r["dmg"] == [0, 0]
    d.choose(0, "shoot"); d.choose(1, "shoot")                    # оба стреляют — оба ранены
    d.resolve()
    assert d.hp == [2, 2] and d.bullets == [0, 0]
    d.choose(0, "reload"); d.choose(1, "reload"); d.resolve()
    d.choose(0, "shoot"); d.choose(1, "block"); d.resolve()       # выстрел в блок
    assert d.hp == [2, 2] and d.bullets == [0, 1]
    d.choose(0, "reload"); d.choose(1, "shoot"); d.resolve()      # перезарядка под огнём
    assert d.hp == [1, 2] and d.bullets == [1, 0]
    # блок больше двух раз подряд нельзя
    d = T.Duel()
    for _ in range(2):
        d.choose(0, "block"); d.choose(1, "reload"); d.resolve()
    assert "block" not in d.legal(0)
    # ничья, когда оба падают одновременно
    d = T.Duel(); d.hp = [1, 1]; d.bullets = [1, 1]
    d.choose(0, "shoot"); d.choose(1, "shoot"); d.resolve()
    assert d.over and d.winner is None
    # победа и сдача
    d = T.Duel(); d.hp = [3, 1]; d.bullets = [1, 0]
    d.choose(0, "shoot"); d.choose(1, "reload"); d.resolve()
    assert d.over and d.winner == 0
    d = T.Duel(); d.forfeit(0)
    assert d.over and d.winner == 1
    # лимит раундов: побеждает тот, у кого больше жизней
    d = T.Duel(); d.round = d.MAX_ROUNDS; d.hp = [2, 1]
    d.choose(0, "reload"); d.choose(1, "reload"); d.resolve()
    assert d.over and d.winner == 0


def test_connect4_rules():
    g = T.Connect4()
    assert g.drop(1, 0) is not None                                # ход чужой
    for col in (0, 1, 0, 1, 0, 1):
        assert g.drop(g.turn, col) is None
    assert not g.over
    g.drop(0, 0)                                                   # четвёртая в колонке
    assert g.over and g.winner == 0 and len(g.win_cells) >= 4
    assert g.drop(1, 3) == "Партия уже закончена"
    # диагональ
    g = T.Connect4()
    for col in (0, 1, 1, 2, 2, 3, 2, 3, 3, 6, 3):
        g.drop(g.turn, col)
    assert g.over and g.winner == 0
    # переполненная колонка и ничья
    g = T.Connect4()
    for _ in range(6):
        g.drop(g.turn, 0)
    assert g.drop(g.turn, 0) == "Колонка заполнена"
    # ничья: играем без «зевков», пока поле не заполнится без победителя
    rnd = random.Random(5)
    for _ in range(3000):
        g = T.Connect4()
        while not g.over:
            cols = [c for c in range(7) if g.free(c)]
            safe = [c for c in cols
                    if not g._win_from(max(r for r in range(6) if g.grid[r][c] is None), c, g.turn)]
            g.drop(g.turn, rnd.choice(safe or cols))
        if g.winner is None:
            assert all(g.grid[0][c] is not None for c in range(7)) and not g.win_cells
            return
    raise AssertionError("ничья не встретилась")


def test_minimafia_rules():
    g = T.MiniMafia(0)
    assert g.pending() == [0] and g.phase == "hide"
    assert g.kill(None) == "Сейчас нельзя"
    g.hide(3)
    assert g.reach() == [2, 3, 4]
    assert g.kill(6) == "Туда не дотянуться"
    g.kill(4)                                                      # труп в доме с индексом 4
    assert g.dead == {4} and g.kills == 1
    assert g.possible == {3, 4, 5}                                 # мафия стояла не дальше соседнего дома
    g.move(1)
    assert g.pos == 4 and g.phase == "day" and g.pending() == [1]
    assert g.possible == {2, 3, 4, 5, 6}                           # после хода круг расширился
    g.interrogate(4)                                               # мафия в доме 4 — шумно
    assert g.possible == {3, 4, 5} and g.pos in g.possible and g.phase == "kill"
    g = T.MiniMafia(0); g.hide(0); g.kill(None); g.move(0)
    g.interrogate(4)                                               # далеко от мафии — тихо
    assert 4 not in g.possible and all(T.dist(p, 4) >= 2 for p in g.possible) and g.pos in g.possible
    # арест в точку выигрывает, промах стоит ордера
    g = T.MiniMafia(1)
    g.hide(0); g.kill(None); g.move(0)
    assert g.arrests == 3
    g.arrest(5)
    assert g.arrests == 2 and 5 not in g.possible and g.phase == "kill"
    g.kill(None); g.move(0)
    g.arrest(0)
    assert g.over and g.winner == g.det
    # три промаха — победа мафии
    g = T.MiniMafia(0)
    g.hide(0)
    for h in (3, 4, 5):
        g.kill(None); g.move(0)
        g.arrest(h)
    assert g.over and g.winner == g.mafia
    # пять убийств — победа мафии
    g = T.MiniMafia(0)
    g.hide(0)
    for target in (0, 1, 2, 3, 4):                                 # каждую ночь убивает и сдвигается
        g.kill(target)
        if g.over:
            break
        g.move(1)
        g.interrogate(7)
    assert g.over and g.winner == g.mafia and g.kills == T.KILLS_TO_WIN
    # сутки заканчиваются — побеждает комиссар
    g = T.MiniMafia(0)
    g.hide(0)
    for _ in range(T.MAX_DAYS):
        g.kill(None); g.move(0)
        g.interrogate(4)
    assert g.over and g.winner == g.det


def test_minimafia_invariant_random():
    """Мафия всегда остаётся в списке подозреваемых, как бы ни играли."""
    rnd = random.Random(3)
    for _ in range(3000):
        g = T.MiniMafia(rnd.randrange(2))
        g.hide(rnd.randrange(T.HOUSES))
        while not g.over:
            if g.phase == "kill":
                g.kill(rnd.choice(g.reach() + [None]))
            elif g.phase == "move":
                g.move(rnd.choice([-1, 0, 1]))
            elif g.phase == "day":
                (g.arrest if rnd.random() < 0.3 else g.interrogate)(rnd.randrange(T.HOUSES))
            if not g.over:
                assert g.pos in g.possible, (g.pos, g.possible, g.log)


# ---------------------------------------------------------------- бот-пустышка
class FakeBot:
    def __init__(self):
        self.mid = 1000
        self.texts: dict[tuple[int, int], str] = {}
        self.sent: list[tuple[int, str]] = []

    async def send_message(self, chat_id, text, reply_markup=None, **kw):
        self.mid += 1
        self.texts[(chat_id, self.mid)] = text
        self.sent.append((chat_id, text))
        return types.SimpleNamespace(message_id=self.mid)

    async def edit_message_text(self, text, chat_id=None, message_id=None, reply_markup=None, **kw):
        self.texts[(chat_id, message_id)] = text
        return True

    def last_text(self, uid):
        items = [(k, v) for k, v in self.texts.items() if k[0] == uid]
        return max(items, key=lambda kv: kv[0][1])[1] if items else ""


def reset():
    D.matches.clear(); D.user_match.clear(); D.queue.clear()


async def start_pair(bot, game, a=1, b=2):
    m = await D.open_invite(bot, a, "Аня", game, None)
    err = await D.join_match(bot, m, b, "Борис")
    assert err is None and m.status == "playing"
    return m


async def play_random(bot, m, rnd):
    s = m.state
    for _ in range(500):
        if m.status != "playing":
            return
        pend = s.pending()
        p = rnd.choice(pend)
        uid = m.players[p]
        if m.game == "duel":
            mv = rnd.choice(s.legal(p)); err = await D.handle_action(bot, m, uid, "m", D.MOVE_BUTTONS[mv][1])
        elif m.game == "c4":
            col = rnd.choice([c for c in range(s.COLS) if s.free(c)]); err = await D.handle_action(bot, m, uid, "c", str(col))
        else:
            if s.phase == "hide":
                act, arg = "h", str(rnd.randrange(T.HOUSES))
            elif s.phase == "kill":
                reach = s.reach(); act, arg = "k", (str(rnd.choice(reach)) if reach and rnd.random() < 0.8 else "n")
            elif s.phase == "move":
                act, arg = "v", rnd.choice("-0+")
            else:
                act, arg = rnd.choice(["q", "q", "a"]), str(rnd.randrange(T.HOUSES))
            err = await D.handle_action(bot, m, uid, act, arg)
        assert err is None, (m.game, err)
    raise AssertionError("партия не закончилась")


async def test_flows():
    rnd = random.Random(11)
    for game in T.GAMES:
        for _ in range(40):
            reset(); bot = FakeBot()
            m = await start_pair(bot, game)
            assert D.user_match == {1: m.id, 2: m.id}
            await play_random(bot, m, rnd)
            assert m.status == "over" and not D.user_match, "после партии игроки свободны"
            assert "Победа" in bot.last_text(m.players[0]) + bot.last_text(m.players[1]) or "Ничья" in bot.last_text(1) + bot.last_text(2)
            # реванш: оба нажимают — стартует новая партия, роли/ход меняются
            old_swap = m.swap
            assert await D.handle_action(bot, m, 1, "rm") is None
            assert m.status == "over"
            assert await D.handle_action(bot, m, 2, "rm") is None
            assert m.status == "closed"
            new = D.matches[D.user_match[1]]
            assert new.id != m.id and new.swap == old_swap + 1 and new.status == "playing"
            await D.handle_action(bot, new, 1, "x"); await D.handle_action(bot, new, 1, "y")
            assert new.status == "over" and new.state.winner == 1       # 1 сдался -> победил второй (индекс 1)


async def test_secrets_and_routing():
    reset(); bot = FakeBot()
    m = await start_pair(bot, "mafia")
    s = m.state
    mafia_uid, det_uid = m.players[s.mafia], m.players[s.det]
    assert "Ты — 🥷 Мафия" in bot.last_text(mafia_uid) and "Ты — 🕵️ Комиссар" in bot.last_text(det_uid)
    assert D.render(m, s.det)[1] is not None
    # чужой ход и чужие кнопки
    assert await D.handle_action(bot, m, det_uid, "h", "3") == "Сейчас не твой ход"
    assert await D.handle_action(bot, m, 999, "h", "3") == "Это не твоя партия"
    assert await D.handle_action(bot, m, mafia_uid, "h", "3") is None
    assert "🥷" in bot.last_text(mafia_uid).split("Ты — 🥷 Мафия")[1]
    det_view = bot.last_text(det_uid)
    assert "🥷" not in det_view and "Ты — 🕵️ Комиссар" in det_view         # положение мафии не утекает
    assert await D.handle_action(bot, m, mafia_uid, "k", "5") == "Туда не дотянуться"
    assert await D.handle_action(bot, m, mafia_uid, "k", "zzz") == "Неизвестное действие"
    # сдача с подтверждением: «нет» возвращает партию
    await D.handle_action(bot, m, det_uid, "x")
    assert "Точно сдаться" in bot.last_text(det_uid)
    await D.handle_action(bot, m, det_uid, "n")
    assert "Точно сдаться" not in bot.last_text(det_uid) and m.status == "playing"
    assert await D.handle_action(bot, m, det_uid, "y") == "Окно подтверждения уже закрыто"

    # дуэль: ход соперника скрыт до конца раунда
    reset(); bot = FakeBot()
    m = await start_pair(bot, "duel")
    assert await D.handle_action(bot, m, 1, "m", "r") is None
    assert "Ход принят" in bot.last_text(1)
    assert "Ход принят" not in bot.last_text(2)
    assert await D.handle_action(bot, m, 1, "m", "b") == "Ход уже сделан"
    assert await D.handle_action(bot, m, 2, "m", "s") == "Так сейчас нельзя"
    assert await D.handle_action(bot, m, 2, "m", "r") is None
    assert "Раунд 1: ты — перезарядка, соперник — перезарядка" in bot.last_text(1)


async def test_matchmaking_and_invites():
    reset(); bot = FakeBot()
    assert await D.find_random(bot, 1, "Аня", "c4", None) is None       # встала в очередь
    assert await D.find_random(bot, 1, "Аня", "c4", None) is None       # сама с собой не играет
    assert D.queue["c4"]["uid"] == 1
    m = await D.find_random(bot, 2, "Борис", "c4", None)
    assert m is not None and m.status == "playing" and not D.queue
    # занятый игрок не может принять другое приглашение
    other = await D.open_invite(bot, 3, "Вика", "duel", None)
    assert D.busy(1) and await D.join_match(bot, other, 1, "Аня") == "У тебя уже идёт партия. Закончи её или сдайся."
    assert await D.join_match(bot, other, 3, "Вика") == "Это твоя собственная ссылка. Отправь её другу."
    assert await D.join_match(bot, other, 4, "Гоша") is None
    assert await D.join_match(bot, other, 5, "Дима") == "Приглашение устарело или партия уже идёт."
    # новое приглашение отменяет старое ожидание
    reset()
    a = await D.open_invite(bot, 1, "Аня", "duel", None)
    b = await D.open_invite(bot, 1, "Аня", "mafia", None)
    assert a.status == "closed" and b.status == "waiting" and D.user_match[1] == b.id
    assert D.invite_link(b).endswith(f"start=duel_{b.id}")


async def test_timeouts():
    old = D.TURN_SECONDS
    D.TURN_SECONDS = 0.05
    try:
        for game, who in (("c4", None), ("duel", None), ("mafia", None)):
            reset(); bot = FakeBot()
            m = await start_pair(bot, game)
            if game == "duel":
                await D.handle_action(bot, m, 1, "m", "r")              # 1 ответил, 2 молчит
            await asyncio.sleep(0.2)
            assert m.status == "over", game
            if game == "duel":
                assert m.state.winner == 0 and "Время на ход вышло" in bot.last_text(1)
        # оба молчат — ничья
        reset(); bot = FakeBot()
        m = await start_pair(bot, "duel")
        await asyncio.sleep(0.2)
        assert m.status == "over" and m.state.winner is None
    finally:
        D.TURN_SECONDS = old


# ---------------------------------------------------------------- маршрутизация aiogram
async def test_telegram_routing():
    from aiogram import Bot, Dispatcher
    from aiogram.client.session.base import BaseSession
    from aiogram.methods import AnswerCallbackQuery, EditMessageText, SendMessage
    from aiogram.types import CallbackQuery, Chat, Message, Update, User

    import main as M

    calls = []

    class FakeSession(BaseSession):
        async def close(self): ...
        async def stream_content(self, *a, **kw): yield b""
        async def make_request(self, bot, method, timeout=None):
            calls.append(method)
            if isinstance(method, SendMessage):
                return Message(message_id=len(calls) + 100, date=datetime.datetime.now(),
                               chat=Chat(id=method.chat_id, type="private"), text=method.text)
            return True

    bot = Bot("123456:TESTTOKEN", session=FakeSession())
    dp = Dispatcher()
    dp.include_router(D.router)
    dp.include_router(M.router)
    D.BOT_USERNAME = "mafia_test_bot"
    M.BOT_USERNAME = "mafia_test_bot"

    def msg(uid, text):
        return Message(message_id=1, date=datetime.datetime.now(), chat=Chat(id=uid, type="private"),
                       from_user=User(id=uid, is_bot=False, first_name=f"U{uid}"), text=text,
                       entities=[{"type": "bot_command", "offset": 0, "length": text.split()[0].__len__()}])

    reset()
    m = await D.open_invite(FakeBot(), 10, "Аня", "c4", None)
    await dp.feed_update(bot, Update(update_id=1, message=msg(20, f"/start duel_{m.id}")))
    assert m.status == "playing" and m.players == [10, 20], "приглашение должно попасть в игры на двоих, а не в основное меню"
    # обычный /start по-прежнему идёт в основное меню
    calls.clear()
    await dp.feed_update(bot, Update(update_id=2, message=msg(30, "/start")))
    assert any(isinstance(c, SendMessage) and "Привет" in c.text for c in calls)
    # устаревшая ссылка
    calls.clear()
    await dp.feed_update(bot, Update(update_id=3, message=msg(31, "/start duel_nope12")))
    assert any(isinstance(c, SendMessage) and "устарело" in c.text for c in calls)
    # кнопка в личном меню открывает список игр
    kb = M.play_markup()
    assert "duel:menu" in str(kb) and "Игра на двоих" in str(kb)
    reset()
    await bot.session.close()


async def main():
    test_duel_rules()
    test_connect4_rules()
    test_minimafia_rules()
    test_minimafia_invariant_random()
    await test_flows()
    await test_secrets_and_routing()
    await test_matchmaking_and_invites()
    await test_timeouts()
    await test_telegram_routing()
    for t in list(D._background):
        t.cancel()
    print("OK: игры на двоих")


asyncio.run(main())
