// Checks the character creator rules in creator-rules.js.
// Usage: node tools/creator-rules.mjs
// Exit codes: 0 = all cases pass, 1 = at least one case failed.

import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);

let R = null;
let loadError = null;
try {
  R = require('../creator-rules.js');
  if (!R || typeof R !== 'object' || Object.keys(R).length === 0) {
    loadError = new Error('CreatorRules is empty');
    R = null;
  }
} catch (err) {
  loadError = err;
}

let passed = 0;
let failed = 0;

function show(value) {
  try {
    return JSON.stringify(value);
  } catch (err) {
    return String(value);
  }
}

function deepEqual(a, b) {
  if (Object.is(a, b)) return true;
  if (typeof a !== typeof b) return false;
  if (a === null || b === null || typeof a !== 'object') return false;
  if (Array.isArray(a) !== Array.isArray(b)) return false;
  const ka = Object.keys(a);
  const kb = Object.keys(b);
  if (ka.length !== kb.length) return false;
  for (const k of ka) {
    if (!Object.prototype.hasOwnProperty.call(b, k)) return false;
    if (!deepEqual(a[k], b[k])) return false;
  }
  return true;
}

function check(name, fn) {
  if (!R) {
    failed++;
    console.log(`FAIL ${name} (${loadError ? loadError.message : 'module not loaded'})`);
    return;
  }
  try {
    const result = fn();
    if (result === true) {
      passed++;
      console.log(`ok   ${name}`);
    } else {
      failed++;
      console.log(`FAIL ${name}${typeof result === 'string' ? ': ' + result : ''}`);
    }
  } catch (err) {
    failed++;
    console.log(`FAIL ${name}: ${err && err.message ? err.message : err}`);
  }
}

function assertEq(actual, expected, name) {
  check(name, function () {
    return deepEqual(actual, expected) || `expected ${show(expected)}, got ${show(actual)}`;
  });
}

function assertThrows(fn, name) {
  check(name, function () {
    try {
      fn();
    } catch (err) {
      if (err instanceof RangeError) return true;
      return `expected RangeError, got ${err && err.name}: ${err && err.message}`;
    }
    return 'expected RangeError, but no error was thrown';
  });
}

/* ---------- abilityMod ---------- */
for (const [score, expected] of [[8, -1], [9, -1], [10, 0], [11, 0], [12, 1], [15, 2], [17, 3], [18, 4]]) {
  assertEq(R && R.abilityMod && R.abilityMod(score), expected, `abilityMod(${score}) = ${expected}`);
}

/* ---------- checkNeed ---------- */
for (const [dc, mod, expected] of [[12, 3, 9], [13, 1, 12], [14, 2, 12], [15, 5, 10], [12, 25, 1], [15, -10, 20]]) {
  assertEq(R && R.checkNeed && R.checkNeed(dc, mod), expected, `checkNeed(${dc}, ${mod}) = ${expected}`);
}

/* ---------- suggestScores ---------- */
const SUGGEST = {
  fighter: { str: 15, dex: 13, int: 11 },
  rogue: { str: 13, dex: 15, int: 11 },
  ranger: { str: 13, dex: 15, int: 11 },
  wizard: { str: 13, dex: 11, int: 15 },
};
for (const id of Object.keys(SUGGEST)) {
  assertEq(R && R.suggestScores && R.suggestScores(id), SUGGEST[id], `suggestScores('${id}') = ${show(SUGGEST[id])}`);
}
for (const id of Object.keys(SUGGEST)) {
  check(`suggestScores('${id}') uses 15, 13, 11 once each`, function () {
    const s = R.suggestScores(id);
    const values = [s.str, s.dex, s.int].sort((a, b) => b - a);
    return deepEqual(values, [15, 13, 11]) || `got ${show(values)}`;
  });
}
assertThrows(function () { R && R.suggestScores && R.suggestScores('bard'); }, "suggestScores('bard') throws RangeError");

/* ---------- skillMods ---------- */
function makeChar(classId, scores) {
  return { name: 'Adventurer', species: 'human', classId: classId, scores: scores };
}
const MODS = {
  fighter: { stealth: 1, athletics: 4, arcana: 0, attack: 4 },
  rogue: { stealth: 4, athletics: 1, arcana: 0, attack: 3 },
  ranger: { stealth: 4, athletics: 3, arcana: 0, attack: 1 },
  wizard: { stealth: 0, athletics: 1, arcana: 4, attack: 3 },
};
for (const id of Object.keys(MODS)) {
  assertEq(R && R.skillMods && R.skillMods(makeChar(id, SUGGEST[id])), MODS[id], `skillMods(${id}, suggested) = ${show(MODS[id])}`);
}
assertEq(
  R && R.skillMods && R.skillMods(makeChar('fighter', { str: 11, dex: 15, int: 13 })),
  { stealth: 2, athletics: 2, arcana: 1, attack: 2 },
  'skillMods(fighter, str 11 dex 15 int 13) = stealth +2, athletics +2, arcana +1, attack +2'
);
assertThrows(
  function () { R && R.skillMods && R.skillMods(makeChar('bard', { str: 15, dex: 13, int: 11 })); },
  "skillMods with classId 'bard' throws RangeError"
);

