/* ---- the Story front door: six beats, read top to bottom ----

   The static HTML is the whole story: every chart in its final state,
   every card's text written at build time by
   receipts/site/static_render.py. Charts sit in the normal flow of
   the page, beside their cards on a wide screen and above them on a
   phone; nothing is pinned and nothing changes as the reader scrolls.

   The script adds two things. Each chart gets one light reveal the
   first time it scrolls into view: it fades up and its bars grow from
   their baseline (style.css, html.reveal). Without JavaScript or with
   reduced motion there is no reveal and every chart is simply there. And the district finder under the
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
  return !storyReducedMotion() && typeof requestAnimationFrame !== 'undefined';
}

/* A chart is revealed once its top has come within the lower edge of
   the screen, and stays revealed: scrolling back never replays it. The
   test asks only where each chart's top is, so a chart the reader
   jumped past (a fast fling, an anchor link) is revealed too, never
   left hidden above the screen. Two signals run it, because engines
   differ in which they deliver for a fast scroll: every scroll frame,
   and an IntersectionObserver that fires as any chart touches the
   screen. */
function initReveal(){
  if(!canReveal()) return;
  let pending = Array.from(document.querySelectorAll('.beat-graphic'));
  if(!pending.length) return;
  document.documentElement.classList.add('reveal');
  let observer = null;
  let queued = false;
  const stop = ()=>{
    window.removeEventListener('scroll', queue);
    window.removeEventListener('resize', queue);
    if(observer) observer.disconnect();
  };
  const revealReached = ()=>{
    queued = false;
    const line = window.innerHeight * 0.85;
    pending = pending.filter(chart=>{
      if(chart.getBoundingClientRect().top >= line) return true;
      chart.classList.add('revealed');
      return false;
    });
    if(!pending.length) stop();
  };
  function queue(){
    if(queued) return;
    queued = true;
    requestAnimationFrame(revealReached);
  }
  window.addEventListener('scroll', queue, {passive: true});
  window.addEventListener('resize', queue);
  if(typeof IntersectionObserver !== 'undefined'){
    observer = new IntersectionObserver(queue, {threshold: 0});
    pending.forEach(chart=>observer.observe(chart));
  }
  queue();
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
