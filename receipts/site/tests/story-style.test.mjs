// Pin the Story's layout rules, so they survive a restyle:
//
// - Charts sit in the normal flow: nothing in a beat is sticky or
//   fixed, the wide layout puts the chart beside its cards, and a
//   phone stacks them in one column.
// - One light reveal per chart, and only when story.js turns it on
//   (html.reveal): without JS, with reduced motion, or in print, every
//   chart is simply there. story.js checks the reduced-motion query,
//   and a chart the reader jumped past is revealed, never left hidden.
// - Cards are always visible: no rule hides a story card.
// - The waffle: House and Senate are separate grids; a flagged seat is
//   black with a centre dot in its own party's colour; the amber accent
//   is never a data colour in the waffle.
// - Content clears a notch: safe-area insets pad the body and top bar.
//
// Run: node --test "receipts/site/tests/*.test.mjs"

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const CSS = readFileSync(path.resolve(here, '..', 'templates', 'style.css'), 'utf8');
const JS = readFileSync(path.resolve(here, '..', 'templates', 'story.js'), 'utf8');

function rule(selector) {
  const m = CSS.match(new RegExp(selector.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '\\{([^}]*)\\}'));
  assert.ok(m, 'missing rule: ' + selector);
  return m[1];
}

test('charts sit in the normal flow: no story rule pins anything', () => {
  for (const m of CSS.matchAll(/([^{}]+)\{([^}]*)\}/g)) {
    const [, selector, body] = m;
    if (/\.beat|\.story-step|\.waffle|\.stack|\.rank|\.member-view/.test(selector)) {
      assert.doesNotMatch(body, /position\s*:\s*(sticky|fixed)/, selector.trim());
    }
  }
  assert.doesNotMatch(CSS, /scrolly|scrubbing|beat-pin/);
});

test('the wide layout puts the chart beside its cards; a phone stacks them', () => {
  assert.match(rule('.beat-grid'), /grid-template-columns\s*:\s*1\.15fr \.85fr/);
  const phone = CSS.match(/@media \(max-width:760px\)\{([\s\S]*?)\n\}/);
  assert.ok(phone, 'missing phone media block');
  assert.match(phone[1], /\.beat-grid\{grid-template-columns:1fr\}/);
});

test('the reveal is opt-in: hiding is scoped under html.reveal, and print shows everything', () => {
  assert.match(rule('html.reveal .beat-graphic'), /opacity\s*:\s*0/);
  assert.match(rule('html.reveal .beat-graphic.revealed'), /opacity\s*:\s*1/);
  assert.doesNotMatch(rule('.beat-graphic'), /opacity/);
  const print = CSS.match(/@media print\{([\s\S]*?)\n\}/);
  assert.ok(print, 'missing print block');
  assert.match(print[1], /opacity:1; transform:none/);
});

test('reduced motion: story.js never turns the reveal on, and transitions die in CSS', () => {
  assert.match(JS, /prefers-reduced-motion: reduce/);
  assert.match(JS, /function canReveal\(\)\{\s*return !storyReducedMotion\(\)/);
  const m = CSS.match(/@media \(prefers-reduced-motion: reduce\)\{([\s\S]*?)\n\}/);
  assert.ok(m, 'missing reduced-motion media block');
  assert.match(m[1], /transition\s*:\s*none/);
});

test('a chart reveals once, never hides again, and a chart jumped past is revealed too', () => {
  assert.doesNotMatch(JS, /classList\.remove\('revealed'\)/);
  // The test is the chart's top against a line on screen, not a
  // visibility ratio, so a chart already above the screen qualifies.
  assert.match(JS, /getBoundingClientRect\(\)\.top >= line/);
});

test('story cards are always visible', () => {
  assert.doesNotMatch(rule('.story-step .card'), /opacity\s*:\s*0|display\s*:\s*none|visibility/);
  assert.doesNotMatch(CSS, /\.story-step[^{]*\{[^}]*(opacity\s*:\s*0|display\s*:\s*none)/);
});

test('waffle: House and Senate are separate grids', () => {
  assert.match(rule('.waffle-grid.house'), /grid-template-columns\s*:\s*repeat\(29,/);
  assert.match(rule('.waffle-grid.senate'), /grid-template-columns\s*:\s*repeat\(20,/);
});

test('waffle: a flagged seat is black with a party-coloured centre dot, never amber', () => {
  assert.match(rule('.waffle-grid i.d'), /background\s*:\s*var\(--dem-full\)/);
  assert.match(rule('.waffle-grid i.r'), /background\s*:\s*var\(--rep-full\)/);
  assert.match(rule('.waffle-grid i.flagged'), /background\s*:\s*var\(--flagged-seat\)/);
  assert.match(rule('.waffle-grid i.d.flagged::after'), /background\s*:\s*var\(--dem-full\)/);
  assert.match(rule('.waffle-grid i.r.flagged::after'), /background\s*:\s*var\(--rep-full\)/);
  assert.doesNotMatch(CSS, /data-state/);
  for (const m of CSS.matchAll(/\.waffle[^{]*\{[^}]*\}/g)) {
    assert.doesNotMatch(m[0], /--amber|#a35a00/);
  }
});

test('content clears a notch: safe-area insets pad the body sides and the sticky top bar', () => {
  const body = rule('\nbody');
  assert.match(body, /padding-left\s*:\s*env\(safe-area-inset-left/);
  assert.match(body, /padding-right\s*:\s*env\(safe-area-inset-right/);
  assert.match(rule('.topbar'), /padding-top\s*:\s*env\(safe-area-inset-top/);
});
