# Character Creator Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a character creator to The Cinder Vault. The player picks a name, a people, a class and ability scores. Those choices set the four skill bonuses used by the four trials.

**Architecture:** Rules live in one small script, `creator-rules.js`. It works as a browser global and as a Node module, so a plain Node script can check it. `index.html` keeps its one-file, no-dependency style: the creator is a second view in the same file, next to the existing game view. The dice CSS and the d20 animation stay as they are, so `tools/dice-parity.mjs` stays green.

**Tech Stack:** Plain HTML, CSS and ES5-style JavaScript (the `var`/`function` style already in `index.html`). Node for check scripts. No build step, no dependencies.

**Spec:** The "Design decisions" section of this document.

## Global Constraints

- Keep `index.html` self-contained apart from the new `creator-rules.js` script. No frameworks, no bundler, no new dependencies.
- Do not change any rule checked by `tools/dice-parity.mjs`: `@keyframes` blocks and the animation rules for `.die.is-rolling`, `.die-shadow.is-rolling`, `.die.is-landed`, `.die.is-landed .die-number`, `.tray.is-crit20 .ring`, `.tray.is-crit1 .ring`, `.tray.is-crit20 .spark`, `.tray.is-crit1 .spark`, `.die.is-crit20 .glow`. Also do not change `dice-demo/index.html`.
- Use the existing style: colours from the `:root` variables, `.panel`, `.roll-btn`, system font, `prefers-reduced-motion` support.
- Keep the existing game text language: English, short sentences.
- Do not commit or push unless the user asks.

## Review Focus

1. A name that is empty, only spaces, or longer than 24 characters: the sheet and the intro must show "Adventurer" or the first 24 characters, never a blank.
2. "New character" clicked during the roll animation or during the 1-second result hold: no old outcome is applied to the next run, and the die returns to its clean state.
3. Space pressed while the creator view is open or while typing a name: it must not roll the die. After the adventure starts, Space rolls again.
4. Changing class after editing scores: the scores reset to the new class suggestion, and 15, 13 and 11 each appear exactly once.
5. Hidden game view: `[hidden]` must beat `.game { display: grid }`, so the two views are never visible together.

---

## Design decisions

### Rules

Three abilities: Strength (`str`), Dexterity (`dex`), Intelligence (`int`).
Array: `[15, 13, 11]`, one score per ability. Proficiency bonus: `+2`.
Ability modifier: `Math.floor((score - 10) / 2)` (8→-1, 11→0, 13→+1, 15→+2, 18→+4).

Skills (id, name, ability, trial DC in `index.html`):

| id | name | ability | trial DC |
|---|---|---|---|
| `stealth` | Stealth | dex | 12 |
| `athletics` | Athletics | str | 13 |
| `arcana` | Arcana | int | 14 |
| `attack` | Attack | str | 15 |

Skill bonus = ability modifier + 2 if the class is trained in that skill.
Need to roll = `Math.max(1, Math.min(20, dc - mod))`.

Classes (`CLASSES` order matters: Fighter is the default):

| id | name | key ability | trained skills | blurb |
|---|---|---|---|---|
| `fighter` | Fighter | str | athletics, attack | A steady blade. Trained in Athletics and Attack. |
| `rogue` | Rogue | dex | stealth, attack | Quick and quiet. Trained in Stealth and Attack. |
| `ranger` | Ranger | dex | stealth, athletics | A hunter of the wild. Trained in Stealth and Athletics. |
| `wizard` | Wizard | int | arcana, attack | A student of old runes. Trained in Arcana and Attack. |

Peoples (narrative only, no bonus): `human` Human, `elf` Elf, `dwarf` Dwarf, `halfling` Halfling.

Suggested scores: key ability gets 15, then the other two abilities in `ABILITIES` order get 13 and 11.
Fighter `{str:15, dex:13, int:11}`; Rogue and Ranger `{str:13, dex:15, int:11}`; Wizard `{str:13, dex:11, int:15}`.

