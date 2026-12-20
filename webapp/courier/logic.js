/* «Ночной курьер»: правила игры без графики (работает и в браузере, и в node для тестов). */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.CourierLogic = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const T = { ROAD: 0, PAVE: 1, HOUSE: 2, TREES: 3 };
  const FOV = 1.25;            // угол обзора дрона, рад (~72°)
  const RANGE = 3.8;           // дальность света, клеток
  const PLAYER_R = 0.2;
  const PLAYER_SPEED = 2.5;    // клеток в секунду
  const FILL_TIME = 1.1;       // за сколько секунд в упор тебя заметят
  const COOL_TIME = 1.6;       // за сколько тревога спадает

  // Главы: размер города, дроны, посылки, скорость дронов, доля парков/площадей.
  const LEVELS = [
    { size: 13, drones: 1, parcels: 2, speed: 1.0, open: 0.30, pause: 0.6 },
    { size: 13, drones: 2, parcels: 3, speed: 1.1, open: 0.30, pause: 0.9 },
    { size: 17, drones: 3, parcels: 3, speed: 1.2, open: 0.35, pause: 1.1 },
    { size: 17, drones: 4, parcels: 4, speed: 1.3, open: 0.40, pause: 1.3 },
    { size: 17, drones: 5, parcels: 5, speed: 1.4, open: 0.45, pause: 1.5 },
  ];

  function mulberry32(a) {
    return function () {
      a |= 0; a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  const isBlockedType = (t) => t === T.HOUSE || t === T.TREES;

  function blockedAt(level, tx, ty) {
    if (tx < 0 || ty < 0 || tx >= level.size || ty >= level.size) return true;
    return isBlockedType(level.tiles[ty * level.size + tx]);
  }

  /** Свободна ли линия между двумя точками (дома и деревья закрывают обзор). */
  function clearLine(level, x0, y0, x1, y1) {
    const d = Math.hypot(x1 - x0, y1 - y0), n = Math.max(1, Math.ceil(d / 0.12));
    for (let i = 1; i < n; i++) {
      const k = i / n;
      if (blockedAt(level, Math.round(x0 + (x1 - x0) * k), Math.round(y0 + (y1 - y0) * k))) return false;
    }
    return true;
  }

  function levelSpec(index) { return LEVELS[Math.min(index, LEVELS.length - 1)]; }

  function makeLevel(index) {
    const spec = levelSpec(index), n = spec.size, rnd = mulberry32(index * 104729 + 7);
    const tiles = new Array(n * n).fill(T.PAVE), variant = new Array(n * n).fill(0), rot = new Array(n * n).fill(0);
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (x % 4 === 0 || y % 4 === 0) tiles[y * n + x] = T.ROAD;
    const blocks = (n - 1) / 4;
    for (let by = 0; by < blocks; by++) for (let bx = 0; bx < blocks; bx++) {
      const r = rnd();
      const kind = r < spec.open * 0.6 ? "park" : r < spec.open ? "plaza" : "houses";
      for (let dy = 1; dy <= 3; dy++) for (let dx = 1; dx <= 3; dx++) {
        const x = bx * 4 + dx, y = by * 4 + dy, i = y * n + x;
        if (kind === "houses") {
          tiles[i] = T.HOUSE; variant[i] = Math.floor(rnd() * 4);
          // дом смотрит на ближайшую дорогу
          const toTop = dy - 1, toBottom = 3 - dy, toLeft = dx - 1, toRight = 3 - dx, m = Math.min(toTop, toBottom, toLeft, toRight);
          rot[i] = m === toTop ? 0 : m === toRight ? 1 : m === toBottom ? 2 : 3;
        } else if (kind === "park") {
          if (dx !== 2 && dy !== 2 && rnd() < 0.7) { tiles[i] = T.TREES; variant[i] = rnd() < 0.5 ? 0 : 1; }
        }
      }
    }
    const start = [0, n - 1], exit = [n - 1, 0];
    const walk = [];
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (!isBlockedType(tiles[y * n + x])) walk.push([x, y]);
    const far = (a, b, d) => Math.hypot(a[0] - b[0], a[1] - b[1]) >= d;
    const parcels = [];
    let guard = 0;
    while (parcels.length < spec.parcels && guard++ < 5000) {
      const c = walk[Math.floor(rnd() * walk.length)];
      if (far(c, start, 4) && far(c, exit, 3) && parcels.every((p) => far(p, c, 4))) parcels.push(c.slice());
    }
    // маршруты дронов: петля вокруг квартала или туда-обратно по улице
    const routes = [];
    guard = 0;
    while (routes.length < spec.drones && guard++ < 2000) {
      const a = Math.floor(rnd() * blocks) * 4, b = Math.floor(rnd() * blocks) * 4;
      let pts;
      if (rnd() < 0.5) pts = [[a, b], [a + 4, b], [a + 4, b + 4], [a, b + 4]];
      else if (rnd() < 0.5 && a + 8 <= n - 1) pts = [[a, b], [a + 8, b]];
      else pts = b + 8 <= n - 1 ? [[a, b], [a, b + 8]] : [[a, b], [a + 4, b]];
      if (pts.some((p) => p[0] > n - 1 || p[1] > n - 1)) continue;
      if (pts.some((p) => !far(p, start, 6))) continue;
      routes.push(pts);
    }
    return { index, size: n, tiles, variant, rot, start, exit, parcels, routes, speed: spec.speed, spec };
  }

  // ---------- дроны ----------
  function newDrone(route, phase) {
    return { route, seg: 0, off: 0, x: route[0][0], y: route[0][1], heading: 0, phase: phase || 0, alert: 0, dir: 1 };
  }

  function segInfo(d) {
    const a = d.route[d.seg % d.route.length], b = d.route[(d.seg + 1) % d.route.length];
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    return { a, b, len, dx: (b[0] - a[0]) / len, dy: (b[1] - a[1]) / len };
  }

  /** pause: сколько секунд дрон «осматривается» на углу маршрута (луч ходит из стороны в сторону). */
  function moveDrone(d, dt, speed, pause) {
    if (d.wait > 0) {
      d.wait -= dt; d.phase += dt * 2.2;
      const s0 = segInfo(d);
      d.heading = Math.atan2(s0.dy, s0.dx) + Math.sin(d.phase) * 1.1;
      return;
    }
    let left = speed * dt;
    while (left > 0) {
      const s = segInfo(d), room = s.len - d.off;
      if (left < room) { d.off += left; left = 0; }
      else { left -= room; d.off = 0; d.seg = (d.seg + 1) % d.route.length; if (pause > 0) { d.wait = pause; left = 0; } }
    }
    const s = segInfo(d);
    d.x = s.a[0] + s.dx * d.off; d.y = s.a[1] + s.dy * d.off;
    d.phase += dt * 1.3;
    d.heading = Math.atan2(s.dy, s.dx) + Math.sin(d.phase) * 0.45;   // дрон ведёт лучом из стороны в сторону
  }

  function sees(level, d, px, py) {
    const dx = px - d.x, dy = py - d.y, dist = Math.hypot(dx, dy);
    if (dist > RANGE) return 0;
    let da = Math.atan2(dy, dx) - d.heading;
    da = Math.atan2(Math.sin(da), Math.cos(da));
    if (Math.abs(da) > FOV / 2 && dist > 0.6) return 0;
    if (!clearLine(level, d.x, d.y, px, py)) return 0;
    return 1.5 - dist / RANGE;        // чем ближе, тем быстрее растёт тревога
  }

  /** Многоугольник освещённой зоны (для рисования): лучи обрываются о стены. */
  function visionPolygon(level, d, rays) {
    rays = rays || 16;
    const pts = [[d.x, d.y]];
    for (let k = 0; k <= rays; k++) {
      const a = d.heading - FOV / 2 + (FOV * k) / rays;
      let r = 0;
      while (r < RANGE && !blockedAt(level, Math.round(d.x + Math.cos(a) * (r + 0.1)), Math.round(d.y + Math.sin(a) * (r + 0.1)))) r += 0.1;
      pts.push([d.x + Math.cos(a) * r, d.y + Math.sin(a) * r]);
    }
    return pts;
  }

  // ---------- игрок ----------
  function hits(level, x, y) {
    if (x < -0.5 + PLAYER_R || y < -0.5 + PLAYER_R || x > level.size - 0.5 - PLAYER_R || y > level.size - 0.5 - PLAYER_R) return true;
    for (let ty = Math.round(y) - 1; ty <= Math.round(y) + 1; ty++) for (let tx = Math.round(x) - 1; tx <= Math.round(x) + 1; tx++) {
      if (!blockedAt(level, tx, ty)) continue;
      const nx = Math.max(tx - 0.5, Math.min(x, tx + 0.5)), ny = Math.max(ty - 0.5, Math.min(y, ty + 0.5));
      if ((x - nx) * (x - nx) + (y - ny) * (y - ny) < PLAYER_R * PLAYER_R) return true;
    }
    return false;
  }

  function movePlayer(level, p, dx, dy) {
    if (!hits(level, p.x + dx, p.y)) p.x += dx;
    if (!hits(level, p.x, p.y + dy)) p.y += dy;
  }

  // ---------- партия ----------
  function newGame(index) {
    const level = makeLevel(index);
    const rnd = mulberry32(index * 31 + 5);
    return {
      level, status: "play", time: 0, got: 0, collected: level.parcels.map(() => false),
      player: { x: level.start[0], y: level.start[1], moving: false, face: 0 },
      drones: level.routes.map((r) => newDrone(r, rnd() * 6)),
      alert: 0, events: [],
    };
  }

  /** Один шаг. input: {x, y} от -1 до 1 (по экрану). События (pickup, caught, won, open) складываются в st.events. */
  function step(st, input, dt) {
    st.events = [];
    if (st.status !== "play") return st;
    st.time += dt;
    const L = st.level, p = st.player;
    let ix = input.x || 0, iy = input.y || 0;
    const m = Math.hypot(ix, iy);
    if (m > 1) { ix /= m; iy /= m; }
    p.moving = m > 0.08;
    if (p.moving) { movePlayer(L, p, ix * PLAYER_SPEED * dt, iy * PLAYER_SPEED * dt); p.face = Math.atan2(iy, ix); }
    let top = 0;
    for (const d of st.drones) {
      moveDrone(d, dt, L.speed, L.spec.pause);
      const s = sees(L, d, p.x, p.y);
      if (s > 0) d.alert = Math.min(1, d.alert + (dt / FILL_TIME) * s * 1.4);
      else d.alert = Math.max(0, d.alert - dt / COOL_TIME);
      top = Math.max(top, d.alert);
      if (d.alert >= 1) { st.status = "caught"; st.events.push("caught"); }
    }
    if (top > st.alert && top > 0.3 && st.alert <= 0.3) st.events.push("alert");
    st.alert = top;
    L.parcels.forEach((c, i) => {
      if (!st.collected[i] && Math.hypot(c[0] - p.x, c[1] - p.y) < 0.5) {
        st.collected[i] = true; st.got++; st.events.push("pickup");
        if (st.got === L.parcels.length) st.events.push("open");
      }
    });
    if (st.got === L.parcels.length && Math.hypot(L.exit[0] - p.x, L.exit[1] - p.y) < 0.6 && st.status === "play") {
      st.status = "won"; st.events.push("won");
    }
    return st;
  }

  return { T, LEVELS, FOV, RANGE, PLAYER_R, PLAYER_SPEED, mulberry32, makeLevel, levelSpec, blockedAt, clearLine, newDrone, moveDrone, sees, visionPolygon, hits, movePlayer, newGame, step };
});
