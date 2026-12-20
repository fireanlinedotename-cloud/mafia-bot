// Проверка логики новых мини-игр.  Запуск: node tests/test_games2.js
const assert = require("assert");
const G = require("../webapp/games2.js");

// ---- Взлом сейфа
assert.deepStrictEqual(G.scoreGuess("1234", "1234"), { bulls: 4, cows: 0 });
assert.deepStrictEqual(G.scoreGuess("1234", "4321"), { bulls: 0, cows: 4 });
assert.deepStrictEqual(G.scoreGuess("1234", "1243"), { bulls: 2, cows: 2 });
assert.deepStrictEqual(G.scoreGuess("1234", "5678"), { bulls: 0, cows: 0 });
assert.deepStrictEqual(G.scoreGuess("1234", "1567"), { bulls: 1, cows: 0 });
assert.ok(G.validCode("0123") && !G.validCode("1123") && !G.validCode("123") && !G.validCode("12a4"));
assert.strictEqual(G.allCodes().length, 5040);
for (let seed = 1; seed <= 50; seed++) {
  const code = G.newCode(G.mulberry32(seed));
  assert.ok(G.validCode(code));
}
{ // кандидаты всегда содержат загаданный код и стабильно сужаются; за 7 ходов код находится
  const secret = "7305";
  let hist = [];
  assert.strictEqual(G.candidates(hist).length, 5040);
  let cand = G.allCodes(), guess = "0123", steps = 0;
  while (steps < 10) {
    steps++;
    const r = G.scoreGuess(secret, guess);
    hist.push({ guess, bulls: r.bulls, cows: r.cows });
    cand = G.candidates(hist);
    assert.ok(cand.includes(secret));
    if (r.bulls === 4) break;
    guess = cand[0];
  }
  assert.ok(steps <= 9 && hist[hist.length - 1].bulls === 4, "простая стратегия находит код");
}

// ---- Найди мафию
{
  assert.strictEqual(G.evalStatement({ t: "is", a: 0, v: true }, [true, false]), true);
  assert.strictEqual(G.evalStatement({ t: "one", a: 0, b: 1 }, [true, true]), false);
  assert.strictEqual(G.evalStatement({ t: "any", a: 0, b: 1 }, [false, true]), true);
  assert.strictEqual(G.evalStatement({ t: "none", a: 0, b: 1 }, [false, false]), true);
  for (let level = 0; level < G.MAFIA_LEVELS.length; level++) {
    for (let seed = 1; seed <= 60; seed++) {
      const rnd = G.mulberry32(seed * 31 + level);
      const p = G.newMafiaPuzzle(level, rnd);
      assert.ok(p, "загадка найдена: уровень " + level + ", seed " + seed);
      assert.strictEqual(p.solution.filter(Boolean).length, p.k);
      const sols = G.consistent(p.statements, p.k);
      assert.strictEqual(sols.length, 1, "решение единственно");
      assert.deepStrictEqual(sols[0], p.solution);
      p.statements.forEach((st, i) => {
        assert.ok(st.a !== i && (st.b === undefined || st.b !== i), "про себя не говорят");
        assert.strictEqual(G.evalStatement(st, p.solution), !p.solution[i], "мирный говорит правду, мафия лжёт");
        assert.ok(G.statementText(st, p.names).length > 5);
      });
      const picked = p.solution.map((m, i) => (m ? i : -1)).filter((i) => i >= 0);
      assert.ok(G.checkAccusation(p, picked));
      assert.ok(!G.checkAccusation(p, picked.slice(0, -1)));
      const wrong = [0, 1, 2, 3, 4, 5, 6].slice(0, p.n).filter((i) => !picked.includes(i)).slice(0, p.k);
      assert.ok(!G.checkAccusation(p, wrong));
      const h = G.hintCivilian(p, [], G.mulberry32(seed));
      assert.ok(h >= 0 && !p.solution[h]);
    }
  }
}