Example bonuses with suggested scores:
- Fighter: stealth +1, athletics +4, arcana +0, attack +4.
- Rogue: stealth +4, athletics +1, arcana +0, attack +3.
- Ranger: stealth +4, athletics +3, arcana +0, attack +1.
- Wizard: stealth +0, athletics +1, arcana +4, attack +3.

Character object: `{ name: string, species: 'human'|'elf'|'dwarf'|'halfling', classId: 'fighter'|'rogue'|'ranger'|'wizard', scores: { str: number, dex: number, int: number } }`.

### Screens and flow

1. Page load shows the **creator view** only.
2. Left panel: the form. Name text input (max 24 characters, placeholder "Adventurer"). People radio group. Class radio group with the class blurb under it. Three score selects, one per ability, built from the array values.
3. Right panel: live **character sheet**. Name (`sanitizeName` of the input), "<People> <Class>", a table with one row per skill (Skill, Ability, Bonus as `+4`/`+0`, Need as `9+`), and the "Start adventure" button. The sheet is the same for every game; the need column uses the DC of the matching trial in `scenes`.
4. Changing class sets the scores to that class's suggested scores. Changing a score select swaps values with the ability that held the chosen value.
5. "Start adventure" hides the creator view, shows the game view and runs the adventure with the character's bonuses and name.
6. The game view has two buttons: "Roll d20"/"Roll again"/"Play again" (existing `#rollBtn`) and "New character" (`#newCharBtn`). "New character" cancels timers, resets the die, shows the creator view with the last choices still in the form, and moves focus to the name input.
7. "Play again" keeps the same character.
8. Intro line of each run: `Torchlight flickers across the old vault door. <Name> the <People> <Class> steps forward. Four trials stand between them and the Ember Crown.`

---

### Task 1: Rules module and its check script

**Files:**
- Create: `creator-rules.js`
- Test: `tools/creator-rules.mjs`

**Interfaces:**
- Produces (browser global `CreatorRules`, Node `module.exports`):
  - `ARRAY: number[]` = `[15, 13, 11]`
  - `PROFICIENCY: number` = `2`
  - `ABILITIES: {id, name, short}[]` — `str` Strength STR, `dex` Dexterity DEX, `int` Intelligence INT
  - `SKILLS: {id, name, ability}[]` — stealth, athletics, arcana, attack
  - `SPECIES: {id, name}[]` — human, elf, dwarf, halfling
  - `CLASSES: {id, name, key, skills: string[], blurb}[]` — order and values as in the table above
  - `abilityMod(score: number): number`
  - `checkNeed(dc: number, mod: number): number`
  - `suggestScores(classId: string): {str, dex, int}` — throws `RangeError` on unknown class
  - `assignScore(scores, abilityId: string, value: number): {str, dex, int}` — new object, input not changed; swaps with the ability that holds `value`; throws `RangeError` on unknown ability or value not in `ARRAY`
  - `sanitizeName(raw: unknown): string` — collapse whitespace, trim, cut to 24 characters, fall back to `'Adventurer'`
  - `defaultCharacter(): Character` — `{ name: 'Adventurer', species: 'human', classId: 'fighter', scores: suggestScores('fighter') }`, with fresh objects each call
  - `skillMods(character: Character): {stealth, athletics, arcana, attack}` — throws `RangeError` on unknown class

- [ ] **Step 1: Write the failing test script `tools/creator-rules.mjs`**

ESM script, loads the module with `createRequire(import.meta.url)('../creator-rules.js')`. Runs a list of named cases with `assertEq` (deep equal for objects) and `assertThrows` (checks `RangeError`). Prints `ok`/`FAIL <name>` for each, then `RESULT: N passed, M failed`; exit 0 only when M is 0. Cases:

