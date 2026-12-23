"""Ретранслятор для 3D-игр: игроки общаются через сервер бота, а не напрямую.

Прямое соединение (WebRTC) у многих провайдеров не устанавливается, а обычный
WebSocket к тому же адресу, с которого открылась Mini App, проходит.
"""
import json
import re

from aiohttp import WSMsgType, web

MAX_PEERS = 400          # всего подключений одновременно
MAX_MESSAGE = 16 * 1024  # байт в одном сообщении
ID_RE = re.compile(r"^[A-Za-z0-9_-]{4,40}$")

peers: dict[str, web.WebSocketResponse] = {}
links: dict[str, set[str]] = {}  # кто с кем связан, чтобы сообщить об уходе


async def _send(peer_id: str, message: dict) -> None:
    ws = peers.get(peer_id)
    if ws is None or ws.closed:
        return
    try:
        await ws.send_str(json.dumps(message, ensure_ascii=False))
    except (ConnectionError, RuntimeError):
        pass


async def relay(request: web.Request) -> web.WebSocketResponse:
    me = request.query.get("id", "")
    ws = web.WebSocketResponse(heartbeat=25, max_msg_size=MAX_MESSAGE)
    await ws.prepare(request)
    if not ID_RE.match(me) or me in peers or len(peers) >= MAX_PEERS:
        error = "unavailable-id" if me in peers else "server-busy"
        await ws.send_str(json.dumps({"k": "refused", "d": error}))
        await ws.close()
        return ws
    peers[me] = ws
    links[me] = set()
    try:
        await ws.send_str(json.dumps({"k": "open"}))
        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                continue
            try:
                data = json.loads(msg.data)
                to, kind = data["to"], data["k"]
            except (ValueError, KeyError, TypeError):
                continue
            if kind not in ("conn", "ok", "d", "close") or not isinstance(to, str):
                continue
            if to not in peers:
                await _send(me, {"k": "missing", "from": to})
                continue
            if kind == "conn":
                links[me].add(to)
                links[to].add(me)
            elif to not in links[me]:
                continue
            elif kind == "close":
                links[me].discard(to)
                links[to].discard(me)
            await _send(to, {"k": kind, "from": me, "d": data.get("d")})
    finally:
        peers.pop(me, None)
        for other in links.pop(me, set()):
            links.get(other, set()).discard(me)
            await _send(other, {"k": "close", "from": me})
    return ws


def install() -> None:
    """Добавляет /relay там же, где бот подключает файлы Mini App (/app/)."""
    original = web.UrlDispatcher.add_static
    if getattr(original, "with_relay", False):
        return

    def add_static(router, prefix, path, **kwargs):
        if prefix.rstrip("/") == "/app":
            # если main.py уже добавил /relay сам, второй раз не добавляем
            if not any(r.resource and r.resource.canonical == "/relay" for r in router.routes()):
                router.add_get("/relay", relay)
        return original(router, prefix, path, **kwargs)

    add_static.with_relay = True
    web.UrlDispatcher.add_static = add_static