// ---- Дуэль на реакцию
{
  assert.strictEqual(G.judgeRound(null, 300), "bot");
  assert.strictEqual(G.judgeRound(50, 300), "bot");
  assert.strictEqual(G.judgeRound(250, 300), "player");
  assert.strictEqual(G.judgeRound(350, 300), "bot");
  const rnd = G.mulberry32(4);
  for (let r = 0; r < 12; r++) {
    const b = G.botReaction(r, rnd);
    assert.ok(b >= 140 && b <= 500, "реакция бота разумна: " + b);
    const w = G.waitTime(rnd);
    assert.ok(w >= 1200 && w < 4700);
  }
  const m = G.newReactionMatch();
  G.applyRound(m, "player", 240); G.applyRound(m, "bot", 0); G.applyRound(m, "player", 255);
  assert.ok(!m.over);
  G.applyRound(m, "player", 230);
  assert.ok(m.over && m.winner === "player" && m.times.length === 3);
  G.applyRound(m, "bot", 0);
  assert.strictEqual(m.bot, 1, "после конца матча счёт не меняется");
}

// ---- Тень
{
  // страж ходит туда-сюда и смотрит туда, куда пойдёт
  const g = { path: [[1, 1], [2, 1], [3, 1]] };
  assert.deepStrictEqual(G.guardAt(g, 0), { x: 1, y: 1, dx: 1, dy: 0 });
  assert.deepStrictEqual(G.guardAt(g, 2), { x: 3, y: 1, dx: -1, dy: 0 });
  assert.deepStrictEqual(G.guardAt(g, 4), { x: 1, y: 1, dx: 1, dy: 0 });
  // простой уровень: стена закрывает обзор, игрока замечают в зоне видимости
  const walls = new Array(49).fill(false);
  walls[1 * 7 + 3] = true;
  const level = { w: 7, h: 7, walls, start: [0, 6], exit: [6, 0], guards: [{ path: [[0, 1], [1, 1]] }] };
  assert.ok(G.seen(level, 1, 1, 0) && G.seen(level, 2, 1, 0) && !G.seen(level, 4, 1, 0), "стена обрывает взгляд");
  assert.strictEqual(G.play(level, { x: 0, y: 6, t: 0 }, "left"), null, "в стену ходить нельзя");
  assert.ok(G.play(level, { x: 0, y: 6, t: 0 }, "up"));
  // схватка в «проходе сквозь стража» тоже ловит
  const lv2 = { w: 7, h: 7, walls: new Array(49).fill(false), start: [0, 3], exit: [6, 3], guards: [{ path: [[1, 3], [2, 3]] }] };
  const r = G.play(lv2, { x: 2, y: 3, t: 0 }, "left");
  assert.ok(r.caught, "страж на соседней клетке замечает");
  // каждый из первых 40 уровней проходим, решение воспроизводится ходами, а стражи реально мешают
  for (let i = 0; i < 40; i++) {
    const lvl = G.makeLevel(i);
    assert.ok(lvl && lvl.guards.length >= 1, "уровень " + i);
    assert.ok(!lvl.walls[lvl.start[1] * lvl.w + lvl.start[0]] && !lvl.walls[lvl.exit[1] * lvl.w + lvl.exit[0]]);
    const sol = G.solve(lvl);
    assert.ok(sol && sol.length > 0, "решение уровня " + i);
    let st = { x: lvl.start[0], y: lvl.start[1], t: 0 }, res = null;
    for (const a of sol) { res = G.play(lvl, st, a); assert.ok(res && !res.caught, "ход решения безопасен"); st = res; }
    assert.ok(res.won, "решение приводит к выходу");
    assert.deepStrictEqual(G.makeLevel(i), lvl, "уровни детерминированы");
  }
  const harder = [0, 1, 2, 3, 4, 5, 6, 7].map((i) => G.makeLevel(i).guards.length);
  assert.ok(harder[7] >= harder[0], "стражей становится не меньше");
}
console.log("OK: новые мини-игры");