```js
// abilityMod
[8,-1],[9,-1],[10,0],[11,0],[12,1],[15,2],[17,3],[18,4]

// checkNeed(dc, mod)
[12,3,9],[13,1,12],[14,2,12],[15,5,10],[12,25,1],[15,-10,20]

// suggestScores
fighter -> {str:15,dex:13,int:11}
rogue   -> {str:13,dex:15,int:11}
ranger  -> {str:13,dex:15,int:11}
wizard  -> {str:13,dex:11,int:15}
each result uses the values 15, 13, 11 once
suggestScores('bard') throws RangeError

// skillMods (suggested scores)
fighter -> {stealth:1, athletics:4, arcana:0, attack:4}
rogue   -> {stealth:4, athletics:1, arcana:0, attack:3}
ranger  -> {stealth:4, athletics:3, arcana:0, attack:1}
wizard  -> {stealth:0, athletics:1, arcana:4, attack:3}
fighter with {str:11,dex:15,int:13} -> {stealth:2, athletics:2, arcana:1, attack:2}
skillMods with classId 'bard' throws RangeError

// assignScore
from {str:15,dex:13,int:11}: ('str', 11) -> {str:11,dex:13,int:15}
from {str:15,dex:13,int:11}: ('dex', 13) -> {str:15,dex:13,int:11} (new object, input not mutated)
('str', 12) throws RangeError
('luck', 15) throws RangeError

// sanitizeName
'  Ada   Lovelace ' -> 'Ada Lovelace'
'' -> 'Adventurer'
'   ' -> 'Adventurer'
null -> 'Adventurer'
'a'.repeat(30) -> 'a'.repeat(24)

// defaultCharacter
deep equals {name:'Adventurer', species:'human', classId:'fighter', scores:{str:15,dex:13,int:11}}
two calls do not share the scores object

// constants
SKILLS ids are exactly stealth, athletics, arcana, attack
every class has 2 distinct skills and both exist in SKILLS
SPECIES ids are human, elf, dwarf, halfling
```

- [ ] **Step 2: Run it and see it fail**

Run: `node tools/creator-rules.mjs`
Expected: non-zero exit, error that `creator-rules.js` is missing or `CreatorRules` is empty.

- [ ] **Step 3: Implement `creator-rules.js`**

Wrap in a UMD-style IIFE so it sets `window.CreatorRules` in the browser and `module.exports` in Node (`typeof module === 'object' && module.exports`). Put the constants and functions listed in the Interfaces block. `skillMods` and `suggestScores` find the class with a plain loop and throw `new RangeError('unknown class: ' + classId)` when it is not found. `assignScore` finds the ability that holds `value` and returns a new scores object. No DOM code in this file.

- [ ] **Step 4: Run the checks**

Run: `node tools/creator-rules.mjs && node tools/dice-parity.mjs`
Expected: `RESULT: ... 0 failed` and exit 0; `RESULT: animation matches (exit 0)`.

---

### Task 2: Creator view markup and styles (static shell)

**Files:**
- Modify: `index.html` (CSS, body markup)

**Interfaces:**
- Produces: element IDs used by Task 3 and 4: `creatorView`, `gameView`, `creatorForm`, `charName`, `speciesChoices`, `classChoices`, `classBlurb`, `scoreFields`, `sheetTitle`, `sheetSub`, `sheetBody` (the `<tbody>`), `startBtn`, `newCharBtn`. Existing IDs (`log`, `check`, `pips`, `tray`, `shadow`, `die`, `number`, `ring`, `sparks`, `result`, `rollBtn`) stay unchanged.

- [ ] **Step 1: Change the page structure in `index.html`**

