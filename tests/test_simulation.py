"""Прогон полных партий через настоящий код с подставным Telegram-ботом.

Запуск:  python tests/test_simulation.py
"""
import asyncio
import os
import random
import sys
import tempfile
import types

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import game as G  # noqa: E402
import main as M  # noqa: E402
from stats import Stats  # noqa: E402


class FakeBot:
    def __init__(self, can_restrict: bool):
        self.sent, self.restricted, self.mid = [], [], 100
        self.can_restrict = can_restrict

    async def send_message(self, chat_id, text, **kw):
        self.mid += 1
        self.sent.append((chat_id, text))
        return types.SimpleNamespace(message_id=self.mid)

    async def send_animation(self, chat_id, anim, caption=None, **kw):
        self.mid += 1
        self.sent.append((chat_id, "ANIM " + (caption or "")))
        return types.SimpleNamespace(message_id=self.mid, animation=types.SimpleNamespace(file_id="FID"))

    async def edit_message_text(self, *a, **kw):
        return True

    async def edit_message_reply_markup(self, *a, **kw):
        return True

    async def get_chat_member(self, *a, **kw):
        return types.SimpleNamespace(status="administrator", can_restrict_members=self.can_restrict)

    async def get_chat(self, *a, **kw):
        return types.SimpleNamespace(permissions=None)

    async def restrict_chat_member(self, chat_id, user_id, permissions, **kw):
        self.restricted.append((user_id, permissions.can_send_messages))


M.NIGHT_SECONDS = M.DAY_SECONDS = M.VOTE_SECONDS = 3600
M.LAST_VOTE_SECONDS = M.LAST_WRITE_SECONDS = 3600
M.BOT_ID = 1
M.STATS = Stats(os.path.join(tempfile.mkdtemp(), "t.db"))
outcomes = {}
seen = {"yes": 0, "no": 0, "delivered": 0, "write_timeout": 0, "truncated": 0}


async def play(n, soft=False, can_restrict=True, use_skip=False):
    bot = FakeBot(can_restrict)
    g = G.Game(chat_id=-1, host_id=1, soft_start=soft)
    M.games[-1] = g
    for i in range(1, n + 1):
        g.players[i] = G.Player(i, f"P<{i}>&")
    async with g.lock:
        await M.launch_game(bot, g)

    for _ in range(300):
        if -1 not in M.games:
            break
        outside = None  # действие, которое берёт лок само
        async with g.lock:
            if g.phase == G.Phase.NIGHT:
                for p in g.alive():
                    ts = g.night_targets(p)
                    if ts:
                        assert g.night_action(p.id, random.choice(ts).id) is None
                assert g.night_done()
                await M.end_night(bot, g)
            elif g.phase == G.Phase.DAY:
                if use_skip:
                    for p in g.alive():
                        assert g.cast_skip(p.id) is None
                    assert g.skip_enough()
                await M.begin_vote(bot, g)
            elif g.phase == G.Phase.LAST and g.last_stage == "vote":
                mode = random.choice(["yes", "no", "timeout", "partial"])
                voters = list(g.alive())
                random.shuffle(voters)
                res = None
                for p in voters:
                    yes = mode == "yes" or (mode == "partial" and random.random() < 0.5)
                    assert g.last_cast(p.id, yes) is None
                    res = g.last_result()
                    if res is not None or mode == "timeout":
                        break
                if res is None:
                    res = g.last_result(timed_out=True)
                assert isinstance(res, bool)
                seen["yes" if res else "no"] += 1
                await M.resolve_last_vote(bot, g, res)
            elif g.phase == G.Phase.LAST and g.last_stage == "write":
                if random.random() < 0.6:
                    outside = "write"
                else:
                    seen["write_timeout"] += 1
                    await M.last_write_timeout(bot, g)
            elif g.phase == G.Phase.VOTE:
                for p in g.alive():
                    opts = [0] + [t.id for t in g.alive() if t.id != p.id]
                    assert g.cast_vote(p.id, random.choice(opts)) is None
                assert g.all_voted()
                await M.end_vote(bot, g)
        if outside == "write":
            long = random.random() < 0.3
            seen["truncated"] += long
            replies = []

            async def answer(text, **kw):
                replies.append(text)

            msg = types.SimpleNamespace(
                from_user=types.SimpleNamespace(id=g.last_player),
                text="  я был <мирным> & честным  " + ("x" * 500 if long else ""),
                answer=answer,
            )
            await M.accept_last_words(bot, msg)
            seen["delivered"] += 1
            assert replies, "игрок должен получить подтверждение"
            posted = bot.sent[-3:] if False else [t for _, t in bot.sent if "&lt;мирным&gt;" in t]
            assert posted, "текст должен дойти до чата и быть экранирован"
            assert all("<мирным>" not in t for _, t in bot.sent), "HTML не экранирован"

    assert -1 not in M.games, "игра не завершилась"
    assert g.winner() in ("city", "mafia", "maniac", "draw")
    outcomes[g.winner()] = outcomes.get(g.winner(), 0) + 1
    assert not g.muted, "после игры никто не должен остаться заглушённым"
    if can_restrict:
        mutes = [u for u, can in bot.restricted if can is False]
        unmutes = [u for u, can in bot.restricted if can is not False]
        assert sorted(mutes) == sorted(unmutes)
    else:
        assert not bot.restricted
    return bot


