/* Логика новых мини-игр без DOM (проверяется в Node: tests/test_games2.js).
   «Взлом сейфа», «Найди мафию», «Дуэль на реакцию» и «Тень». */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.Games2 = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  function mulberry32(seed) {          // детерминированный генератор: у всех одинаковые уровни «Тени»
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function pick(arr, rnd) { return arr[Math.floor(rnd() * arr.length)]; }

  // ================= Взлом сейфа (быки и коровы) =================
  const CODE_LEN = 4;

  function newCode(rnd) {
    const d = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9];
    for (let i = d.length - 1; i > 0; i--) {
      const j = Math.floor(rnd() * (i + 1));
      [d[i], d[j]] = [d[j], d[i]];
    }
    return d.slice(0, CODE_LEN).join("");
  }

  function validCode(s) {
    return typeof s === "string" && s.length === CODE_LEN && /^[0-9]+$/.test(s) && new Set(s).size === CODE_LEN;
  }

  /** bulls — цифра на своём месте, cows — цифра есть, но стоит не там. */
  function scoreGuess(secret, guess) {
    let bulls = 0, common = 0;
    for (let i = 0; i < CODE_LEN; i++) {
      if (guess[i] === secret[i]) bulls++;
      if (secret.indexOf(guess[i]) >= 0) common++;
    }
    return { bulls, cows: common - bulls };
  }

  function allCodes() {
    const out = [];
    for (let n = 0; n < 10000; n++) {
      const s = String(n).padStart(CODE_LEN, "0");
      if (validCode(s)) out.push(s);
    }
    return out;
  }

  /** Сколько кодов ещё возможно после всех ответов сейфа (подсказка игроку). */
  function candidates(history) {
    return allCodes().filter((c) => history.every((h) => {
      const r = scoreGuess(c, h.guess);
      return r.bulls === h.bulls && r.cows === h.cows;
    }));
  }

  // ================= Найди мафию (логическая загадка) =================
  const NAMES = ["Аня", "Борис", "Вика", "Гоша", "Дима", "Ева", "Жора"];

  /** Утверждение: {t:"is", a, v} «a — мафия/не мафия»; {t:"one", a, b} «ровно один из a, b — мафия»;
      {t:"any", a, b} «хотя бы один из a, b — мафия»; {t:"none", a, b} «ни один из a, b не мафия». */
  function evalStatement(st, mafia) {
    if (st.t === "is") return mafia[st.a] === st.v;
    if (st.t === "one") return mafia[st.a] !== mafia[st.b];
    if (st.t === "any") return mafia[st.a] || mafia[st.b];
    return !mafia[st.a] && !mafia[st.b];
  }

  /** Все расстановки ровно k мафиози, согласованные с высказываниями:
      мирный говорит правду, мафия лжёт. */
  function consistent(statements, k) {
    const n = statements.length, out = [];
    for (let mask = 0; mask < (1 << n); mask++) {
      const mafia = [];
      let cnt = 0;
      for (let i = 0; i < n; i++) { mafia.push(!!(mask & (1 << i))); if (mask & (1 << i)) cnt++; }
      if (cnt !== k) continue;
      if (statements.every((st, i) => evalStatement(st, mafia) === !mafia[i])) out.push(mafia);
    }
    return out;
  }

  function randomStatement(n, who, rnd) {
    const others = [];
    for (let i = 0; i < n; i++) if (i !== who) others.push(i);
    const a = pick(others, rnd);
    const r = rnd();
    if (r < 0.4) return { t: "is", a, v: rnd() < 0.6 };
    let b = pick(others, rnd);
    while (b === a) b = pick(others, rnd);
    return { t: r < 0.65 ? "one" : r < 0.85 ? "any" : "none", a, b };
  }

  const MAFIA_LEVELS = [
    { n: 5, k: 1, label: "Лёгкий" },
    { n: 6, k: 2, label: "Средний" },
    { n: 7, k: 2, label: "Сложный" },
  ];

  /** Загадка с единственным решением. Возвращает {n, k, names, statements, solution}. */
  function newMafiaPuzzle(level, rnd) {
    const { n, k } = MAFIA_LEVELS[Math.max(0, Math.min(level, MAFIA_LEVELS.length - 1))];
    for (let attempt = 0; attempt < 5000; attempt++) {
      const ids = [];
      for (let i = 0; i < n; i++) ids.push(i);
      for (let i = n - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [ids[i], ids[j]] = [ids[j], ids[i]]; }
      const mafia = new Array(n).fill(false);
      ids.slice(0, k).forEach((i) => { mafia[i] = true; });
      const statements = [];
      for (let i = 0; i < n; i++) {
        let st, guard = 0;
        do { st = randomStatement(n, i, rnd); guard++; } while (evalStatement(st, mafia) === mafia[i] && guard < 200);
        statements.push(st);
      }
      if (statements.some((st, i) => evalStatement(st, mafia) === mafia[i])) continue;  // не удалось подобрать
      const sols = consistent(statements, k);
      if (sols.length === 1) return { n, k, names: NAMES.slice(0, n), statements, solution: mafia };
    }
    return null;
  }

  function statementText(st, names) {
    const A = names[st.a], B = names[st.b];
    if (st.t === "is") return st.v ? A + " — мафия" : A + " — не мафия";
    if (st.t === "one") return "Ровно один из двоих, " + A + " или " + B + ", — мафия";
    if (st.t === "any") return "Хотя бы один из двоих, " + A + " или " + B + ", — мафия";
    return A + " и " + B + " — оба не мафия";
  }

  function checkAccusation(puzzle, picked) {
    const set = new Set(picked);
    return picked.length === puzzle.k && puzzle.solution.every((m, i) => m === set.has(i));
  }

  /** Подсказка: один гарантированно мирный (с ним можно сверять остальных), которого ещё не раскрыли. */
  function hintCivilian(puzzle, revealed, rnd) {
    const free = [];
    puzzle.solution.forEach((m, i) => { if (!m && revealed.indexOf(i) < 0) free.push(i); });
    return free.length ? pick(free, rnd) : -1;
  }

  // ================= Дуэль на реакцию =================
  function waitTime(rnd) { return 1200 + Math.floor(rnd() * 3500); }

  /** Реакция бота: с каждым раундом чуть быстрее, но человек всё равно может его обогнать. */
  function botReaction(round, rnd) {
    const base = Math.max(210, 400 - round * 25);
    return Math.round(base + (rnd() - 0.5) * 140);
  }

  const MIN_HUMAN_MS = 100;           // быстрее человек не реагирует: считаем это угадыванием
  /** playerMs = null — выстрелил до сигнала. Возвращает "player" или "bot". */
  function judgeRound(playerMs, botMs) {
    if (playerMs === null || playerMs < MIN_HUMAN_MS) return "bot";
    return playerMs <= botMs ? "player" : "bot";
  }

  function newReactionMatch() { return { round: 0, player: 0, bot: 0, times: [], over: false, winner: null, to: 3 }; }

  function applyRound(m, winner, playerMs) {
    if (m.over) return m;
    m[winner]++;
    m.round++;
    if (playerMs !== null && playerMs >= MIN_HUMAN_MS && winner === "player") m.times.push(playerMs);
    if (m.player >= m.to || m.bot >= m.to) { m.over = true; m.winner = m.player > m.bot ? "player" : "bot"; }
    return m;
  }

  // ================= Тень (скрытность по ходам) =================
  const W = 7, H = 7, RANGE = 3;
  const DIRS = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0], wait: [0, 0] };

  function isWall(level, x, y) {
    return x < 0 || y < 0 || x >= level.w || y >= level.h || level.walls[y * level.w + x];
  }

  /** Положение и направление взгляда стража в момент t: он ходит туда-сюда по отрезку и смотрит туда, куда пойдёт. */
  function guardAt(g, t) {
    const k = g.path.length - 1, period = 2 * k, i = ((t % period) + period) % period;
    const idx = i <= k ? i : period - i;
    const nextIdx = ((i + 1) % period) <= k ? ((i + 1) % period) : period - ((i + 1) % period);
    const cur = g.path[idx], nxt = g.path[nextIdx];
    return { x: cur[0], y: cur[1], dx: Math.sign(nxt[0] - cur[0]), dy: Math.sign(nxt[1] - cur[1]) };
  }

  function visionCells(level, t) {
    const cells = [];
    level.guards.forEach((g) => {
      const s = guardAt(g, t);
      cells.push([s.x, s.y]);
      for (let i = 1; i <= RANGE; i++) {
        const x = s.x + s.dx * i, y = s.y + s.dy * i;
        if (isWall(level, x, y)) break;
        cells.push([x, y]);
      }
    });
    return cells;
  }

  function seen(level, x, y, t) {
    return visionCells(level, t).some((c) => c[0] === x && c[1] === y);
  }

  /** Один ход игрока. Недопустимый ход (в стену) возвращает null. Заметят — caught: true. */
  function play(level, st, action) {
    const d = DIRS[action];
    if (!d) return null;
    const nx = st.x + d[0], ny = st.y + d[1];
    if (isWall(level, nx, ny)) return null;
    const t2 = st.t + 1;
    const caught = seen(level, nx, ny, st.t) || seen(level, nx, ny, t2);
    const won = !caught && nx === level.exit[0] && ny === level.exit[1];
    return { x: nx, y: ny, t: t2, caught, won };
  }

  function levelPeriod(level) {
    let p = 1;
    level.guards.forEach((g) => {
      const q = 2 * (g.path.length - 1);
      const gcd = (a, b) => (b ? gcd(b, a % b) : a);
      p = (p / gcd(p, q)) * q;
    });
    return p;
  }

  /** Кратчайший список ходов без обнаружения или null. Для проверки уровней и подсказки. */
  function solve(level) {
    const P = levelPeriod(level), start = { x: level.start[0], y: level.start[1], t: 0 };
    if (seen(level, start.x, start.y, 0)) return null;
    const key = (s) => (s.y * level.w + s.x) * P + (s.t % P);
    const prev = new Map([[key(start), null]]);
    let frontier = [start];
    while (frontier.length) {
      const next = [];
      for (const s of frontier) {
        for (const a of ["up", "down", "left", "right", "wait"]) {
          const r = play(level, s, a);
          if (!r || r.caught) continue;
          const k = key(r);
          if (prev.has(k)) continue;
          prev.set(k, { from: s, a });
          if (r.won) {
            const path = [];
            let cur = k;
            while (prev.get(cur)) { const p = prev.get(cur); path.push(p.a); cur = key(p.from); }
            return path.reverse();
          }
          next.push({ x: r.x, y: r.y, t: r.t % P });
        }
      }
      frontier = next;
    }
    return null;
  }

  /** Длина кратчайшего пути, если стражей нет. Нужна, чтобы стражи реально мешали. */
  function freePathLength(level) {
    const free = Object.assign({}, level, { guards: [] });
    const r = solve(free);
    return r ? r.length : null;
  }

  function buildLevel(index, rnd) {
    const walls = new Array(W * H).fill(false);
    const start = [0, H - 1], exit = [W - 1, 0];
    const wallCount = 5 + Math.min(index, 8);
    for (let i = 0; i < wallCount; i++) {
      const x = Math.floor(rnd() * W), y = Math.floor(rnd() * H);
      if ((x === start[0] && y === start[1]) || (x === exit[0] && y === exit[1])) continue;
      walls[y * W + x] = true;
    }
    const guards = [];
    const count = Math.min(1 + Math.floor(index / 2), 3);
    for (let tries = 0; guards.length < count && tries < 60; tries++) {
      const horizontal = rnd() < 0.5, len = 3 + Math.floor(rnd() * 3);   // от 3 до 5 клеток пути
      const x0 = Math.floor(rnd() * (horizontal ? W - len + 1 : W)), y0 = Math.floor(rnd() * (horizontal ? H : H - len + 1));
      const path = [];
      for (let i = 0; i < len; i++) path.push(horizontal ? [x0 + i, y0] : [x0, y0 + i]);
      if (path.some((c) => walls[c[1] * W + c[0]])) continue;
      if (path.some((c) => (c[0] === start[0] && c[1] === start[1]) || (c[0] === exit[0] && c[1] === exit[1]))) continue;
      if (guards.some((g) => g.path.some((c) => path.some((d) => d[0] === c[0] && d[1] === c[1])))) continue;
      guards.push({ path });
    }
    return { w: W, h: H, walls, start, exit, guards, index };
  }

  /** Уровень по номеру: один и тот же у всех игроков, всегда проходимый и с нетривиальным решением. */
  function makeLevel(index) {
    const rnd = mulberry32(index * 7919 + 13);
    let fallback = null;
    for (let attempt = 0; attempt < 400; attempt++) {
      const level = buildLevel(index, rnd);
      if (!level.guards.length) continue;
      const sol = solve(level);
      if (!sol) continue;
      fallback = fallback || level;
      const free = freePathLength(level);
      if (free !== null && sol.length >= free + 2 && sol.length <= free + 14) return level;
    }
    return fallback;
  }

  return {
    mulberry32,
    CODE_LEN, newCode, validCode, scoreGuess, allCodes, candidates,
    MAFIA_LEVELS, NAMES, evalStatement, consistent, newMafiaPuzzle, statementText, checkAccusation, hintCivilian,
    waitTime, botReaction, judgeRound, newReactionMatch, applyRound, MIN_HUMAN_MS,
    W, H, RANGE, DIRS, guardAt, visionCells, seen, play, solve, freePathLength, makeLevel, levelPeriod,
  };
});
