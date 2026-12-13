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
seen_lover = []
seen = {"yes": 0, "no": 0, "delivered": 0, "write_timeout": 0, "truncated": 0}


async def play(n, soft=False, can_restrict=True, use_skip=False):
    bot = FakeBot(can_restrict)
    g = G.Game(chat_id=-1, host_id=1, soft_start=soft,
               night_seconds=3600, day_seconds=3600, vote_seconds=3600)
    M.games[-1] = g
    for i in range(1, n + 1):
        g.players[i] = G.Player(i, f"P<{i}>&")
    async with g.lock:
        await M.launch_game(bot, g)
    if g.has_role(G.Role.LOVER):
        seen_lover.append(n)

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


def test_lover():
    R = G.Role
    for n in range(2, 25):
        r = G.roles_for(n)
        assert r.count(R.LOVER) == (1 if n >= 9 else 0), n
        assert G.roles_for(n, lover_min=10**6).count(R.LOVER) == 0
        assert len(r) == n

    # любовница блокирует мафию: убийства нет
    g = mk([R.MAFIA, R.CIVILIAN, R.CIVILIAN, R.CIVILIAN, R.LOVER])
    g.begin_night()
    assert g.night_action(1, 2) is None and g.night_action(5, 1) is None
    assert g.night_done() and g.resolve_night() == []

    # блокирует одного из двух мафиози: голос второго работает
    g = mk([R.MAFIA, R.MAFIA, R.CIVILIAN, R.CIVILIAN, R.CIVILIAN, R.LOVER])
    g.begin_night()
    g.night_action(1, 3); g.night_action(2, 4); g.night_action(6, 1)
    assert [p.id for p in g.resolve_night()] == [4]

    # блокирует доктора: защита не работает
    g = mk([R.MAFIA, R.DOCTOR, R.CIVILIAN, R.CIVILIAN, R.LOVER])
    g.begin_night()
    g.night_action(1, 3); g.night_action(2, 3); g.night_action(5, 2)
    assert [p.id for p in g.resolve_night()] == [3]

    # доктор не заблокирован — защита работает
    g = mk([R.MAFIA, R.DOCTOR, R.CIVILIAN, R.CIVILIAN, R.LOVER])
    g.begin_night()
    g.night_action(1, 3); g.night_action(2, 3); g.night_action(5, 4)
    assert g.resolve_night() == []

    # блокирует маньяка
    g = mk([R.MAFIA, R.MANIAC, R.CIVILIAN, R.CIVILIAN, R.CIVILIAN, R.LOVER])
    g.begin_night()
    g.night_action(1, 3); g.night_action(2, 4); g.night_action(6, 2)
    assert [p.id for p in g.resolve_night()] == [3]

    # проверка комиссара: срывается, если его навестили
    for blocked, expect in [(2, None), (3, "report")]:
        g = mk([R.MAFIA, R.COMMISSAR, R.CIVILIAN, R.CIVILIAN, R.LOVER])
        g.begin_night()
        g.night_action(1, 4); g.night_action(2, 1); g.night_action(5, blocked)
        g.resolve_night()
        rep_ = g.check_report()
        if expect is None:
            assert rep_ is None
        else:
            assert rep_ is not None and rep_[0].id == 2 and rep_[1].id == 1 and rep_[2] is True

    # нельзя навещать одного и того же две ночи подряд
    g = mk([R.MAFIA, R.CIVILIAN, R.CIVILIAN, R.CIVILIAN, R.LOVER])
    g.begin_night()
    assert g.night_action(5, 2) is None
    g.begin_night()
    assert g.night_action(5, 2) is not None
    assert 2 not in [p.id for p in g.night_targets(g.players[5])]
    assert g.night_action(5, 3) is None
    g.begin_night()
    assert g.night_action(5, 2) is None          # через ночь снова можно

    # любовнице некого навещать — ночь это не блокирует
    g = mk([R.MAFIA, R.LOVER], alive={1, 2})
    g.begin_night(); g.night_action(1, 2); g.night_action(2, 1)
    g.begin_night()
    g.night_action(1, 2)
    assert g.night_targets(g.players[2]) == [] and g.night_done()

    # любовница не может навестить себя
    g = mk([R.MAFIA, R.CIVILIAN, R.CIVILIAN, R.LOVER])
    g.begin_night()
    assert g.night_action(4, 4) is not None
    # любовница играет за город
    assert G.Game.is_winner(G.Player(1, "x", R.LOVER), "city")
    assert not G.Game.is_winner(G.Player(1, "x", R.LOVER), "mafia")