def test_last_rules():
    g = G.Game(chat_id=1, host_id=1)
    for i in range(1, 7):  # живых 5 + мёртвый №6
        g.players[i] = G.Player(i, f"p{i}")
    g.players[6].alive = False
    g.begin_last(6, "night")
    assert g.last_result() is None
    g.last_cast(1, True); g.last_cast(2, True)
    assert g.last_result() is None            # 2 из 5 — ещё не большинство
    g.last_cast(3, True)
    assert g.last_result() is True            # 3 из 5 — выслушать
    g.last_votes = {1: False, 2: False}
    assert g.last_result() is None            # 2 «против» из 5 — ещё можно переломить
    g.last_cast(3, False)
    assert g.last_result() is False           # 3 «против» — не слушать
    g.last_votes = {1: True, 2: True, 3: False}
    assert g.last_result() is None
    assert g.last_result(timed_out=True) is True   # время вышло: «за» больше
    g.last_votes = {1: True, 2: False}
    assert g.last_result(timed_out=True) is False  # ничья — не слушать
    assert g.last_cast(6, True) is not None        # мёртвые не голосуют


def mk(roles, alive=None):
    g = G.Game(chat_id=1, host_id=1)
    for i, r in enumerate(roles, 1):
        g.players[i] = G.Player(i, f"p{i}", r)
        if alive is not None and i not in alive:
            g.players[i].alive = False
    return g


