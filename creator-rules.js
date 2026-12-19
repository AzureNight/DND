/* Character creator rules for The Cinder Vault.
   Works as a browser global (window.CreatorRules) and as a Node module. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.CreatorRules = factory();
  }
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var ARRAY = [15, 13, 11];
  var PROFICIENCY = 2;

  var ABILITIES = [
    { id: 'str', name: 'Strength', short: 'STR' },
    { id: 'dex', name: 'Dexterity', short: 'DEX' },
    { id: 'int', name: 'Intelligence', short: 'INT' }
  ];

  var SKILLS = [
    { id: 'stealth', name: 'Stealth', ability: 'dex' },
    { id: 'athletics', name: 'Athletics', ability: 'str' },
    { id: 'arcana', name: 'Arcana', ability: 'int' },
    { id: 'attack', name: 'Attack', ability: 'str' }
  ];

  var SPECIES = [
    { id: 'human', name: 'Human' },
    { id: 'elf', name: 'Elf' },
    { id: 'dwarf', name: 'Dwarf' },
    { id: 'halfling', name: 'Halfling' }
  ];

  var CLASSES = [
    {
      id: 'fighter', name: 'Fighter', key: 'str', skills: ['athletics', 'attack'],
      blurb: 'A steady blade. Trained in Athletics and Attack.'
    },
    {
      id: 'rogue', name: 'Rogue', key: 'dex', skills: ['stealth', 'attack'],
      blurb: 'Quick and quiet. Trained in Stealth and Attack.'
    },
    {
      id: 'ranger', name: 'Ranger', key: 'dex', skills: ['stealth', 'athletics'],
      blurb: 'A hunter of the wild. Trained in Stealth and Athletics.'
    },
    {
      id: 'wizard', name: 'Wizard', key: 'int', skills: ['arcana', 'attack'],
      blurb: 'A student of old runes. Trained in Arcana and Attack.'
    }
  ];

  function abilityMod(score) {
    return Math.floor((score - 10) / 2);
  }

  function checkNeed(dc, mod) {
    return Math.max(1, Math.min(20, dc - mod));
  }

  function findClass(classId) {
    for (var i = 0; i < CLASSES.length; i++) {
      if (CLASSES[i].id === classId) return CLASSES[i];
    }
    throw new RangeError('unknown class: ' + classId);
  }

  function findAbility(abilityId) {
    for (var i = 0; i < ABILITIES.length; i++) {
      if (ABILITIES[i].id === abilityId) return ABILITIES[i];
    }
    throw new RangeError('unknown ability: ' + abilityId);
  }

  function hasValue(list, value) {
    for (var i = 0; i < list.length; i++) {
      if (list[i] === value) return true;
    }
    return false;
  }

  function suggestScores(classId) {
    var cls = findClass(classId);
    var scores = {};
    var next = 0;
    scores[cls.key] = ARRAY[next++];
    for (var i = 0; i < ABILITIES.length; i++) {
      var id = ABILITIES[i].id;
      if (id === cls.key) continue;
      scores[id] = ARRAY[next++];
    }
    return { str: scores.str, dex: scores.dex, int: scores.int };
  }

  function assignScore(scores, abilityId, value) {
    findAbility(abilityId);
    if (!hasValue(ARRAY, value)) {
      throw new RangeError('unknown score: ' + value);
    }
    var heldBy = null;
    for (var i = 0; i < ABILITIES.length; i++) {
      var id = ABILITIES[i].id;
      if (scores[id] === value) {
        heldBy = id;
        break;
      }
    }
    var out = { str: scores.str, dex: scores.dex, int: scores.int };
    if (heldBy !== null && heldBy !== abilityId) {
      out[heldBy] = scores[abilityId];
    }
    out[abilityId] = value;
    return out;
  }

  function sanitizeName(raw) {
    if (raw === null || raw === undefined) return 'Adventurer';
    var text = String(raw).replace(/\s+/g, ' ').trim();
    if (text.length > 24) text = text.slice(0, 24).replace(/\s+$/, '');
    return text === '' ? 'Adventurer' : text;
  }

  function defaultCharacter() {
    return {
      name: 'Adventurer',
      species: 'human',
      classId: 'fighter',
      scores: suggestScores('fighter')
    };
  }

  function skillMods(character) {
    var cls = findClass(character.classId);
    var scores = character.scores || {};
    var mods = {};
    for (var i = 0; i < SKILLS.length; i++) {
      var skill = SKILLS[i];
      var mod = abilityMod(scores[skill.ability]);
      if (hasValue(cls.skills, skill.id)) mod += PROFICIENCY;
      mods[skill.id] = mod;
    }
    return mods;
  }

  return {
    ARRAY: ARRAY,
    PROFICIENCY: PROFICIENCY,
    ABILITIES: ABILITIES,
    SKILLS: SKILLS,
    SPECIES: SPECIES,
    CLASSES: CLASSES,
    abilityMod: abilityMod,
    checkNeed: checkNeed,
    suggestScores: suggestScores,
    assignScore: assignScore,
    sanitizeName: sanitizeName,
    defaultCharacter: defaultCharacter,
    skillMods: skillMods
  };
}));
