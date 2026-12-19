// Checks that the d20 animation in index.html still matches dice-demo/index.html.
// Usage: bun tools/dice-parity.mjs   (or: node tools/dice-parity.mjs)
// Exit codes: 0 = match, 1 = animation difference, 2 = file or block missing.

import { readFile } from 'node:fs/promises';

const GAME = new URL('../index.html', import.meta.url);
const DEMO = new URL('../dice-demo/index.html', import.meta.url);

const ANIM_RULES = [
  '.die.is-rolling',
  '.die-shadow.is-rolling',
  '.die.is-landed',
  '.die.is-landed .die-number',
  '.tray.is-crit20 .ring',
  '.tray.is-crit1 .ring',
  '.tray.is-crit20 .spark',
  '.tray.is-crit1 .spark',
  '.die.is-crit20 .glow',
];

// Only these declarations describe the animation. Colours and other properties are cosmetic.
const ANIM_PROPS = new Set([
  'animation',
  'animation-name',
  'animation-duration',
  'animation-timing-function',
  'animation-fill-mode',
]);

class MissingError extends Error {}

function getCss(html, label) {
  const m = html.match(/<style[^>]*>([\s\S]*?)<\/style>/i);
  if (!m) throw new MissingError(`${label}: no <style> block found`);
  return m[1].replace(/\/\*[\s\S]*?\*\//g, '');
}

function squash(s) {
  return s.replace(/\s+/g, '');
}

function parseKeyframeBody(body) {
  const frames = {};
  let i = 0;
  while (i < body.length) {
    const open = body.indexOf('{', i);
    if (open === -1) break;
    let depth = 0;
    let j = open;
    for (; j < body.length; j++) {
      if (body[j] === '{') depth++;
      else if (body[j] === '}') {
        depth--;
        if (depth === 0) break;
      }
    }
    const sel = body.slice(i, open).trim().replace(/\s+/g, ' ');
    const decls = body.slice(open + 1, j);
    frames[sel] = squash(decls);
    i = j + 1;
  }
  return frames;
}

function parseCss(css) {
  const keyframes = new Map();
  const rules = [];
  let i = 0;
  while (i < css.length) {
    const open = css.indexOf('{', i);
    if (open === -1) break;
    const prelude = css.slice(i, open).trim();
    let depth = 0;
    let j = open;
    for (; j < css.length; j++) {
      if (css[j] === '{') depth++;
      else if (css[j] === '}') {
        depth--;
        if (depth === 0) break;
      }
    }
    if (depth !== 0) throw new MissingError('unbalanced braces in <style>');
    const body = css.slice(open + 1, j);
    if (/^@keyframes\s/.test(prelude)) {
      const name = prelude.replace(/^@keyframes\s+/, '').trim();
      keyframes.set(name, parseKeyframeBody(body));
    } else if (prelude.startsWith('@media')) {
      const inner = parseCss(body);
      for (const [k, v] of inner.keyframes) keyframes.set(k, v);
      rules.push(...inner.rules);
    } else if (!prelude.startsWith('@')) {
      const selectors = prelude.split(',').map((s) => s.trim().replace(/\s+/g, ' '));
      rules.push({ selectors, body });
    }
    i = j + 1;
  }
  return { keyframes, rules };
}

function animationDecls(rules, selector) {
  const decls = {};
  const raw = {};
  let found = false;
  for (const rule of rules) {
    if (!rule.selectors.includes(selector)) continue;
    found = true;
    for (const part of rule.body.split(';')) {
      const idx = part.indexOf(':');
      if (idx === -1) continue;
      const prop = part.slice(0, idx).trim().toLowerCase();
      if (!ANIM_PROPS.has(prop)) continue;
      decls[prop] = squash(part.slice(idx + 1));
      raw[prop] = part.slice(idx + 1).trim().replace(/\s+/g, ' ');
    }
  }
  return { found, decls, raw };
}

function load(label, html) {
  const { keyframes, rules } = parseCss(getCss(html, label));
  return { label, keyframes, rules };
}

async function main() {
  let gameHtml;
  let demoHtml;
  try {
    [gameHtml, demoHtml] = await Promise.all([readFile(GAME, 'utf8'), readFile(DEMO, 'utf8')]);
  } catch (err) {
    console.error(`error: cannot read file: ${err.message}`);
    return 2;
  }

  let game;
  let demo;
  try {
    game = load('index.html', gameHtml);
    demo = load('dice-demo/index.html', demoHtml);
  } catch (err) {
    if (err instanceof MissingError) {
      console.error(`error: ${err.message}`);
      return 2;
    }
    throw err;
  }

  console.log('d20 parity: index.html vs dice-demo/index.html');
  console.log(`keyframes found: index.html ${game.keyframes.size}, dice-demo/index.html ${demo.keyframes.size}`);

  let failed = false;
  const missing = [];

  const names = [...new Set([...demo.keyframes.keys(), ...game.keyframes.keys()])];
  for (const name of names) {
    if (!game.keyframes.has(name)) {
      missing.push(`@keyframes ${name} missing in index.html`);
      continue;
    }
    if (!demo.keyframes.has(name)) {
      missing.push(`@keyframes ${name} missing in dice-demo/index.html`);
      continue;
    }
    const a = game.keyframes.get(name);
    const b = demo.keyframes.get(name);
    const keys = [...new Set([...Object.keys(a), ...Object.keys(b)])];
    const diffs = [];
    for (const k of keys) {
      if (!(k in a)) diffs.push(`  step ${k}: missing in index.html`);
      else if (!(k in b)) diffs.push(`  step ${k}: missing in dice-demo/index.html`);
      else if (a[k] !== b[k]) diffs.push(`  step ${k}:\n    index.html:          ${a[k]}\n    dice-demo/index.html: ${b[k]}`);
    }
    if (diffs.length) {
      failed = true;
      console.log(`  DIFF @keyframes ${name}`);
      for (const d of diffs) console.log(d);
    } else {
      console.log(`  ok   @keyframes ${name}`);
    }
  }

  console.log('animation rules:');
  for (const sel of ANIM_RULES) {
    const g = animationDecls(game.rules, sel);
    const d = animationDecls(demo.rules, sel);
    if (!g.found) missing.push(`rule "${sel}" missing in index.html`);
    if (!d.found) missing.push(`rule "${sel}" missing in dice-demo/index.html`);
    if (!g.found || !d.found) continue;
    const props = [...new Set([...Object.keys(g.decls), ...Object.keys(d.decls)])].sort();
    const diffs = [];
    for (const p of props) {
      if (g.decls[p] !== d.decls[p]) {
        diffs.push(`  ${p}:\n    index.html:          ${g.decls[p] ?? '(none)'}\n    dice-demo/index.html: ${d.decls[p] ?? '(none)'}`);
      }
    }
    if (diffs.length) {
      failed = true;
      console.log(`  DIFF ${sel}`);
      for (const x of diffs) console.log(x);
    } else {
      const shown = props.map((p) => `${p}: ${d.raw[p]}`).join('; ');
      console.log(`  ok   ${sel}  (${shown})`);
    }
  }

  if (missing.length) {
    console.error('\nerror: expected block missing:');
    for (const m of missing) console.error(`  - ${m}`);
    return 2;
  }

  console.log(failed ? '\nRESULT: animation differs (exit 1)' : '\nRESULT: animation matches (exit 0)');
  return failed ? 1 : 0;
}

process.exitCode = await main();