/* ---------- assignScore ---------- */
const base = { str: 15, dex: 13, int: 11 };
assertEq(
  R && R.assignScore && R.assignScore(base, 'str', 11),
  { str: 11, dex: 13, int: 15 },
  "assignScore({str:15,dex:13,int:11}, 'str', 11) swaps with int -> {str:11,dex:13,int:15}"
);
check("assignScore({str:15,dex:13,int:11}, 'dex', 13) returns a new object and does not change the input", function () {
  const input = { str: 15, dex: 13, int: 11 };
  const out = R.assignScore(input, 'dex', 13);
  if (!deepEqual(out, { str: 15, dex: 13, int: 11 })) return `expected {str:15,dex:13,int:11}, got ${show(out)}`;
  if (out === input) return 'returned the same object as the input';
  if (!deepEqual(input, { str: 15, dex: 13, int: 11 })) return `input was changed to ${show(input)}`;
  return true;
});
assertThrows(function () { R && R.assignScore && R.assignScore({ str: 15, dex: 13, int: 11 }, 'str', 12); }, "assignScore('str', 12) throws RangeError");
assertThrows(function () { R && R.assignScore && R.assignScore({ str: 15, dex: 13, int: 11 }, 'luck', 15); }, "assignScore('luck', 15) throws RangeError");

/* ---------- sanitizeName ---------- */
assertEq(R && R.sanitizeName && R.sanitizeName('  Ada   Lovelace '), 'Ada Lovelace', "sanitizeName('  Ada   Lovelace ') = 'Ada Lovelace'");
assertEq(R && R.sanitizeName && R.sanitizeName(''), 'Adventurer', "sanitizeName('') = 'Adventurer'");
assertEq(R && R.sanitizeName && R.sanitizeName('   '), 'Adventurer', "sanitizeName('   ') = 'Adventurer'");
assertEq(R && R.sanitizeName && R.sanitizeName(null), 'Adventurer', "sanitizeName(null) = 'Adventurer'");
assertEq(R && R.sanitizeName && R.sanitizeName('a'.repeat(30)), 'a'.repeat(24), 'sanitizeName(30 a) = 24 a');

/* ---------- defaultCharacter ---------- */
assertEq(
  R && R.defaultCharacter && R.defaultCharacter(),
  { name: 'Adventurer', species: 'human', classId: 'fighter', scores: { str: 15, dex: 13, int: 11 } },
  "defaultCharacter() = {name:'Adventurer', species:'human', classId:'fighter', scores:{str:15,dex:13,int:11}}"
);
check('two defaultCharacter() calls do not share the scores object', function () {
  const a = R.defaultCharacter();
  const b = R.defaultCharacter();
  if (a.scores === b.scores) return 'both calls returned the same scores object';
  a.scores.str = 1;
  if (b.scores.str !== 15) return `second scores object was changed through the first: ${show(b.scores)}`;
  return true;
});

/* ---------- constants ---------- */
assertEq(
  R && R.SKILLS && R.SKILLS.map((s) => s.id),
  ['stealth', 'athletics', 'arcana', 'attack'],
  'SKILLS ids are exactly stealth, athletics, arcana, attack'
);
check('every class has 2 distinct skills and both exist in SKILLS', function () {
  const ids = R.SKILLS.map((s) => s.id);
  for (const c of R.CLASSES) {
    if (!Array.isArray(c.skills) || c.skills.length !== 2) return `class ${c.id} has skills ${show(c.skills)}`;
    if (c.skills[0] === c.skills[1]) return `class ${c.id} has duplicate skills ${show(c.skills)}`;
    for (const s of c.skills) {
      if (ids.indexOf(s) === -1) return `class ${c.id} skill ${s} is not in SKILLS`;
    }
  }
  return true;
});
assertEq(
  R && R.SPECIES && R.SPECIES.map((s) => s.id),
  ['human', 'elf', 'dwarf', 'halfling'],
  'SPECIES ids are human, elf, dwarf, halfling'
);

console.log(`RESULT: ${passed} passed, ${failed} failed`);
process.exitCode = failed === 0 ? 0 : 1;
