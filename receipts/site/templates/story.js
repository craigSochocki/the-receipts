/* ---- the Story front door: six beats, read top to bottom ----

   The static HTML is the whole story: every chart in its final state,
   every card's text written at build time by
   receipts/site/static_render.py. Charts sit in the normal flow of
   the page, beside their cards on a wide screen and above them on a
   phone; nothing is pinned and nothing changes as the reader scrolls.

   The script adds two things. Each chart gets one light reveal the
   first time it scrolls into view: it fades up and its bars grow from
   their baseline (style.css, html.reveal). Without JavaScript, with
   reduced motion, or without IntersectionObserver there is no reveal
   and every chart is simply there. And the district finder under the
   map reads the embedded #story-data payload. */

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

/* ---- one reveal per chart ---- */

function storyReducedMotion(){
  return typeof window !== 'undefined' && window.matchMedia
    && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function canReveal(){
  return !storyReducedMotion() && typeof IntersectionObserver !== 'undefined';
}

/* A chart is revealed once, when a fifth of it is in view, and stays
   revealed: scrolling back never replays it. */
function initReveal(){
  if(!canReveal()) return;
  const charts = document.querySelectorAll('.beat-graphic');
  if(!charts.length) return;
  document.documentElement.classList.add('reveal');
  const observer = new IntersectionObserver(entries=>{
    entries.forEach(entry=>{
      if(!entry.isIntersecting) return;
      entry.target.classList.add('revealed');
      observer.unobserve(entry.target);
    });
  }, {threshold: 0.2});
  charts.forEach(chart=>observer.observe(chart));
}

/* ---- find your district ---- */

const TIER_LABELS = {dirty: 'Dirty', below_threshold: 'Below threshold', clean: 'Clean', unjudged: 'Not judged'};

function districtResult(district){
  const label = TIER_LABELS[district.tier === null ? 'unjudged' : district.tier] || 'Not judged';
  const flagged = district.flagged ? ' · flagged' : '';
  return '<b>' + esc(district.key) + '</b> — ' + esc(district.name) + ' · ' + label
    + flagged + '. <a href="explore/?member=' + encodeURIComponent(district.member_key)
    + '">See them in Explore →</a>';
}

function initFindDistrict(data){
  if(!data || !data.map) return;
  const districts = data.map.districts;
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

function initStory(){
  initReveal();
  initFindDistrict(loadStoryData());
}

if(typeof document !== 'undefined' && document.readyState === 'loading'){
  document.addEventListener('DOMContentLoaded', initStory);
}else{
  initStory();
}