def test_maniac():
    R = G.Role
    # роли
    for n in range(2, 25):
        r = G.roles_for(n)
        assert len(r) == n and r.count(R.MANIAC) == (1 if n >= 8 else 0)
        assert G.roles_for(n, maniac_min=10**6).count(R.MANIAC) == 0
    # победа
    assert mk([R.CIVILIAN, R.COMMISSAR]).winner() == "city"
    assert mk([R.MAFIA, R.CIVILIAN, R.CIVILIAN, R.CIVILIAN]).winner() is None
    assert mk([R.MAFIA, R.CIVILIAN]).winner() == "mafia"
    assert mk([R.MANIAC, R.CIVILIAN]).winner() == "maniac"            # дуэль с мирным
    assert mk([R.MANIAC]).winner() == "maniac"
    assert mk([R.MANIAC, R.CIVILIAN, R.CIVILIAN]).winner() is None    # ещё играем
    assert mk([R.MAFIA, R.MANIAC, R.CIVILIAN]).winner() is None       # 1 < 1 + 1
    assert mk([R.MAFIA, R.MANIAC]).winner() == "draw"                 # дуэль мафии и маньяка
    assert mk([R.MAFIA, R.MAFIA, R.MANIAC]).winner() == "mafia"
    assert mk([R.MAFIA], alive=set()).winner() == "draw"              # никого не осталось
    # победители для статистики
    ps = {r: G.Player(1, "x", r) for r in R}
    assert G.Game.is_winner(ps[R.MAFIA], "mafia") and not G.Game.is_winner(ps[R.CIVILIAN], "mafia")
    assert G.Game.is_winner(ps[R.MANIAC], "maniac") and not G.Game.is_winner(ps[R.MAFIA], "maniac")
    assert G.Game.is_winner(ps[R.DOCTOR], "city") and not G.Game.is_winner(ps[R.MANIAC], "city")
    assert not any(G.Game.is_winner(p, "draw") for p in ps.values())

    # ночь: мафия и маньяк бьют разных людей — погибают двое
    g = mk([R.MAFIA, R.MANIAC, R.CIVILIAN, R.CIVILIAN, R.CIVILIAN, R.COMMISSAR])
    g.begin_night()
    assert not g.night_done()
    assert g.night_action(1, 3) is None          # мафия -> 3
    assert g.night_action(2, 4) is None          # маньяк -> 4
    assert g.night_action(6, 3) is None          # комиссар проверяет 3
    assert g.night_done()
    assert g.night_action(2, 5) is not None      # второй раз нельзя
    assert {p.id for p in g.resolve_night()} == {3, 4}

    # доктор защищает от любого из убийц
    for heal, expected in [(3, {4}), (4, {3}), (5, {3, 4})]:
        g = mk([R.MAFIA, R.MANIAC, R.CIVILIAN, R.CIVILIAN, R.DOCTOR, R.CIVILIAN, R.COMMISSAR])
        g.begin_night()
        g.night_action(1, 3); g.night_action(2, 4); g.night_action(5, heal); g.night_action(7, 3)
        assert {p.id for p in g.resolve_night()} == expected, (heal, expected)

    # оба выбрали одну жертву — погибает один; маньяк не может ударить себя
    g = mk([R.MAFIA, R.MANIAC, R.CIVILIAN, R.CIVILIAN, R.CIVILIAN])
    g.begin_night()
    g.night_action(1, 3)
    assert g.night_action(2, 2) is not None
    g.night_action(2, 3)
    assert [p.id for p in g.resolve_night()] == [3]

    # маньяк может убить мафиози, а мафия — маньяка
    g = mk([R.MAFIA, R.MAFIA, R.MANIAC, R.CIVILIAN, R.CIVILIAN, R.CIVILIAN])
    g.begin_night()
    g.night_action(1, 3); g.night_action(2, 3); g.night_action(3, 1)
    assert {p.id for p in g.resolve_night()} == {1, 3}

    # командные ограничения остались: мафия не бьёт своих
    assert g.night_action(2, 1) is not None


async def main():
    test_maniac()
    test_last_rules()
    for n in [3, 4, 5, 6, 7, 9, 10, 15]:
        for soft in (False, True):
            for restrict in (False, True):
                for _ in range(15):
                    await play(n, soft, restrict, use_skip=random.random() < 0.5)

    # skip: нужно строго больше половины живых
    g = G.Game(chat_id=1, host_id=1)
    for i in range(1, 6):
        g.players[i] = G.Player(i, f"p{i}")
    assert g.skip_needed() == 3
    g.cast_skip(1); g.cast_skip(2)
    assert not g.skip_enough()
    g.cast_skip(3)
    assert g.skip_enough()

    total = M.STATS.top(100)
    assert total and all(r.wins <= r.games and r.mafia_wins <= r.mafia_games for r in total)
    assert seen["yes"] and seen["no"] and seen["delivered"] and seen["write_timeout"], seen
    assert outcomes.get("maniac") and outcomes.get("mafia") and outcomes.get("city"), outcomes
    print("OK:", seen, outcomes)
    for t in list(M._background):
        t.cancel()


asyncio.run(main())