- The existing `<main class="game">` gets `id="gameView" hidden` (keep everything inside it).
- Add a new `<main class="game" id="creatorView">` before it, with two `<section class="panel">` children:
  - Left (`.creator`): `<h1>Make your hero</h1>`, `<p class="lede">Pick a name, a people and a class. Your choices set your four skill bonuses.</p>`, `<form id="creatorForm" novalidate>` containing:
    - Name: `<label for="charName">Name</label>`, `<input id="charName" name="name" type="text" maxlength="24" autocomplete="off" spellcheck="false" placeholder="Adventurer">`
    - `<fieldset class="field"><legend>People</legend><div class="choices" id="speciesChoices"></div></fieldset>`
    - `<fieldset class="field"><legend>Class</legend><div class="choices" id="classChoices"></div><p class="class-blurb" id="classBlurb"></p></fieldset>`
    - `<fieldset class="field"><legend>Ability scores</legend><p class="field-hint">Assign 15, 13 and 11. A higher score gives a higher bonus.</p><div class="scores" id="scoreFields"></div></fieldset>`
  - Right (`.sheet`): `<div class="check">Character sheet</div>`, `<h2 id="sheetTitle">`, `<p class="sheet-sub" id="sheetSub">`, a `<table class="sheet-table">` with head `Skill / Ability / Bonus / Need` and `<tbody id="sheetBody">`, a `<p class="sheet-note">Need shows the roll you must get on the d20 for that trial.</p>` and `<button class="roll-btn" id="startBtn" type="button">Start adventure</button>`.
- In the game view, wrap `#rollBtn` and a new `<button class="roll-btn btn-ghost" id="newCharBtn" type="button">New character</button>` in `<div class="actions">`.
- Add `<script src="creator-rules.js"></script>` before the existing inline `<script>`.
- Do not edit the dice animation CSS, the `@keyframes` blocks, or any existing selectors listed in Global Constraints.

- [ ] **Step 2: Add the new CSS**

- `[hidden] { display: none !important; }`
- `.creator`, `.sheet`: reuse `.panel`; `.sheet { display: grid; gap: 12px; justify-items: center; }`
- `.field { margin: 0 0 16px; padding: 0; border: 0; }`, `.field > label, legend` label style (13px, 600, muted, uppercase, letter-spacing .08em), `.field-hint` small muted text.
- Name input: full width, `background: #201d3b`, border `1px solid #34315e`, radius 10px, padding 10px 12px, `color: var(--ink)`, font inherit, `user-select: text`.
- `.choices { display: flex; flex-wrap: wrap; gap: 8px; }`; each choice is a `<label class="choice">` with a visually hidden `<input type="radio">` and a text span. `.choice` looks like a pill (border `1px solid #34315e`, radius 999px, padding 8px 14px, cursor pointer). `input:checked + span` or `.choice:has(input:checked)` gets `border-color: var(--edge); background: rgba(132,119,255,.18); color: #fff`. Add a `.choice:focus-within` outline in `var(--gold)`.
- `.class-blurb { margin: 8px 0 0; color: var(--muted); font-size: 14px; min-height: 1.5em; }`
- `.scores { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }`; `.score-row` has a label and a `<select>` styled like the name input.
- `.sheet h2 { margin: 0; font-size: 24px; color: #fff; text-align: center; }`, `.sheet-sub { margin: 0; color: var(--muted); }`, `.sheet-table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }` with row lines `#2c2a4f`, muted right-aligned number columns, `.sheet-note` small muted.
- `.actions { display: flex; flex-wrap: wrap; gap: 12px; justify-content: center; }`; `.btn-ghost { background: #262247; box-shadow: 0 6px 0 #17152e, 0 12px 26px rgba(0,0,0,.35); }`.
- In the existing `@media (max-width: 760px)` block, add `.scores { grid-template-columns: 1fr; }`.
- In the reduced-motion block, add `.choice, .btn-ghost { transition: none; }`.

- [ ] **Step 3: Check the shell**

Run: `node tools/dice-parity.mjs && node tools/creator-rules.mjs`
Expected: both exit 0.
Open `index.html` through a local server on port 3000 and look at the preview: the creator is visible, the game view is not, the two panels sit side by side on desktop and stack on a narrow width, and the form controls are empty or show nothing broken (JS fills them in Task 3).

---

### Task 3: Creator interactivity and live sheet

**Files:**
- Modify: `index.html` (inline script)

**Interfaces:**
- Consumes: `CreatorRules.*` from Task 1; the IDs from Task 2.
- Produces: inline state `draft: Character` (raw name text in `charName.value`, `draft.name` updated from it); functions `renderChoices()`, `renderScores()`, `renderSheet()`, `readDraft()`; `startAdventure(character)` is declared in Task 4 and called by `#startBtn`.

