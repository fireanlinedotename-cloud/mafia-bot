// Проверка чистой логики мини-игр.  Запуск: node tests/test_games.js
const assert = require("assert");
const G = require("../webapp/games.js");

function seeded(seed) {           // детерминированный генератор случайных чисел
  let s = seed >>> 0;
  return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
}

// ---- 2048
assert.deepStrictEqual(G.slideLine([2, 2, 2, 2]), { line: [4, 4, 0, 0], gained: 8 });
assert.deepStrictEqual(G.slideLine([2, 0, 2, 4]), { line: [4, 4, 0, 0], gained: 4 });
assert.deepStrictEqual(G.slideLine([4, 2, 2, 0]).line, [4, 4, 0, 0]);
assert.deepStrictEqual(G.slideLine([2, 4, 8, 16]).line, [2, 4, 8, 16]);
const b = [2,0,0,2, 0,0,0,0, 4,4,0,0, 0,0,0,2];
assert.deepStrictEqual(G.move2048(b, "left").board, [4,0,0,0, 0,0,0,0, 8,0,0,0, 2,0,0,0]);
assert.deepStrictEqual(G.move2048(b, "right").board.slice(0, 4), [0,0,0,4]);
assert.strictEqual(G.move2048(b, "up").board[3], 4);         // 2 сверху и 2 снизу слились
assert.strictEqual(G.move2048([2,4,2,4, 4,2,4,2, 2,4,2,4, 4,2,4,2], "left").moved, false);
assert.strictEqual(G.canMove2048([2,4,2,4, 4,2,4,2, 2,4,2,4, 4,2,4,2]), false);
assert.strictEqual(G.canMove2048([2,2,0,0].concat(new Array(12).fill(0))), true);
let g = G.new2048(seeded(1));
assert.strictEqual(g.filter(Boolean).length, 2);
for (let i = 0; i < 500; i++) {           // партия случайными ходами не ломает доску
  const r = G.move2048(g, ["left", "right", "up", "down"][i % 4]);
  if (r.moved) g = G.addTile(r.board, seeded(i));
  assert.ok(g.every((v) => v === 0 || (v & (v - 1)) === 0), "только степени двойки");
}

// ---- Сапёр
for (let seed = 1; seed <= 200; seed++) {
  const rnd = seeded(seed);
  const st = G.newMinesweeper(9, 9, 10);
  const first = Math.floor(rnd() * 81);
  G.reveal(st, first, rnd);
  assert.ok(!st.over || st.won, "первый ход безопасен");
  assert.strictEqual(st.mine.filter(Boolean).length, 10);
  assert.ok(!st.mine[first]);
  G.neighbors(first, 9, 9).forEach((j) => assert.ok(!st.mine[j], "вокруг первой клетки нет мин"));
  assert.ok(st.open[first]);
}
{ // победа: открываем все безопасные клетки
  const rnd = seeded(7), st = G.newMinesweeper(9, 9, 10);
  G.reveal(st, 40, rnd);
  for (let i = 0; i < 81; i++) if (!st.mine[i]) G.reveal(st, i, rnd);
  assert.ok(st.won && st.over);
}
{ // проигрыш: наступаем на мину; флаг защищает клетку
  const rnd = seeded(9), st = G.newMinesweeper(9, 9, 10);
  G.reveal(st, 0, rnd);
  const mine = st.mine.findIndex(Boolean);
  G.toggleFlag(st, mine);
  assert.strictEqual(G.flagsLeft(st), 9);
  G.reveal(st, mine, rnd);
  assert.ok(!st.over, "клетка с флажком не открывается");
  G.toggleFlag(st, mine);
  G.reveal(st, mine, rnd);
  assert.ok(st.over && !st.won && st.boom === mine);
}

// ---- Память
const deck = G.newDeck(["a", "b", "c", "d", "e", "f", "g", "h"], seeded(3));
assert.strictEqual(deck.length, 16);
assert.ok(["a","b","c","d","e","f","g","h"].every((s) => deck.filter((x) => x === s).length === 2));

// ---- Змейка
{
  const rnd = seeded(5), s = G.newSnake(16, 16, rnd);
  assert.strictEqual(s.snake.length, 3);
  G.turn(s, -1, 0);                       // назад нельзя
  assert.strictEqual(s.next, null);
  s.food = { x: s.snake[0].x + 1, y: s.snake[0].y };
  G.step(s, rnd);
  assert.strictEqual(s.score, 1);
  assert.strictEqual(s.snake.length, 4);
  for (let i = 0; i < 40 && !s.over; i++) G.step(s, rnd);
  assert.ok(s.over, "упёрлись в стену");
}
{
  const rnd = seeded(6), s = G.newSnake(16, 16, rnd);   // врезаемся в себя
  s.snake = [{x:5,y:5},{x:5,y:6},{x:4,y:6},{x:4,y:5},{x:4,y:4}];
  s.dir = {x:0,y:-1}; s.food = {x:0,y:0};
  G.turn(s, -1, 0);
  G.step(s, rnd);
  assert.ok(s.over, "врезались в хвост");
}
{
  const rnd = seeded(8), s = G.newSnake(16, 16, rnd);   // в освобождающуюся клетку хвоста можно
  s.snake = [{x:2,y:2},{x:2,y:3},{x:3,y:3},{x:3,y:2}];
  s.dir = {x:0,y:1}; s.food = {x:9,y:9};
  G.turn(s, 1, 0);
  G.step(s, rnd);
  assert.ok(!s.over);
}
console.log("OK: логика игр");
