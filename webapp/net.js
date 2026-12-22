// Связь между игроками через сервер бота. Повторяет нужную играм часть PeerJS.
(function () {
  function emitter(obj) {
    obj.h = {};
    obj.on = function (name, fn) { obj.h[name] = fn; };
    obj.emit = function (name, arg) { if (obj.h[name]) obj.h[name](arg); };
    return obj;
  }
  // Пока на сервере нет адреса /relay (ответ 404), работаем по-старому через PeerJS
  var Direct = window.Peer, useRelay = true;
  fetch("/relay").then(function (r) { if (r.status === 404 && Direct) useRelay = false; }).catch(function () {});
  window.Peer = function (id) {
    if (!useRelay) return id ? new Direct(id) : new Direct();
    var peer = emitter({ id: id || "g" + Math.random().toString(36).slice(2, 10) });
    var conns = {}, opened = false, dead = false;
    var url = (location.protocol === "https:" ? "wss://" : "ws://") + location.host + "/relay?id=" + peer.id;
    var ws = new WebSocket(url);
    function send(to, k, d) { if (ws.readyState === 1) ws.send(JSON.stringify({ to: to, k: k, d: d })); }
    function make(other) {
      var c = emitter({ peer: other, open: false });
      c.send = function (d) { if (c.open) send(other, "d", d); };
      c.close = function () { send(other, "close"); drop(other); };
      return (conns[other] = c);
    }
    function drop(other) {
      var c = conns[other];
      if (!c) return;
      delete conns[other];
      c.open = false;
      c.emit("close");
    }
    function fail(type) {
      if (dead) return;
      dead = true;
      clearTimeout(timer);
      peer.emit("error", { type: type });
    }
    // бесплатный сервер может просыпаться около минуты
    var timer = setTimeout(function () { fail("server-timeout"); ws.close(); }, 70000);
    ws.onmessage = function (e) {
      var m = JSON.parse(e.data), c = conns[m.from];
      if (m.k === "open") { opened = true; clearTimeout(timer); peer.emit("open", peer.id); }
      else if (m.k === "refused") fail(m.d);
      else if (m.k === "missing") { if (c && !c.open) fail("peer-unavailable"); drop(m.from); }
      else if (m.k === "conn") {
        c = make(m.from);
        peer.emit("connection", c);
        c.open = true;
        send(m.from, "ok");
        c.emit("open");
      }
      else if (m.k === "ok" && c) { c.open = true; c.emit("open"); }
      else if (m.k === "d" && c) c.emit("data", m.d);
      else if (m.k === "close") drop(m.from);
    };
    ws.onclose = function () {
      if (!opened) return fail("network");
      Object.keys(conns).forEach(drop);
      fail("connection-lost");
    };
    peer.connect = function (other) {
      var c = make(other);
      send(other, "conn");
      return c;
    };
    return peer;
  };
})();
