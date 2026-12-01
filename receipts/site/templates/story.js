/* ---- the Story front door: six beats, one idea per screen ----

   The static HTML is the final frame: the waffle shows the party
   split with the flag overlay on, the stacked bars show all three
   sources, the map is fully coloured. The script only rewinds
   pictures to earlier steps as the reader scrolls, and refills the
   step texts from the embedded aggregates — the same aggregates the
   static render used (receipts/site/story_data.py). With no
   JavaScript or with reduced motion, the reader sees the final frame
   for every beat. On a narrow screen the scrub runs with the driven
   beats' charts pinned under the top bar while their steps scroll
   beneath them, so a sweep completes in view there too.

   Step order is the story order: the party split comes first, the
   flagged overlay goes on after it, and no dot ever moves — steps
   only recolour. Transitions are transform/opacity only, except the
   waffle dots themselves, which change background-color (a paint-only
   change, no layout); the wireframe demo does the same.

   Steps are idempotent: arriving at a step from above or below gives
   the same picture. Step heights are set in px from innerHeight, not
   vh, and the step is re-derived after a scroll jump settles, so
   jumping back to the top lands on the same step again. */

const STORY_STEPS = ['waffle_all', 'waffle_party', 'waffle_flag', 'ranked', 'stacked_aipac', 'stacked_corp', 'stacked_individual', 'rest', 'member', 'member_trend', 'member_zoom', 'map', 'targets'];

/* ---- the old story's pure helpers, kept verbatim ----

   mirrors.test.mjs tests partyLabelPlan / partyGroups / stepAtScroll
   / storyStatus against fixture people, so their behaviour must not
   change. They read tracker.js globals (party, tierOf, num) in the
   test harness; nothing on the Story page calls them. */

const STORY_W = 600, STORY_H = 400, DOT_R = 6, DOT_GAP = 15;
const STATUS_ORDER = {dirty:0, below_threshold:1, clean:2, unjudged:3};
const STATUS_KEYS = ['dirty', 'below_threshold', 'clean', 'unjudged'];
const STATUS_LABELS = {dirty:'Dirty', below_threshold:'Below threshold', clean:'Clean', unjudged:'Not judged'};

function storyStatus(p){ return tierOf(p) || 'unjudged'; }
function byStatus(a, b){
  return STATUS_ORDER[storyStatus(a)]-STATUS_ORDER[storyStatus(b)] || num(b.cy_dirty)-num(a.cy_dirty);
}
function partyGroups(people){
  const name = p=>({Democrat:'Democrats', Republican:'Republicans'})[party(p)] || 'Others';
  return ['Democrats', 'Republicans', 'Others']
    .map(label=>({label, people: people.filter(p=>name(p)===label)}))
    .filter(g=>g.people.length);
}
const PARTY_MARGIN_LEFT = 80, PARTY_MARGIN_RIGHT = 20;
function partyLabelPlan(groups){
  const innerWidth = STORY_W - PARTY_MARGIN_LEFT - PARTY_MARGIN_RIGHT;
  const maxTotal = Math.max(1, ...groups.map(g=>g.people.length));
  const domainMax = maxTotal + 60;
  const pxPerMember = innerWidth / domainMax;
  const inside = [], outside = [];
  groups.forEach(g=>{
    const total = g.people.length, notes = [];
    STATUS_KEYS.forEach(st=>{
      const n = g.people.filter(p=>storyStatus(p)===st).length;
      if(n <= 0) return;
      if(n * pxPerMember >= String(n).length * 6 + 4) inside.push({party: g.label, status: st, n});
      else notes.push(n + ' ' + STATUS_LABELS[st].toLowerCase());
    });
    if(!notes.length) return;
    const text = notes.join(', ');
    let startPx = PARTY_MARGIN_LEFT + total * pxPerMember + 6;
    if(startPx + text.length * 5.5 > STORY_W - 4) startPx = STORY_W - 4 - text.length * 5.5;
    outside.push({party: g.label, text, x: (startPx - PARTY_MARGIN_LEFT) / pxPerMember});
  });
  return {inside, outside, domainMax};
}

/* The step whose card holds the viewport middle, from the step tops:
   the last step at or above the middle, else the first step. */
function stepAtScroll(tops, mid){
  let current = STORY_STEPS[0];
  tops.forEach(t=>{ if(t.top <= mid) current = t.step; });
  return current;
}
function storyStepFromScroll(){
  if(typeof window === 'undefined' || !window.innerHeight) return storyStep;
  const mid = window.innerHeight * 0.5;
  const tops = [];
  document.querySelectorAll('.scrolly-step').forEach(el=>{
    const step = el.getAttribute('data-step');
    const r = step && el.getBoundingClientRect ? el.getBoundingClientRect() : null;
    if(r) tops.push({step, top: r.top});
  });
  return stepAtScroll(tops, mid);
}

/* ---- scroll progress: the scrub's pure geometry ----

   Progress is a pure function of scroll position, so scrolling up
   reverses it exactly and a jump lands on the same values a slow
   scroll would: stepAtScroll stays the authority at step boundaries,
   and these functions only say how far between two boundaries the
   reader is. (Scrollama's onStepProgress is IntersectionObserver
   callbacks — asynchronous, and it can skip values on a jump — so
   the scrub derives progress from geometry instead.) */

