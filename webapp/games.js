/* Чистая логика мини-игр без DOM: её можно проверять в Node (tests/test_games.js). */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.Games = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  function shuffle(arr, rnd) {
    for (let i = arr.length - 1; i > 0; i--) {
      const j = Math.floor(rnd() * (i + 1));
      [arr[i], arr[j]] = [arr[j], arr[i]];
    }
    return arr;
  }

  // ---------- 2048 ----------
  function slideLine(line) {
    const nums = line.filter(Boolean);
    const out = [];
    let gained = 0;
    for (let i = 0; i < nums.length; i++) {
      if (i + 1 < nums.length && nums[i] === nums[i + 1]) {
        out.push(nums[i] * 2);
        gained += nums[i] * 2;
        i++;
      } else {
        out.push(nums[i]);
      }
    }
    while (out.length < line.length) out.push(0);
    return { line: out, gained };
  }

  function move2048(board, dir) {
    const n = 4;
    const res = board.slice();
    let gained = 0;
    for (let i = 0; i < n; i++) {
      const idx = [];
      for (let j = 0; j < n; j++) {
        idx.push(
          dir === "left" ? i * n + j :
          dir === "right" ? i * n + (n - 1 - j) :
          dir === "up" ? j * n + i :
          (n - 1 - j) * n + i
        );
      }
      const r = slideLine(idx.map((k) => board[k]));
      idx.forEach((k, j) => { res[k] = r.line[j]; });
      gained += r.gained;
    }
    const moved = res.some((v, k) => v !== board[k]);
    return { board: res, gained, moved };
  }

  function addTile(board, rnd) {
    const empty = [];
    board.forEach((v, i) => { if (!v) empty.push(i); });
    if (!empty.length) return board;
    const b = board.slice();
    b[empty[Math.floor(rnd() * empty.length)]] = rnd() < 0.9 ? 2 : 4;
    return b;
  }

  function canMove2048(board) {
    return ["left", "right", "up", "down"].some((d) => move2048(board, d).moved);
  }

  function new2048(rnd) {
    return addTile(addTile(new Array(16).fill(0), rnd), rnd);
  }

  // ---------- Сапёр ----------
  function neighbors(i, w, h) {
    const x = i % w, y = Math.floor(i / w), out = [];
    for (let dy = -1; dy <= 1; dy++) {
      for (let dx = -1; dx <= 1; dx++) {
        if (!dx && !dy) continue;
        const nx = x + dx, ny = y + dy;
        if (nx >= 0 && nx < w && ny >= 0 && ny < h) out.push(ny * w + nx);
      }
    }
    return out;
  }

  function newMinesweeper(w, h, mines) {
    return {
      w, h, mines, mine: null, boom: -1,
      open: new Array(w * h).fill(false),
      flag: new Array(w * h).fill(false),
      over: false, won: false,
    };
  }

  function placeMines(state, safe, rnd) {
    const banned = new Set([safe].concat(neighbors(safe, state.w, state.h)));
    const cells = [];
    for (let i = 0; i < state.w * state.h; i++) if (!banned.has(i)) cells.push(i);
    shuffle(cells, rnd);
    state.mine = new Array(state.w * state.h).fill(false);
    cells.slice(0, Math.min(state.mines, cells.length)).forEach((i) => { state.mine[i] = true; });
  }

  function around(state, i) {
    return neighbors(i, state.w, state.h).filter((j) => state.mine && state.mine[j]).length;
  }

  function checkWin(state) {
    if (state.over) return;
    for (let i = 0; i < state.w * state.h; i++) if (!state.mine[i] && !state.open[i]) return;
    state.won = true;
    state.over = true;
  }

  function reveal(state, i, rnd) {
    if (state.over || state.flag[i] || state.open[i]) return state;
    if (!state.mine) placeMines(state, i, rnd);
    if (state.mine[i]) {
      state.over = true;
      state.open[i] = true;
      state.boom = i;
      return state;
    }
    const stack = [i];
    while (stack.length) {
      const k = stack.pop();
      if (state.open[k] || state.flag[k]) continue;
      state.open[k] = true;
      if (around(state, k) === 0) {
        neighbors(k, state.w, state.h).forEach((j) => { if (!state.open[j]) stack.push(j); });
      }
    }
    checkWin(state);
    return state;
  }

  function toggleFlag(state, i) {
    if (state.over || state.open[i]) return state;
    state.flag[i] = !state.flag[i];
    return state;
  }

  function flagsLeft(state) {
    return state.mines - state.flag.filter(Boolean).length;
  }

  // ---------- Память ----------
  function newDeck(symbols, rnd) {
    return shuffle(symbols.concat(symbols), rnd);
  }

  // ---------- Змейка ----------
  function placeFood(s, rnd) {
    const taken = new Set(s.snake.map((c) => c.y * s.w + c.x));
    const free = [];
    for (let i = 0; i < s.w * s.h; i++) if (!taken.has(i)) free.push(i);
    if (!free.length) return null;
    const k = free[Math.floor(rnd() * free.length)];
    return { x: k % s.w, y: Math.floor(k / s.w) };
  }

  function newSnake(w, h, rnd) {
    const y = Math.floor(h / 2);
    const s = {
      w, h, snake: [{ x: 3, y }, { x: 2, y }, { x: 1, y }],
      dir: { x: 1, y: 0 }, next: null, food: null, score: 0, over: false,
    };
    s.food = placeFood(s, rnd);
    return s;
  }

  function turn(s, dx, dy) {
    if (dx === -s.dir.x && dy === -s.dir.y) return s; // развернуться назад нельзя
    s.next = { x: dx, y: dy };
    return s;
  }

  function step(s, rnd) {
    if (s.over) return s;
    if (s.next) { s.dir = s.next; s.next = null; }
    const head = { x: s.snake[0].x + s.dir.x, y: s.snake[0].y + s.dir.y };
    if (head.x < 0 || head.y < 0 || head.x >= s.w || head.y >= s.h) { s.over = true; return s; }
    const eating = !!s.food && head.x === s.food.x && head.y === s.food.y;
    const body = eating ? s.snake : s.snake.slice(0, -1); // хвост освободится, если не едим
    if (body.some((c) => c.x === head.x && c.y === head.y)) { s.over = true; return s; }
    s.snake.unshift(head);
    if (eating) {
      s.score++;
      s.food = placeFood(s, rnd);
      if (!s.food) s.over = true; // поле заполнено — победа
    } else {
      s.snake.pop();
    }
    return s;
  }

  return {
    shuffle, slideLine, move2048, addTile, canMove2048, new2048,
    neighbors, newMinesweeper, reveal, toggleFlag, flagsLeft, around,
    newDeck, newSnake, turn, step,
  };
});