async def test_group_button():
    M.BOT_USERNAME = "mafia_test_bot"
    link = M.group_link()
    assert link.startswith("https://t.me/mafia_test_bot?startgroup=play")
    assert "admin=restrict_members" in link
    assert M.play_markup() is not None

    sent = []

    async def answer(text, **kw):
        sent.append(text)
        return types.SimpleNamespace(message_id=1)

    def msg():
        return types.SimpleNamespace(chat=types.SimpleNamespace(id=-77, type="supergroup"),
                                     from_user=types.SimpleNamespace(id=5), answer=answer, reply=answer)

    await M.cmd_start_group(msg(), types.SimpleNamespace(args=None))
    assert -77 not in M.games                       # без параметра ничего не запускаем
    await M.cmd_start_group(msg(), types.SimpleNamespace(args="play"))
    assert -77 in M.games and M.games[-77].host_id == 5 and sent   # набор открылся сам
    n = len(sent)
    await M.cmd_start_group(msg(), types.SimpleNamespace(args="play"))
    assert len(sent) == n + 1 and "уже" in sent[-1]  # второй раз — «игра уже идёт»
    M.games.pop(-77)

    # в личке /game предлагает кнопку
    private = types.SimpleNamespace(chat=types.SimpleNamespace(id=5, type="private"),
                                    from_user=types.SimpleNamespace(id=5), answer=answer)
    await M.cmd_game(private, None)
    assert "группах" in sent[-1]


def test_settings():
    d = M.default_settings()
    assert d == {"maniac": True, "lover": True, "last": True,
                 "night": M.NIGHT_SECONDS, "day": M.DAY_SECONDS, "vote": M.VOTE_SECONDS}
    # флаги переключаются, время идёт по кругу
    s = M.toggle_setting(d, "maniac")
    assert s["maniac"] is False and d["maniac"] is True            # исходный словарь не меняется
    assert M.toggle_setting(M.toggle_setting(d, "last"), "last") == d
    assert [M.toggle_setting({**d, "night": v}, "night")["night"] for v in (30, 60, 90)] == [60, 90, 30]
    assert M.toggle_setting({**d, "day": 77}, "day")["day"] == 60  # нестандартное значение -> первое в списке
    assert M.toggle_setting(d, "nonsense") == d
    # разметка и текст собираются
    assert "Маньяк: вкл" in str(M.settings_markup(d)) and f"Ночь: {d['night']}" in str(M.settings_markup(d))
    assert "Маньяк: выкл" in str(M.settings_markup(s))
    assert "Настройки" in M.settings_text(d)

    # хранилище: значения по умолчанию, сохранение, отдельно по чатам, мусор игнорируется
    store = M.ChatSettings(os.path.join(tempfile.mkdtemp(), "s.db"), d)
    assert store.get(1) == d
    store.save(1, {**d, "maniac": False, "night": 90})
    assert store.get(1)["maniac"] is False and store.get(1)["night"] == 90
    assert store.get(2) == d
    store._conn.execute("INSERT OR REPLACE INTO chat_settings VALUES (3, ?)", ('{"night": "oops", "zzz": 1, "day": 180}',))
    assert store.get(3)["night"] == d["night"] and store.get(3)["day"] == 180 and "zzz" not in store.get(3)

    # настройки доходят до партии
    old = M.SETTINGS
    try:
        M.SETTINGS = store
        g = M.new_game(1, 10)
        assert g.maniac_min == 10**6 and g.lover_min == 9 and g.night_seconds == 90 and g.last_breath is True
        g = M.new_game(2, 10)
        assert g.maniac_min == 8 and g.lover_min == 9 and g.night_seconds == d["night"] and g.vote_seconds == d["vote"]
        store.save(2, {**d, "lover": False, "last": False, "day": 180, "vote": 30})
        g = M.new_game(2, 10)
        assert g.lover_min == 10**6 and g.last_breath is False and g.day_seconds == 180 and g.vote_seconds == 30
        # партия без маньяка и любовницы действительно играется без них
        g.maniac_min = 10**6
        for i in range(1, 13):
            g.players[i] = G.Player(i, f"p{i}")
        g.start()
        roles = [p.role for p in g.players.values()]
        assert G.Role.MANIAC not in roles and G.Role.LOVER not in roles
    finally:
        M.SETTINGS = old


