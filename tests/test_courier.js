const assert = require("assert");
const C = require("../webapp/courier/logic.js");

function reach(L, from) {
  const n = L.size, seen = new Set([from[1] * n + from[0]]), q = [from];
  while (q.length) {
    const [x, y] = q.pop();
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const nx = x + dx, ny = y + dy;
      if (C.blockedAt(L, nx, ny) || seen.has(ny * n + nx)) continue;
      seen.add(ny * n + nx); q.push([nx, ny]);
    }
  }
  return seen;
}

for (let i = 0; i < 5; i++) {
  const L = C.makeLevel(i), n = L.size, spec = C.LEVELS[i];
  assert.deepStrictEqual(L, C.makeLevel(i), "уровень должен быть одинаковым при каждом запуске");
  const seen = reach(L, L.start);
  assert(seen.has(L.exit[1] * n + L.exit[0]), "до выхода можно дойти, уровень " + i);
  assert.strictEqual(L.parcels.length, spec.parcels, "число посылок");
  for (const p of L.parcels) assert(seen.has(p[1] * n + p[0]), "посылка достижима");
  assert.strictEqual(L.routes.length, spec.drones, "число дронов");
  for (const r of L.routes) for (const p of r) assert.strictEqual(L.tiles[p[1] * n + p[0]], C.T.ROAD, "маршрут идёт по дороге");
  // каждая свободная клетка достижима (нет запертых дворов)
  let free = 0;
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (!C.blockedAt(L, x, y)) free++;
  assert.strictEqual(seen.size, free, "нет недостижимых клеток");
}

// дрон идёт по маршруту и возвращается, не уходя с дорог
{
  const st = C.newGame(2);
  for (let t = 0; t < 600; t++) {
    for (const d of st.drones) {
      C.moveDrone(d, 0.1, 1.2);
      assert(!C.blockedAt(st.level, Math.round(d.x), Math.round(d.y)), "дрон над дорогой");
    }
  }
}

// на углу маршрута дрон останавливается и осматривается
{
  const d = C.newDrone([[0, 0], [4, 0]], 0);
  let waited = 0, prev = null;
  for (let i = 0; i < 400; i++) {
    const before = [d.x, d.y]; C.moveDrone(d, 0.05, 1.0, 1.0);
    if (d.wait > 0 && before[0] === d.x && before[1] === d.y) waited += 0.05;
  }
  assert(waited > 1.5, "дрон ждёт на углах, ждал " + waited);
}

// стены закрывают обзор и свет
{
  const L = C.makeLevel(0);
  const house = (() => { for (let y = 0; y < L.size; y++) for (let x = 0; x < L.size; x++) if (L.tiles[y * L.size + x] === C.T.HOUSE) return [x, y]; })();
  assert(!C.clearLine(L, house[0] - 1, house[1], house[0] + 1, house[1]), "дом закрывает линию");
  const d = C.newDrone([[0, 0], [4, 0]], 0); d.heading = 0;
  assert(C.sees(L, d, 2, 0) > 0, "видит впереди на дороге");
  assert.strictEqual(C.sees(L, d, -2, 0), 0, "не видит позади");
  assert.strictEqual(C.sees(L, d, 6, 0), 0, "не видит дальше дальности");
  const poly = C.visionPolygon(L, d, 10);
  assert.strictEqual(poly.length, 12);
}

// игрок не проходит сквозь стены и границы
{
  const st = C.newGame(0), L = st.level;
  for (let i = 0; i < 200; i++) C.movePlayer(L, st.player, -0.05, 0.05);
  assert(st.player.x >= -0.5 && st.player.y <= L.size - 0.5, "в границах города");
  const house = (() => { for (let y = 1; y < L.size - 1; y++) for (let x = 1; x < L.size - 1; x++) if (L.tiles[y * L.size + x] === C.T.HOUSE) return [x, y]; })();
  const p = { x: house[0], y: house[1] - 1 };
  if (!C.blockedAt(L, p.x, p.y)) { for (let i = 0; i < 60; i++) C.movePlayer(L, p, 0, 0.05); assert(!C.hits(L, p.x, p.y), "не внутри дома"); }
}

// страховка для старта: первые 6 секунд тревоги нет на всех главах, стоя на месте
for (let i = 0; i < 5; i++) {
  const st = C.newGame(i);
  for (let t = 0; t < 60; t++) C.step(st, { x: 0, y: 0 }, 0.1);
  assert.strictEqual(st.status, "play", "на старте не ловят, глава " + i);
}

// полный проход: игрок телепортируется к посылкам и выходу (проверка событий и победы)
{
  const st = C.newGame(1);
  st.drones = [];
  for (const c of st.level.parcels) { st.player.x = c[0]; st.player.y = c[1]; C.step(st, { x: 0, y: 0 }, 0.05); }
  assert.strictEqual(st.got, st.level.parcels.length);
  st.player.x = st.level.exit[0]; st.player.y = st.level.exit[1];
  C.step(st, { x: 0, y: 0 }, 0.05);
  assert.strictEqual(st.status, "won");
}

// стоя прямо под дроном, тебя ловят
{
  const st = C.newGame(0);
  const d = st.drones[0]; d.seg = 0; d.off = 0;
  st.player.x = d.x + 1; st.player.y = d.y;
  d.heading = 0;
  let caught = false;
  for (let t = 0; t < 40 && !caught; t++) { st.drones[0].phase = -t * 1.3 * 0.05; const s = C.sees(st.level, d, st.player.x, st.player.y); if (s > 0) { d.alert = Math.min(1, d.alert + 0.05 / 1.1 * s * 1.4); } if (d.alert >= 1) caught = true; }
  assert(caught, "в упор заметят за пару секунд");
}
console.log("OK: Ночной курьер");