function clamp01(v){
  return v < 0 ? 0 : v > 1 ? 1 : v;
}

/* The fraction of a step that has scrolled past the viewport middle:
   0 until the step's top reaches the middle, 1 once its bottom does.
   While a step is the current one (stepAtScroll), its progress runs
   the full 0 -> 1, and it is exactly 1 when the next step takes over. */
function stepProgress(top, height, mid){
  if(!(height > 0)) return top <= mid ? 1 : 0;
  return clamp01((mid - top) / height);
}

/* How many of `count` ordered items a progress fraction shows: the
   first floor(p * count), so 0 shows none and 1 shows all. */
function scrubShown(progress, count){
  if(!(count > 0)) return 0;
  return Math.floor(clamp01(progress) * count);
}

/* A reveal that completes by its step's halfway point. The step's
   card is top-aligned, so its narration sits at the viewport middle
   as the step activates and has left the middle band by the halfway
   point; the reveal completes by then, in sync with the words,
   instead of finishing only as the next step takes over. The stacked
   segments use it in both layouts; on mobile the waffle's party and
   flag sweeps use it too, because there the narration shares the
   chart's column, sliding up beneath the pinned chart as the step
   runs. The ends are untouched: 0 before the step, 1 from halfway. */
function segmentProgress(stepP){
  return clamp01(stepP * 2);
}
/* Scrollama (and the IO fallback below) fire per step crossing; an
   instant jump — Home, End, a scrollbar drag — can cross several steps
   at once and leave the chart on a stale step. After scrolling settles,
   re-derive the active step from the scroll position. */
let storyScrollTimer = null;
function initStoryScrollCheck(){
  if(typeof window === 'undefined' || typeof window.addEventListener !== 'function') return;
  window.addEventListener('scroll', ()=>{
    if(storyScrollTimer) clearTimeout(storyScrollTimer);
    storyScrollTimer = setTimeout(()=>{ setStoryStep(storyStepFromScroll()); }, 120);
  }, {passive: true});
}

/* ---- story data and text ----

   The page embeds the aggregates from receipts/site/story_data.py as
   #story-data JSON. The static HTML already carries the same text;
   renderStory() refills the step cards from the payload so a stale
   build cannot show stale figures. storyStepText mirrors Python
   story_texts in receipts/site/static_render.py. */

let STORY_DATA = null;
let storyStep = 'waffle_all';

function loadStoryData(){
  try{
    const el = document.getElementById('story-data');
    const text = el && el.textContent;
    if(!text) return null;
    const data = JSON.parse(text);
    return data && data.meta ? data : null;
  }catch(e){ return null; }
}