async def test_web():
    from aiohttp.test_utils import TestClient, TestServer
    async with TestClient(TestServer(M.make_web_app())) as c:
        r = await c.get("/")
        assert r.status == 200 and "running" in await r.text()
        for path in ("/app", "/app/"):
            r = await c.get(path)
            html = await r.text()
            assert r.status == 200 and "Мини-игры" in html and "/app/games.js" in html, path
            assert r.headers.get("Cache-Control") == "no-cache"
        r = await c.get("/app/games.js")
        assert r.status == 200 and "move2048" in await r.text()
        assert (await c.get("/app/nope.js")).status == 404
        assert (await c.get("/app/../main.py")).status in (403, 404)   # наружу из папки не выйти
    # адрес Mini App: явный, из Render или выключен
    keep = {k: os.environ.pop(k, None) for k in ("WEBAPP_URL", "RENDER_EXTERNAL_URL")}
    try:
        assert M._webapp_url() == ""
        os.environ["RENDER_EXTERNAL_URL"] = "https://bot.onrender.com/"
        assert M._webapp_url() == "https://bot.onrender.com/app/"
        os.environ["RENDER_EXTERNAL_URL"] = "http://insecure.example"
        assert M._webapp_url() == ""                                     # Mini App требует https
        os.environ["WEBAPP_URL"] = "https://my.site/app/"
        assert M._webapp_url() == "https://my.site/app/"
    finally:
        for k in ("WEBAPP_URL", "RENDER_EXTERNAL_URL"):
            os.environ.pop(k, None)
            if keep[k] is not None:
                os.environ[k] = keep[k]
    # кнопки в личке: игра с друзьями всегда, Mini App — только с адресом
    M.BOT_USERNAME = "mafia_test_bot"
    old = M.WEBAPP_URL
    try:
        M.WEBAPP_URL = ""
        assert "Мини-игры" not in str(M.play_markup()) and "Сыграть с друзьями" in str(M.play_markup())
        M.WEBAPP_URL = "https://bot.onrender.com/app/"
        assert "Мини-игры" in str(M.play_markup()) and "web_app" in str(M.play_markup())
    finally:
        M.WEBAPP_URL = old


async def test_keepalive():
    from aiohttp import web as aweb
    from aiohttp.test_utils import TestServer
    hits = []

    async def handler(request):
        hits.append(request.path)
        return aweb.Response(text="ok")

    app = aweb.Application()
    app.router.add_get("/", handler)
    async with TestServer(app) as srv:
        task = asyncio.create_task(M.keepalive(str(srv.make_url("/")), 0.05))
        await asyncio.sleep(0.4)
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    assert len(hits) >= 3, hits                 # сервис регулярно получает входящие запросы
    # недоступный адрес не роняет цикл самопинга
    task = asyncio.create_task(M.keepalive("http://127.0.0.1:9/", 0.05))
    await asyncio.sleep(0.3)
    assert not task.done()
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    # проверка здоровья отдаёт json
    from aiohttp.test_utils import TestClient
    async with TestClient(TestServer(M.make_web_app())) as c:
        r = await c.get("/health")
        data = await r.json()
        assert r.status == 200 and data["status"] == "ok" and "uptime_sec" in data
        assert (await c.head("/")).status == 200      # UptimeRobot по умолчанию шлёт HEAD


async def main():
    test_settings()
    await test_web()
    await test_keepalive()
    test_maniac()
    test_lover()
    await test_group_button()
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
    assert seen_lover, "в больших партиях должна встречаться любовница"
    assert outcomes.get("maniac") and outcomes.get("mafia") and outcomes.get("city"), outcomes
    print("OK:", seen, outcomes)
    for t in list(M._background):
        t.cancel()


asyncio.run(main())
