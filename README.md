# The Cinder Vault

A short D&D-style adventure in the browser. Pick a hero, then try four trials. Each trial is one d20 roll.

## Character creator

The page opens on the character creator. Pick a name, a people, a class and three ability scores (Strength, Dexterity, Intelligence).

- The people (Human, Elf, Dwarf, Halfling) is for flavour only.
- The class (Fighter, Rogue, Ranger, Wizard) sets suggested scores and two trained skills.
- Assign the scores 15, 13 and 11. Changing a score swaps values with the ability that held it.

Skill bonus = ability modifier + 2 if the class is trained in that skill. The ability modifier is `Math.floor((score - 10) / 2)`. The character sheet shows the bonus and the roll you need on the d20 for each trial. The rules live in `creator-rules.js`.

## Run it

Open `index.html` through a local server. For example:

```sh
python3 -m http.server 3000
```

Then open http://localhost:3000 in a browser.

## Checks

```sh
node tools/creator-rules.mjs   # character rules
node tools/dice-parity.mjs     # d20 animation parity
```