function esc(s){
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

/* Mirror of Python round_money in static_render.py. */
function roundMoney(v){
  if(v === null || v === undefined) return '—';
  if(typeof v !== 'number' || !isFinite(v)) return String(v);
  const neg = v < 0, size = Math.abs(v);
  let text;
  if(size >= 1e9) text = '$' + (size / 1e9).toFixed(1).replace(/\.0$/, '') + 'B';
  else if(size >= 1e6) text = '$' + (size / 1e6).toFixed(1).replace(/\.0$/, '') + 'M';
  else if(size >= 1e3) text = '$' + Math.round(size / 1e3) + 'K';
  else text = '$' + Math.round(size).toLocaleString('en-US');
  return (neg ? '−' : '') + text;
}

function partyCountsText(counts){
  const parts = [];
  if(counts.dem) parts.push(counts.dem + ' Democrats');
  if(counts.rep) parts.push(counts.rep + ' Republicans');
  if(counts.ind) parts.push(counts.ind + ' independents');
  if(counts.other) parts.push(counts.other + ' others');
  return parts.join(', ');
}

/* The step text for one step, from the aggregates. Returns null when
   the payload cannot supply the text (the static card stays). */
function storyStepText(stepId, data){
  if(!data) return null;
  const meta = data.meta, house = data.waffle.house, senate = data.waffle.senate;
  const member = data.member, zoom = member.zoom, stacked = data.stacked;
  const short = data.preset && data.preset.balanced_short ? data.preset.balanced_short : null;
  if(stepId === 'waffle_all'){
    return 'These are the <b>' + meta.incoming_total + '</b> seats of the incoming '
      + '120th Congress — <b>' + house.seats + '</b> in the House, <b>' + senate.seats
      + '</b> in the Senate. Each dot is one seat.';
  }
  if(stepId === 'waffle_party'){
    return 'First, the party split — Democrats in one block, Republicans in one block, '
      + 'in each chamber. House: <b>' + partyCountsText(house.counts) + '</b>. '
      + 'Senate: <b>' + partyCountsText(senate.counts) + '</b>.';
  }
  if(stepId === 'waffle_flag'){
    if(!short) return null;
    return 'Now who the rules flag — any AIPAC direct dollar or UDP benefit dollar '
      + 'since their last election. House: <b>' + house.counts.flagged + ' of '
      + house.seats + '</b> seats. Senate: <b>' + senate.counts.flagged + ' of '
      + senate.seats + '</b>. The flagged seats sit in the middle, between '
      + 'the clean Democrats on the left and the clean Republicans on the '
      + 'right; each turns black, with a small dot of its party\'s colour '
      + 'in the centre. Under the Balanced '
      + 'tolerance (' + esc(short) + '), '
      + '<b>' + data.counts.balanced_dirty + '</b> of the incoming '
      + meta.incoming_total + ' count as dirty. '
      + 'These flagged counts are seats, not members: a seat whose race is '
      + 'still uncalled counts here, with the person named for it, so the '
      + 'totals can differ from the member counts in Explore. '
      + '<a href="methodology/">How we flagged members</a>.';
  }
  if(stepId === 'ranked'){
    return 'Who takes the most — in each chamber. House: '
      + '<b>' + esc(data.ranked.house[0].name) + '</b>, '
      + '<b>' + data.ranked.house[0].rounded + '</b>. Senate: '
      + '<b>' + esc(data.ranked.senate[0].name) + '</b>, '
      + '<b>' + data.ranked.senate[0].rounded + '</b>. '
      + 'Dirty money since their last election, ranked within each chamber.';
  }
  if(stepId === 'stacked_aipac'){
    return 'Where the money comes from. Start with the AIPAC PAC: '
      + '<b>' + roundMoney(stacked.house.aipac) + '</b> to House campaigns since '
      + 'their last election, <b>' + roundMoney(stacked.senate.aipac) + '</b> to '
      + 'Senate campaigns — direct contributions, earmarked checks included.';
  }
  if(stepId === 'stacked_corp'){
    return 'Add corporate PACs: '
      + '<b>' + roundMoney(stacked.house.corp) + '</b> in the House, '
      + '<b>' + roundMoney(stacked.senate.corp) + '</b> in the Senate. Together '
      + 'with AIPAC, that is '
      + '<b>' + roundMoney(stacked.house.aipac + stacked.house.corp) + '</b> '
      + 'House and <b>' + roundMoney(stacked.senate.aipac + stacked.senate.corp) + '</b> '
      + 'Senate from PACs.';
  }
  if(stepId === 'stacked_individual'){
    return 'And individuals — the rest, and most of it: '
      + '<b>' + roundMoney(stacked.house.individual) + '</b> House, '
      + '<b>' + roundMoney(stacked.senate.individual) + '</b> Senate. Individual '
      + 'contributions are not dirty money. Total accepted since their last '
      + 'election: <b>' + roundMoney(stacked.house.total) + '</b> House, '
      + '<b>' + roundMoney(stacked.senate.total) + '</b> Senate.';
  }
  if(stepId === 'rest'){
    return 'The money is real. The question is what it buys.';
  }
  if(stepId === 'member'){
    const lastCycle = member.trend[member.trend.length - 1].cycle;
    return '<b>' + esc(member.name) + '</b> took '
      + '<b>' + member.split.rounded.dirty + '</b> in dirty money in '
      + lastCycle + ' — the most of anyone in the dataset — '
      + 'almost all of it UDP benefit: '
      + '<b>' + member.split.rounded.udp_benefit + '</b> spent on the '
      + lastCycle + ' Senate race, against '
      + '<b>' + member.split.rounded.individual + '</b> raised '
      + 'from individuals.'
      + (member.returning ? '' : ' She is not returning to Congress.');
  }
  if(stepId === 'member_trend'){
    return 'It was not always like this. Dirty money by election: '
      + member.trend.map(t=>'<b>' + t.rounded + '</b> in ' + t.cycle).join(', ')
      + ', the ' + member.race_chamber + ' race.';
  }
  if(stepId === 'member_zoom'){
    const ratio = Math.trunc(zoom.member_dirty / zoom.top[0].dirty);
    const lastName = member.name.split(' ').pop();
    return 'Zoom back out to the ' + member.race_chamber + '. The incoming member who took '
      + 'the most dirty money, <b>' + esc(zoom.top[0].name) + '</b>, took '
      + '<b>' + zoom.top[0].rounded + '</b> — ' + esc(lastName) + ' took more than '
      + '<b>' + ratio + ' times</b> that. The ' + member.race_chamber + ' median is '
      + '<b>' + roundMoney(zoom.median) + '</b>.';
  }
  if(stepId === 'map'){
    const tiers = {dirty: 0, below_threshold: 0, clean: 0, unjudged: 0};
    data.map.districts.forEach(d=>{
      const key = d.tier === null ? 'unjudged' : d.tier;
      if(tiers[key] !== undefined) tiers[key] += 1;
    });
    return 'Geography. Each district is coloured by its member’s verdict — '
      + '<b>' + tiers.dirty + '</b> dirty, <b>' + tiers.below_threshold + '</b> below '
      + 'threshold, <b>' + tiers.clean + '</b> clean, '
      + '<b>' + tiers.unjudged + '</b> not judged under the Balanced rule — never '
      + 'by raw dollars. Find your district below, and see your member’s money.';
  }
  if(stepId === 'targets'){
    const top = data.targets[0];
    return 'What\'s next: <b>' + data.targets_total + '</b> incoming members whose seat is on the '
      + 'ballot in ' + meta.next_cycle + ' and who took dirty money. The top '
      + 'eight are listed — <b>' + esc(top.name) + '</b> first, '
      + 'at <b>' + top.rounded + '</b>.';
  }
  return null;
}

/* ---- graphic states ----

   Each step maps to the state of the graphics it drives. */

const STEP_STATES = {
  waffle_all: {waffle: 0},
  waffle_party: {waffle: 1},
  waffle_flag: {waffle: 2},
  ranked: {},
  stacked_aipac: {stacked: 1},
  stacked_corp: {stacked: 2},
  stacked_individual: {stacked: 3},
  rest: {},
  member: {member: 'member'},
  member_trend: {member: 'member_trend'},
  member_zoom: {member: 'member_zoom'},
  map: {},
  targets: {},
};

const STEP_BEATS = {
  waffle_all: [1, 'Each chamber, separately'],
  waffle_party: [1, 'Each chamber, separately'],
  waffle_flag: [1, 'Each chamber, separately'],
  ranked: [2, 'Who takes the most'],
  stacked_aipac: [3, 'Where the money comes from'],
  stacked_corp: [3, 'Where the money comes from'],
  stacked_individual: [3, 'Where the money comes from'],
  rest: [null, 'A pause'],
  member: [4, 'One member, then the whole'],
  member_trend: [4, 'One member, then the whole'],
  member_zoom: [4, 'One member, then the whole'],
  map: [5, 'Geography'],
  targets: [6, 'What’s next — 2028'],
};

const WAFFLE_TITLES = [
  ['Every dot is a seat — House above, Senate below.',
   'Two separate pictures, never one combined field: 435 House seats in the top panel, 100 Senate seats in the bottom panel. Nothing highlighted yet.'],
  ['Party, grouped — Democrats on the left, Republicans on the right.',
   'Nothing moves: each seat already sits in its fixed place — clean Democrats far left, clean Republicans far right, and the seats the rules flag in the middle. This split is the base picture; everything after it is drawn on top.'],
  ['Now the overlay: who the rules flag, on top of the party split.',
   'Nothing moves. Unflagged members keep their usual blue or red; the flagged members — the seats in the middle — turn black, each keeping a small dot of its own party’s colour in the centre, so the seat reads as flagged and its party still shows.'],
];

/* Beat 4's views fade through each other instead of popping: the
   current view fades out, the state flips, the new view fades in.
   (The views are 220 / 254 / 437px tall, so a stacked crossfade
   would pin the tallest view's height — and its dead space — into
   the sticky graphic for the other two states.) A generation
   counter keeps a fast scroll honest: only the last state's swap
   runs. Without fades (the first frames) the state flips directly,
   as before. */
let memberFadeGen = 0;
function setMemberState(graphic, state){
  const current = graphic.getAttribute('data-state');
  if(current === state){
    memberFadeGen++;
    graphic.querySelectorAll('.member-view.fading').forEach(v=>v.classList.remove('fading'));
    return;
  }
  const root = document.documentElement;
  const fades = root && root.classList && root.classList.contains('fades-on');
  const oldView = current ? graphic.querySelector('.member-view[data-view="' + current + '"]') : null;
  if(!fades || !oldView || typeof setTimeout !== 'function'){
    graphic.setAttribute('data-state', state);
    return;
  }
  const gen = ++memberFadeGen;
  oldView.classList.add('fading');
  setTimeout(()=>{
    if(gen !== memberFadeGen) return;
    graphic.setAttribute('data-state', state);
    oldView.classList.remove('fading');
    const newView = graphic.querySelector('.member-view[data-view="' + state + '"]');
    if(newView){
      newView.classList.add('fading');
      void newView.offsetHeight;
      newView.classList.remove('fading');
    }
  }, 200);
}

/* Set the picture for one step. Idempotent: the same step always
   produces the same picture, from above or below. */
function setStoryStep(step){
  if(STORY_STEPS.indexOf(step) === -1) return;
  storyStep = step;
  document.querySelectorAll('.scrolly-step').forEach(el=>{
    el.classList.toggle('active', el.getAttribute('data-step') === step);
  });
  document.querySelectorAll('.beat').forEach(el=>{
    const beat = Number(el.getAttribute('data-beat'));
    const steps = STORY_STEPS.filter(s=>STEP_BEATS[s][0] === beat);
    el.classList.toggle('active', steps.indexOf(step) !== -1);
  });
  const states = STEP_STATES[step] || {};
  const waffleGraphic = document.getElementById('waffle-graphic');
  if(waffleGraphic){
    const waffles = waffleGraphic.querySelector('.waffles');
    if(waffles && states.waffle !== undefined && !storyScrub) waffles.setAttribute('data-state', String(states.waffle));
    if(states.waffle !== undefined){
      const title = waffleGraphic.querySelector('#waffle-title');
      const sub = waffleGraphic.querySelector('#waffle-sub');
      if(title) title.textContent = WAFFLE_TITLES[states.waffle][0];
      if(sub) sub.textContent = WAFFLE_TITLES[states.waffle][1];
    }
  }
  if(states.stacked !== undefined && !storyScrub){
    document.querySelectorAll('.stacked').forEach(el=>{
      el.setAttribute('data-state', String(states.stacked));
    });
  }
  const memberGraphic = document.querySelector('#beat-member .beat-graphic');
  if(memberGraphic && states.member) setMemberState(memberGraphic, states.member);
  const label = document.getElementById('progress-label');
  if(label){
    const beat = STEP_BEATS[step];
    label.textContent = beat[0] ? beat[0] + ' / 6 — ' + beat[1] : beat[1];
  }
  if(storyScrub) applyStoryProgress();
}

/* ---- the scrub driver ----

   While the reader scrolls, the waffle's party fill and flagged
   overlay and the stacked bars' segment reveals sweep with the
   scroll instead of flipping at the step: progress comes from the
   pure geometry above, applied from a
   requestAnimationFrame-throttled passive scroll listener. The
   driver owns the waffle's data-state while it runs — the base
   state is the last completed phase and per-dot classes carry the
   sweep — so setStoryStep skips its waffle write; the step titles
   stay step-driven. At progress 0 and 1 the picture is exactly the
   data-state 0 / 1 / 2 end states. */

let storyScrub = null;

function collectWafflePanels(){
  const panels = [];
  document.querySelectorAll('.waffle-grid').forEach(grid=>{
    const dots = Array.from(grid.children);
    panels.push({
      party: dots.filter(d=>!d.classList.contains('open')),
      flagged: dots.filter(d=>d.classList.contains('flagged')),
      partyShown: -1,
      flagShown: -1,
    });
  });
  return panels;
}

/* The stacked bars' segments, grouped by the step that reveals them
   — the same phases the data-state rules use: AIPAC first (both
   spellings: the sources bars and the member split), then corporate
   PACs, then the rest. */
const SEG_PHASES = [
  ['aipac', ['seg-aipac', 'seg-aipac_direct'], 'stacked_aipac'],
  ['corp', ['seg-corp'], 'stacked_corp'],
  ['rest', ['seg-individual', 'seg-udp_benefit'], 'stacked_individual'],
];

/* The theme colour behind each segment class (style.css), so the
   ghost follows the light and dark palettes. */
const SEG_COLOR_VARS = {
  'seg-aipac': '--dem-full', 'seg-aipac_direct': '--dem-full',
  'seg-corp': '--rep-full', 'seg-individual': '--grey-dot', 'seg-udp_benefit': '--accent',
};
const GHOST_STRENGTH = 25;

/* A faint picture of a bar's final mix, drawn behind its segments
   while they scrub in, so a bar not yet revealed reads as the shape
   to come rather than an empty box. `segs` are [colour var, width %]
   in bar order. */
function ghostGradient(segs){
  let at = 0;
  const stops = [];
  segs.forEach(([colorVar, width])=>{
    const end = Math.min(100, at + width);
    const color = 'color-mix(in srgb, var(' + colorVar + ') ' + GHOST_STRENGTH + '%, transparent)';
    stops.push(color + ' ' + at + '% ' + end + '%');
    at = end;
  });
  return stops.length ? 'linear-gradient(to right, ' + stops.join(', ') + ')' : 'none';
}

function segColorVar(seg){
  const cls = Object.keys(SEG_COLOR_VARS).find(c=>seg.classList.contains(c));
  return cls ? SEG_COLOR_VARS[cls] : null;
}

function drawGhost(bar){
  const segs = [];
  bar.querySelectorAll('.seg').forEach(seg=>{
    const colorVar = segColorVar(seg);
    const width = parseFloat(seg.style.width);
    if(colorVar && width > 0) segs.push([colorVar, width]);
  });
  bar.style.backgroundImage = ghostGradient(segs);
}

function collectStackedBars(){
  const bars = [];
  document.querySelectorAll('.stacked').forEach(bar=>{
    bar.classList.add('scrubbing');
    drawGhost(bar);
    const phases = {aipac: [], corp: [], rest: []};
    bar.querySelectorAll('.seg').forEach(seg=>{
      for(const [phase, classes] of SEG_PHASES){
        if(classes.some(c=>seg.classList.contains(c))){ phases[phase].push(seg); break; }
      }
    });
    bars.push({phases, last: {aipac: -1, corp: -1, rest: -1}});
  });
  return bars;
}

/* Toggle a class on the dots between the old and new shown counts. */
function sweepDots(dots, shown, prev, cls){
  const from = prev < 0 ? 0 : prev;
  const lo = Math.min(from, shown), hi = Math.max(from, shown);
  for(let i = lo; i < hi; i++) dots[i].classList.toggle(cls, i < shown);
}

function storyProgressOf(id){
  if(!storyScrub) return 0;
  const el = storyScrub.steps[id];
  if(!el || !el.getBoundingClientRect) return 0;
  const viewportH = typeof window !== 'undefined' && window.innerHeight ? window.innerHeight : 800;
  const r = el.getBoundingClientRect();
  return stepProgress(r.top, r.height, viewportH * 0.5);
}

function applyStoryProgress(){
  if(!storyScrub) return;
  /* On mobile the waffle sweeps run on the halfway remap (see
     segmentProgress); on desktop the card sits beside the chart for
     the step's whole transit, so the sweeps run its full length. */
  const partyRaw = storyProgressOf('waffle_party');
  const flagRaw = storyProgressOf('waffle_flag');
  const partyP = storyScrub.mobile ? segmentProgress(partyRaw) : partyRaw;
  const flagP = storyScrub.mobile ? segmentProgress(flagRaw) : flagRaw;
  const waffles = storyScrub.waffles;
  if(waffles){
    const base = flagP > 0 || partyP >= 1 ? '1' : '0';
    if(waffles.getAttribute('data-state') !== base) waffles.setAttribute('data-state', base);
    storyScrub.panels.forEach(panel=>{
      const shown = scrubShown(partyP, panel.party.length);
      if(shown !== panel.partyShown){
        sweepDots(panel.party, shown, panel.partyShown, 'p-fill');
        panel.partyShown = shown;
      }
      const flagged = scrubShown(flagP, panel.flagged.length);
      if(flagged !== panel.flagShown){
        sweepDots(panel.flagged, flagged, panel.flagShown, 'f-on');
        panel.flagShown = flagged;
      }
    });
  }
  const segP = {
    aipac: segmentProgress(storyProgressOf('stacked_aipac')),
    corp: segmentProgress(storyProgressOf('stacked_corp')),
    rest: segmentProgress(storyProgressOf('stacked_individual')),
  };
  storyScrub.bars.forEach(bar=>{
    SEG_PHASES.forEach(([phase])=>{
      const v = segP[phase];
      if(Math.abs(v - bar.last[phase]) < 0.002) return;
      bar.last[phase] = v;
      bar.phases[phase].forEach(seg=>{
        seg.style.transform = 'scaleX(' + v + ')';
        seg.style.opacity = String(v);
      });
    });
  });
}

let storyProgressQueued = false;
function queueStoryProgress(){
  if(storyProgressQueued || !storyScrub) return;
  storyProgressQueued = true;
  const done = ()=>{ storyProgressQueued = false; applyStoryProgress(); };
  if(typeof window !== 'undefined' && typeof window.requestAnimationFrame === 'function'){
    window.requestAnimationFrame(done);
  }else{
    done();
  }
}

function initStoryScrub(mobile){
  const steps = {};
  document.querySelectorAll('.scrolly-step').forEach(el=>{
    const id = el.getAttribute('data-step');
    if(id) steps[id] = el;
  });
  const waffleGraphic = document.getElementById('waffle-graphic');
  const waffles = waffleGraphic ? waffleGraphic.querySelector('.waffles') : null;
  if(waffles) waffles.classList.add('scrubbing');
  storyScrub = {mobile: !!mobile, steps, waffles, panels: collectWafflePanels(), bars: collectStackedBars()};
  if(typeof window !== 'undefined' && typeof window.addEventListener === 'function'){
    window.addEventListener('scroll', queueStoryProgress, {passive: true});
    window.addEventListener('resize', queueStoryProgress);
  }
  applyStoryProgress();
}

/* The pinned panels' measurements, taken from the live layout (web
   fonts change both numbers): the pin offset clears the top bar
   exactly, and Beat 4's panel is held at its tallest view's height
   so a view change cannot grow the panel mid-beat and shove the
   steps down. */
function measureMobilePins(){
  const root = document.documentElement;
  const topbar = document.querySelector('.topbar');
  if(topbar && root && root.style) root.style.setProperty('--pin-top', Math.round(topbar.offsetHeight) + 'px');
  const graphic = document.querySelector('#beat-member .beat-graphic');
  const pin = graphic ? graphic.querySelector('.beat-pin') : null;
  if(!graphic || !pin || !pin.style) return;
  pin.style.setProperty('--member-pin-min', '0px');
  const current = graphic.getAttribute('data-state') || 'member';
  let tallest = 0;
  ['member', 'member_trend', 'member_zoom'].forEach(state=>{
    graphic.setAttribute('data-state', state);
    tallest = Math.max(tallest, pin.offsetHeight);
  });
  graphic.setAttribute('data-state', current);
  if(tallest > 0) pin.style.setProperty('--member-pin-min', tallest + 'px');
  placeMobileCards();
}

/* Where a pinned beat's card rests while its step runs: just under
   the chart when it fits there, raised only as far as it must be to
   stay whole on screen, never above the top bar. A card taller than
   the screen below the top bar cannot rest anywhere: null, and it
   scrolls through instead. */
const CARD_GAP = 8, CARD_FOOT = 12;
function cardRestTop(pinTop, pinBottom, viewportH, cardH){
  if(cardH > viewportH - pinTop - CARD_FOOT) return null;
  return Math.max(pinTop, Math.min(pinBottom + CARD_GAP, viewportH - cardH - CARD_FOOT));
}

/* How far a resting card may hang past its step's end, so it holds
   its place until the step hands over at the viewport middle instead
   of being pushed off while its step is still the current one. */
function cardOverhang(restTop, cardH, viewportH){
  return Math.max(0, Math.round(restTop + cardH - viewportH * 0.5));
}

const PINNED_BEATS = [['beat-waffle', '.waffles'], ['beat-stacked', '.beat-pin'], ['beat-member', '.beat-pin']];

function placeMobileCards(){
  const topbar = document.querySelector('.topbar');
  const pinTop = topbar ? topbar.offsetHeight : 0;
  const viewportH = (typeof window !== 'undefined' && window.innerHeight) || 800;
  PINNED_BEATS.forEach(([beatId, pinSel])=>{
    const beat = document.getElementById(beatId);
    const pin = beat ? beat.querySelector(pinSel) : null;
    if(!pin) return;
    beat.querySelectorAll('.scrolly-step .card').forEach(card=>{
      const rest = cardRestTop(pinTop, pinTop + pin.offsetHeight, viewportH, card.offsetHeight);
      card.classList.toggle('resting', rest !== null);
      if(rest === null) return;
      card.style.setProperty('--card-top', Math.round(rest) + 'px');
      card.style.setProperty('--card-overhang', cardOverhang(rest, card.offsetHeight, viewportH) + 'px');
    });
  });
}

/* Scrollama is the step logic; plain IntersectionObserver is only
   the fallback when its script failed to load. Never both at once.
   On resize the step is re-derived from the scroll position, so a
   jump or a rotation lands on the same step a slow scroll would;
   onResize runs the caller's own re-measurement first. */
function initStepDriver(onResize){
  if(typeof scrollama !== 'undefined'){
    const scroller = scrollama();
    scroller.setup({step: '.scrolly-step', offset: 0.5});
    scroller.onStepEnter(resp=>{
      if(resp && resp.element) setStoryStep(resp.element.getAttribute('data-step'));
    });
    if(typeof window !== 'undefined' && typeof window.addEventListener === 'function'){
      window.addEventListener('resize', ()=>{
        try{ scroller.resize(); }catch(e){}
        setStepHeights();
        if(onResize) onResize();
        setStoryStep(storyStepFromScroll());
      });
    }
    return;
  }
  const io = new IntersectionObserver(entries=>{
    entries.forEach(en=>{
      if(en.isIntersecting) setStoryStep(en.target.getAttribute('data-step'));
    });
  }, {rootMargin: '-45% 0px -45% 0px'});
  document.querySelectorAll('.scrolly-step').forEach(s=>io.observe(s));
}

/* The narrow layout's takeover (html.mscrolly, style.css): the
   driven beats' charts pin under the top bar while their steps
   scroll beneath them, driven by the same step geometry as the
   desktop takeover — so on a phone a sweep completes while its
   chart is still on screen, instead of as the chart scrolls away. */
function initMobileScrolly(){
  document.documentElement.classList.add('mscrolly');
  measureMobilePins();
  setStoryStep('waffle_all');
  initStoryScrollCheck();
  initStoryScrub(true);
  enableStoryFades();
  afterFontsLoad(()=>{
    measureMobilePins();
    initStepDriver(measureMobilePins);
  });
}

/* Scrollama re-creates a step's ResizeObserver inside that observer's
   own callback whenever the step's height changes, which WebKit reports
   as a ResizeObserver loop error. The web fonts swapping in reflow the
   step cards, so the step driver starts only once they have loaded. */
function afterFontsLoad(run){
  if(typeof document !== 'undefined' && document.fonts && document.fonts.ready){
    document.fonts.ready.then(run);
  }else{
    run();
  }
}

/* Step heights in px from innerHeight, never vh. */
function setStepHeights(){
  const root = document.documentElement;
  if(!root || !root.style || typeof root.style.setProperty !== 'function') return;
  const h = (typeof window !== 'undefined' && window.innerHeight) || 800;
  root.style.setProperty('--step-min', Math.round(h * 0.9) + 'px');
}

function storyReducedMotion(){
  return typeof window !== 'undefined' && typeof window.matchMedia === 'function'
    && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/* Turn the beat and member fade transitions on only after the
   first frames have painted, so the opening step never animates. */
function enableStoryFades(){
  const root = typeof document !== 'undefined' ? document.documentElement : null;
  if(!root || !root.classList) return;
  const add = ()=>root.classList.add('fades-on');
  if(typeof window !== 'undefined' && typeof window.requestAnimationFrame === 'function'){
    window.requestAnimationFrame(()=>window.requestAnimationFrame(add));
  }else if(typeof setTimeout === 'function'){
    setTimeout(add, 50);
  }
}
function storyNarrow(){
  return typeof window !== 'undefined' && typeof window.matchMedia === 'function'
    && window.matchMedia('(max-width: 760px)').matches;
}
/* The scrollytelling runs only with motion, room, and an observer. */
function storyScrolly(){
  return !storyReducedMotion() && !storyNarrow() && typeof IntersectionObserver !== 'undefined';
}

/* No scrollytelling: show every beat in its final state. */
function applyFinalStates(){
  document.querySelectorAll('.waffles').forEach(el=>el.setAttribute('data-state', '2'));
  document.querySelectorAll('.stacked').forEach(el=>el.setAttribute('data-state', '3'));
  document.querySelectorAll('#beat-member .beat-graphic').forEach(el=>el.setAttribute('data-state', 'member_zoom'));
  document.querySelectorAll('.scrolly-step').forEach(el=>el.classList.add('active'));
  document.querySelectorAll('.beat').forEach(el=>el.classList.add('active'));
}

/* Refill the step cards from the embedded aggregates, and set the
   waffle heading to its final (static) state. */
function renderStory(){
  STORY_STEPS.forEach(step=>{
    const card = document.getElementById('step-' + step);
    const text = storyStepText(step, STORY_DATA);
    if(card && text) card.innerHTML = text;
  });
  const waffleGraphic = document.getElementById('waffle-graphic');
  if(waffleGraphic){
    const title = waffleGraphic.querySelector('#waffle-title');
    const sub = waffleGraphic.querySelector('#waffle-sub');
    if(title) title.textContent = WAFFLE_TITLES[2][0];
    if(sub) sub.textContent = WAFFLE_TITLES[2][1];
  }
}

const TIER_LABELS = {dirty: 'Dirty', below_threshold: 'Below threshold', clean: 'Clean', unjudged: 'Not judged'};

function districtResult(district){
  const label = TIER_LABELS[district.tier === null ? 'unjudged' : district.tier] || 'Not judged';
  const flagged = district.flagged ? ' · flagged' : '';
  return '<b>' + esc(district.key) + '</b> — ' + esc(district.name) + ' · ' + label
    + flagged + '. <a href="explore/?member=' + encodeURIComponent(district.member_key)
    + '">See them in Explore →</a>';
}

function initFindDistrict(){
  if(!STORY_DATA || !STORY_DATA.map) return;
  const districts = STORY_DATA.map.districts;
  const stateSel = document.getElementById('map-state');
  const distSel = document.getElementById('map-district');
  const result = document.getElementById('map-result');
  if(!stateSel || !distSel) return;
  const states = Array.from(new Set(districts.map(d=>d.key.split('-')[0]))).sort();
  states.forEach(s=>{
    const opt = document.createElement('option');
    opt.value = s;
    opt.textContent = s;
    stateSel.appendChild(opt);
  });
  const showDistrict = key=>{
    const d = districts.filter(x=>x.key === key)[0];
    if(!d) return;
    document.querySelectorAll('.district-map path[data-key]').forEach(p=>{
      p.classList.toggle('picked', p.getAttribute('data-key') === d.member_key);
    });
    if(result) result.innerHTML = districtResult(d);
  };
  const fillDistricts = state=>{
    distSel.innerHTML = '';
    districts
      .filter(d=>d.key.split('-')[0] === state)
      .sort((a, b)=>a.key < b.key ? -1 : 1)
      .forEach(d=>{
        const opt = document.createElement('option');
        opt.value = d.key;
        opt.textContent = d.key + ' — ' + d.name;
        distSel.appendChild(opt);
      });
    if(distSel.value) showDistrict(distSel.value);
  };
  stateSel.addEventListener('change', ()=>{ if(stateSel.value) fillDistricts(stateSel.value); });
  distSel.addEventListener('change', ()=>{ if(distSel.value) showDistrict(distSel.value); });
  const map = document.querySelector('.district-map');
  if(map){
    map.addEventListener('click', e=>{
      const path = e.target && e.target.closest ? e.target.closest('path[data-key]') : null;
      if(!path) return;
      const d = districts.filter(x=>x.member_key === path.getAttribute('data-key'))[0];
      if(!d) return;
      stateSel.value = d.key.split('-')[0];
      fillDistricts(stateSel.value);
      distSel.value = d.key;
      showDistrict(d.key);
    });
  }
  const form = document.getElementById('find-district');
  if(form) form.addEventListener('submit', e=>e.preventDefault());
}

/* The waffle order is fixed at build time (Craig, Nov 29): clean
   Democrats far left, then flagged Democrats, flagged Republicans,
   clean Republicans far right — the flagged groups meet in the
   middle — then every other seat; dots never move. This checks
   that ordering. */
function isWaffleOrdered(members){
  const rank = m=>{
    if(m.party === 'Democrats') return m.flagged ? 1 : 0;
    if(m.party === 'Republicans') return m.flagged ? 2 : 3;
    return 4;
  };
  let lastRank = -1;
  for(const m of members){
    const r = rank(m);
    if(r < lastRank) return false;
    lastRank = r;
  }
  return true;
}

function initStory(){
  try{
    if(document.documentElement && document.documentElement.classList){
      document.documentElement.classList.add('js');
    }
  }catch(e){}
  const data = loadStoryData();
  if(!data) return;
  STORY_DATA = data;
  setStepHeights();
  renderStory();
  initFindDistrict();
  if(storyReducedMotion()){
    applyFinalStates();
    return;
  }
  if(storyNarrow()){
    if(typeof IntersectionObserver === 'undefined'){
      applyFinalStates();
      return;
    }
    initMobileScrolly();
    return;
  }
  if(typeof IntersectionObserver === 'undefined'){
    applyFinalStates();
    return;
  }
  document.documentElement.classList.add('scrolly');
  setStoryStep('waffle_all');
  initStoryScrollCheck();
  initStoryScrub(false);
  enableStoryFades();
  afterFontsLoad(()=>initStepDriver());
}

if(typeof document !== 'undefined' && document.readyState === 'loading'){
  document.addEventListener('DOMContentLoaded', initStory);
}else{
  initStory();
}