- [ ] **Step 1: Build the controls from the rules**

- `renderChoices()` fills `speciesChoices` with one radio per `CreatorRules.SPECIES` (name `species`, value = id, id `species-<id>`) and `classChoices` with one per `CreatorRules.CLASSES` (name `classId`, value = id, id `class-<id>`), each inside a `<label class="choice">`. Check the one that matches `draft.species` / `draft.classId`. If the radios already exist, only update `checked`; do not rebuild them if that would drop keyboard focus (a simple approach: build once in `initCreator()`).
- `renderScores()` fills `scoreFields` with three rows, one per `CreatorRules.ABILITIES`: `<label for="score-<id>">Strength (STR)</label>` and `<select id="score-<id>" data-ability="<id>">` with options `15`, `13`, `11`, selected from `draft.scores[id]`. On `change`: `draft.scores = CreatorRules.assignScore(draft.scores, ability, Number(select.value))`, then `renderScores(); renderSheet();`.
- On class radio change: `draft.classId = value; draft.scores = CreatorRules.suggestScores(value); renderScores(); renderBlurb(); renderSheet();`.
- On species radio change: `draft.species = value; renderSheet();`.
- `renderBlurb()` sets `classBlurb.textContent` to the current class blurb.
- On `charName` `input`: `draft.name = input.value; renderSheet();` (only the sheet updates, so typing is not interrupted).
- `renderSheet()` sets: `sheetTitle.textContent = CreatorRules.sanitizeName(draft.name)`; `sheetSub.textContent = speciesName + ' ' + className`; `sheetBody` rows for each skill in `CreatorRules.SKILLS` with cells: skill name, ability short label, bonus (`mod >= 0 ? '+' + mod : String(mod)`), need (`CreatorRules.checkNeed(dcOfSkill(skill.id), mod) + '+'`). `dcOfSkill` looks up the matching `scenes` entry by `skill`. Mark the bonus cell with class `is-trained` when the class is trained in that skill.
- `initCreator()`: `draft = CreatorRules.defaultCharacter(); draft.name = '';` — then `renderChoices(); renderBlurb(); renderScores(); renderSheet();` and bind the events above.

- [ ] **Step 2: Call `initCreator()` at startup**

At the bottom, keep `buildPips();` and call `initCreator();`. Do not call `reset()` until an adventure starts (Task 4).

- [ ] **Step 3: Check in the preview**

Run: `node tools/creator-rules.mjs && node tools/dice-parity.mjs`. Open the preview and check:
- Default shows "Adventurer", "Human Fighter", Fighter blurb, scores 15/13/11 and bonuses stealth +1, athletics +4, arcana +0, attack +4.
- Typing `  Ada   Lovelace ` shows "Ada Lovelace" in the sheet title; clearing the name shows "Adventurer".
- Pick Wizard: scores become str 13, dex 11, int 15; sheet shows arcana +4, attack +3, athletics +1, stealth +0.
- Change Strength to 15 as a Rogue: Dexterity swaps to 13; only 15, 13, 11 appear once each; stealth becomes +3, athletics +2, attack +2.
- All controls work with Tab/arrow keys and show a visible focus ring.

---

### Task 4: Connect the creator to the adventure

**Files:**
- Modify: `index.html` (inline script, scenes)

**Interfaces:**
- Consumes: `startAdventure`, `showCreator`, `CreatorRules.skillMods`, `CreatorRules.sanitizeName`, `CreatorRules.checkNeed`, `CreatorRules.SPECIES`, `CreatorRules.CLASSES`.
- Produces: `character: Character | null`, `mods: {stealth, athletics, arcana, attack} | null`, `outcomeTimer` handle.

- [ ] **Step 1: Scenes use character bonuses**

- Remove the `mod:` value from every entry of `scenes` (keep `skill`, `dc`, `prompt`, `win`, `lose`). Change the scene `skill` values to the rule ids: `'stealth'`, `'athletics'`, `'arcana'`, `'attack'`.
- In `beginScene()`, `checkEl.textContent` keeps its format, using `sc.skill` capitalized (`skill.name` from `CreatorRules.SKILLS`): `Stealth check · DC 12 · +4 · need 8+`. Compute `need` with `CreatorRules.checkNeed(sc.dc, sc.mod)`.

- [ ] **Step 2: Start an adventure with a character**

- Add `startAdventure(ch)`:
  - `character = ch; mods = CreatorRules.skillMods(ch);`
  - `creatorView.hidden = true; gameView.hidden = false;`
  - `reset();`
  - `btn.focus();`
- In `reset()`:
  - `playlist = makePlaylist().map(function (sc) { var copy = Object.assign({}, sc); copy.mod = mods[sc.skill]; return copy; });` (the shuffle in `makePlaylist` still keeps the stone guardian last).
  - Intro entry: `'Torchlight flickers across the old vault door. ' + character.name + ' the ' + speciesName + ' ' + className + ' steps forward. Four trials stand between them and the Ember Crown.'`
  - Clear any pending `outcomeTimer` first.
- `#startBtn` click handler: build the character from the draft: `startAdventure(Object.assign({}, draft, { name: CreatorRules.sanitizeName(draft.name) }))`. `#creatorForm` `submit` does the same and calls `preventDefault()`.
- No change to the d20 roll, critical rules, pass rule (`value === 20 || (value !== 1 && total >= sc.dc)`), ending rule, or pip display.

- [ ] **Step 3: New character and timer guards**

- In `finish(value)`, store the delayed outcome: `outcomeTimer = window.setTimeout(function () { outcomeTimer = null; applyOutcome(value); }, RESULT_HOLD);`
- Add `showCreator()`:
  - clear `flickerTimer`, `safetyTimer`, `outcomeTimer` (and set each to `null`);
  - `phase = 'idle'; clearState();`
  - `gameView.hidden = true; creatorView.hidden = false;`
  - `renderSheet(); nameInput.focus();`
- `#newCharBtn` click calls `showCreator()`.
- In the `keydown` Space handler, return early when `creatorView` is visible (`!creatorView.hidden`) so Space does not roll. Space inside the name input is not prevented.
- After the adventure ends, `#rollBtn` keeps the "Play again" behavior and starts a new run with the same character. `#newCharBtn` stays enabled the whole time.

- [ ] **Step 4: Checks**

- Run: `node tools/creator-rules.mjs && node tools/dice-parity.mjs` → both exit 0.
- Open the preview and play through, checking Review Focus items 1–5:
  1. Start with an empty name → sheet title and intro show "Adventurer". Start with a 30-character name → cut to 24.
  2. Roll, click "New character" while the die is tumbling → no outcome appears, `#result` resets on next start. Roll again, click "New character" within 1 second of the number landing → when the new run starts, no old outcome is applied.
  3. On the creator, click a panel background and press Space → nothing rolls. Type a space in the name → no roll. In the game, press Space → rolls. After the end, Space → plays again with the same character.
  4. As a Fighter, change Dexterity to 15 (Strength becomes 13), then pick Rogue → scores reset to str 13, dex 15, int 11.
  5. Both views are never visible together, at desktop and narrow widths.
- Play one full game as a Rogue and one as a Wizard: each check line shows the character's real bonus, and the roll totals and pass/fail results match `value + mod` against the DC.

---

### Task 5: README and final check

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Update `README.md`**

Replace the placeholder text with a short description: the game (The Cinder Vault), the character creator (name, people, class, scores, how bonuses are computed in one or two lines), how to run it (open `index.html` through a local server, for example `python3 -m http.server 3000`), and the two checks:

```sh
node tools/creator-rules.mjs   # character rules
node tools/dice-parity.mjs     # d20 animation parity
```

- [ ] **Step 2: Final check**

Run: `node tools/creator-rules.mjs; echo "rules exit $?"; node tools/dice-parity.mjs; echo "parity exit $?"`
Expected: `rules exit 0` and `parity exit 0`.

Open the preview once more and look at the creator and the game after starting. Report exactly what was checked and what was not.
