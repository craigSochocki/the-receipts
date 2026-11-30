"""The pages run: their scripts parse, they serve, the smoke test passes, the build repeats."""

import re
import subprocess
import tempfile
import threading
import time
import urllib.request
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from receipts.common.log import log
from receipts.common.settings import settings
from receipts.site.build_site import main as build_main

# Plain <script> blocks per page (the vendored libraries and the page's
# own script, inlined by the build; JSON payloads carry attributes and
# are not counted), and a marker proving the right script is embedded.
EXPECTED_SCRIPTS = {'story': 4, 'explore': 1, 'methodology': 0}
SCRIPT_MARKERS = {'story': 'const STORY_STEPS', 'explore': 'const PAGE_SIZES'}

ROUTES = {'story': '/', 'explore': '/explore/', 'methodology': '/methodology/'}
NEEDLES = {
    'story': ['The Receipts', 'id="story-data"', 'Find your member', 'Data as of'],
    'explore': [
        'The Receipts',
        'id="receipts-data"',
        'id="explore-table"',
        'Find your member of Congress',
    ],
    'methodology': ['The Receipts', 'How we flagged members', 'Next FEC update', 'Data as of'],
}


def javascript_parses(audit, site):
    """JS syntax"""
    for page in site.pages():
        scripts = re.findall(r'<script>(.*?)</script>', page.html, re.DOTALL)
        audit.check(
            f'every app script is embedded ({page.kind})',
            len(scripts) == EXPECTED_SCRIPTS[page.kind],
            f'got {len(scripts)}, want {EXPECTED_SCRIPTS[page.kind]}',
        )
        marker = SCRIPT_MARKERS.get(page.kind)
        if marker:
            audit.check(
                f'the embedded script is the page script ({page.kind})',
                any(marker in src for src in scripts),
            )
        node_ok = True
        for i, src in enumerate(scripts):
            with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as f:
                f.write(src)
                tmp = f.name
            r = subprocess.run(['node', '--check', tmp], capture_output=True, text=True)
            if r.returncode != 0:
                node_ok = False
                log.info(f'  node --check {page.kind} script {i} failed:\n{r.stderr[:2000]}')
            Path(tmp).unlink(missing_ok=True)
        audit.check(f'page JavaScript parses (node --check) ({page.kind})', node_ok)


def served_page(audit, site):
    """serve docs/ locally"""
    handler = partial(SimpleHTTPRequestHandler, directory=str(settings().paths.site))
    srv = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    time.sleep(0.3)
    try:
        for page in site.pages():
            with urllib.request.urlopen(
                f'http://127.0.0.1:{port}{ROUTES[page.kind]}', timeout=10
            ) as resp:
                body = resp.read().decode('utf-8')
                status = resp.status
            audit.check(f'local serve returns 200 ({page.kind})', status == 200, f'got {status}')
            for needle in NEEDLES[page.kind]:
                audit.check(f'served page contains {needle!r} ({page.kind})', needle in body)
            audit.check(
                f'served page size matches file ({page.kind})',
                len(body.encode('utf-8')) == page.path.stat().st_size,
            )
    except Exception as e:  # noqa: BLE001 - report as a failed check
        audit.check(f'local serve works ({e})', False)
    finally:
        srv.shutdown()


def run_smoke_test(explore_path, story_path, expected):
    """Run smoke_test.js in headless Chromium; the counts it saw, or an error at the first failure."""
    from playwright.sync_api import sync_playwright

    site = settings().root / 'receipts' / 'site'
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            tab = browser.new_page(viewport={'width': 1024, 'height': 800})
            errors = []
            tab.on('pageerror', lambda error: errors.append(str(error)))
            tab.add_init_script(path=site / 'smoke_prelude.js')
            tab.goto(explore_path.resolve().as_uri())
            tab.add_script_tag(path=site / 'smoke_test.js')
            observed = tab.evaluate('exp => smoke.main(exp)', expected)
            tab.goto(story_path.resolve().as_uri())
            tab.add_script_tag(path=site / 'smoke_test.js')
            tab.evaluate('exp => smoke.story(exp)', expected)
            for reduce in (True, False):
                tab.emulate_media(reduced_motion='reduce' if reduce else 'no-preference')
                tab.evaluate('expected => smoke.reducedMotion(expected)', reduce)
            if errors:
                raise RuntimeError(f'page errors: {errors}')
            return observed
        finally:
            browser.close()


def runtime_smoke_test(audit, site):
    """runtime smoke test (the pages' JS runs in headless Chromium)"""
    try:
        observed = run_smoke_test(site.explore.path, site.story.path, site.explore.expected)
    except Exception as e:  # noqa: BLE001 - report as a failed check
        audit.check('runtime smoke test (render, search, drawer, story)', False, str(e)[:2000])
        return
    audit.check('runtime smoke test (render, search, drawer, story)', True)
    audit.pin('rows the page decodes', 'rows.count', observed.pop('rows'))
    for key, value in sorted(observed.items()):
        audit.pin(f'smoke test {key}', f'site.smoke.{key}', value)


# The stacked (non-scrolly) composition at a phone width: the takeover
# stays off, every step appears once, no two visible cards overlap,
# and no step is taller than its card — the scrolly step heights are
# takeover scaffolding and must not leak into the stacked layout.
MOBILE_STORY_JS = r"""
async () => {
  document.documentElement.style.scrollBehavior = 'auto';
  const vh = window.innerHeight;
  const steps = [];
  document.querySelectorAll('.scrolly-step').forEach(el => {
    const card = el.querySelector('.card');
    steps.push({
      step: el.getAttribute('data-step'),
      stepH: el.offsetHeight,
      cardH: card ? card.offsetHeight : 0,
    });
  });
  let overlaps = 0;
  const seen = [];
  const total = document.body.scrollHeight;
  for (let y = 0; y <= total; y += Math.round(vh * 0.5)) {
    window.scrollTo(0, y);
    await new Promise(r => setTimeout(r, 80));
    const boxes = [];
    document.querySelectorAll('.scrolly-step .card').forEach(card => {
      const cs = getComputedStyle(card);
      if (cs.display === 'none' || parseFloat(cs.opacity) < 0.05) return;
      const r = card.getBoundingClientRect();
      if (r.height === 0 || r.bottom < 0 || r.top > vh) return;
      boxes.push(r);
    });
    for (let i = 0; i < boxes.length; i++) {
      for (let j = i + 1; j < boxes.length; j++) {
        const a = boxes[i], b = boxes[j];
        const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
        const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (ox > 4 && oy > 4) overlaps++;
      }
    }
    seen.push(boxes.length);
  }
  window.scrollTo(0, 0);
  return {
    scrolly: document.documentElement.classList.contains('scrolly'),
    steps,
    overlaps,
    maxVisibleCards: Math.max(...seen),
  };
}
"""


def run_mobile_story_check(story_path):
    """Scroll the Story page at a phone width; the stacked layout it found."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            tab = browser.new_page(viewport={'width': 390, 'height': 844})
            errors = []
            tab.on('pageerror', lambda error: errors.append(str(error)))
            tab.goto(story_path.resolve().as_uri())
            tab.wait_for_timeout(600)
            result = tab.evaluate(MOBILE_STORY_JS)
            if errors:
                raise RuntimeError(f'page errors: {errors}')
            return result
        finally:
            browser.close()


def mobile_story_layout(audit, site):
    """mobile story layout (stacked composition, no scrolly scaffolding)"""
    try:
        found = run_mobile_story_check(site.story.path)
    except Exception as e:  # noqa: BLE001 - report as a failed check
        audit.check('mobile story layout (stacked composition)', False, str(e)[:2000])
        return
    audit.check('mobile story: the takeover stays off at phone width', not found['scrolly'])
    names = [s['step'] for s in found['steps']]
    audit.check(
        'mobile story: every step appears exactly once',
        len(names) == len(set(names)) and len(names) > 0,
        f'{len(names)} steps, {len(set(names))} unique',
    )
    worst = max(found['steps'], key=lambda s: s['stepH'] - s['cardH'])
    audit.check(
        'mobile story: no step is taller than its card plus slack',
        worst['stepH'] <= worst['cardH'] + 64,
        f'worst: {worst["step"]} step {worst["stepH"]}px vs card {worst["cardH"]}px',
    )
    audit.check(
        'mobile story: no two visible step cards overlap while scrolling',
        found['overlaps'] == 0,
        f'{found["overlaps"]} overlapping pairs',
    )


# The scrub: the waffle's party fill and flag overlay and the stacked
# bars' reveals follow the scroll position — partial mid-step, exact
# at the ends, exactly reversed on the way back — under the desktop
# takeover (progress from the step boxes) and in the stacked phone
# layout (progress from each beat section's transit) alike.
SCRUB_PROBE_JS = r"""
() => {
  const house = document.querySelector('.waffle-grid.house');
  const bar = document.querySelectorAll('.stacked')[0];
  const segT = cls => {
    const s = bar.querySelector('.' + cls);
    if (!s) return null;
    const m = (s.style.transform || '').match(/scaleX\(([\d.]+)\)/);
    return m ? parseFloat(m[1]) : null;
  };
  return {
    pfill: house.querySelectorAll('i.p-fill').length,
    party: house.querySelectorAll('i:not(.open)').length,
    fon: house.querySelectorAll('i.f-on').length,
    flagged: house.querySelectorAll('i.flagged').length,
    aipac: segT('seg-aipac'),
    corp: segT('seg-corp'),
    rest: segT('seg-individual'),
  };
}
"""

STORY_SCRUB_DESKTOP_JS = r"""
async () => {
  document.documentElement.style.scrollBehavior = 'auto';
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const probe = PROBE;
  const scrollStep = (id, frac) => {
    const el = document.querySelector('.scrolly-step[data-step="' + id + '"]');
    const r = el.getBoundingClientRect();
    window.scrollTo(0, r.top + window.scrollY + r.height * frac - window.innerHeight * 0.5);
  };
  const out = {top: probe()};
  scrollStep('waffle_party', 0.5);
  await sleep(350);
  out.partyHalf = probe();
  scrollStep('waffle_flag', 1.0);
  window.scrollBy(0, 6);
  await sleep(350);
  out.flagFull = probe();
  scrollStep('stacked_aipac', 0.5);
  await sleep(350);
  out.aipacCentre = probe();
  scrollStep('stacked_corp', 0.25);
  await sleep(350);
  out.corpQuarter = probe();
  scrollStep('stacked_corp', 0.5);
  await sleep(350);
  out.corpCentre = probe();
  scrollStep('stacked_individual', 0.5);
  await sleep(350);
  out.indivCentre = probe();
  window.scrollTo(0, 0);
  await sleep(350);
  out.backTop = probe();
  return out;
}
""".replace('PROBE', SCRUB_PROBE_JS)

STORY_SCRUB_MOBILE_JS = r"""
async () => {
  document.documentElement.style.scrollBehavior = 'auto';
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const probe = PROBE;
  const out = {top: probe()};
  const s = document.getElementById('beat-waffle');
  const r = s.getBoundingClientRect();
  window.scrollTo(0, r.bottom + window.scrollY + 4);
  await sleep(400);
  out.end = probe();
  return out;
}
""".replace('PROBE', SCRUB_PROBE_JS)


def run_story_scrub_checks(story_path):
    """Scroll the Story page on desktop and phone widths; what the scrub showed."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            tab = browser.new_page(viewport={'width': 1280, 'height': 900})
            errors = []
            tab.on('pageerror', lambda error: errors.append(str(error)))
            tab.goto(story_path.resolve().as_uri())
            tab.wait_for_timeout(700)
            desktop = tab.evaluate(STORY_SCRUB_DESKTOP_JS)
            tab.close()
            tab = browser.new_page(viewport={'width': 390, 'height': 844})
            tab.on('pageerror', lambda error: errors.append(str(error)))
            tab.goto(story_path.resolve().as_uri())
            tab.wait_for_timeout(700)
            mobile = tab.evaluate(STORY_SCRUB_MOBILE_JS)
            if errors:
                raise RuntimeError(f'page errors: {errors}')
            return desktop, mobile
        finally:
            browser.close()


def segments_complete_at_centre(desktop):
    """Each stacked segment is complete while its own step is centred,
    and the phase before it is complete by then. The segment values are
    scroll-geometry floats, so completion is judged within a tolerance
    (a finished segment can read 0.9998, never exactly 1); the waffle's
    class-count assertions stay exact, as classes are discrete."""
    return (
        desktop['aipacCentre']['aipac'] >= 0.9
        and desktop['corpCentre']['aipac'] >= 0.99
        and desktop['corpCentre']['corp'] >= 0.9
        and desktop['indivCentre']['corp'] >= 0.99
        and desktop['indivCentre']['rest'] >= 0.9
    )


def story_scrub(audit, site):
    """story scrub (the waffle and bars follow the scroll, both layouts)"""
    try:
        desktop, mobile = run_story_scrub_checks(site.story.path)
    except Exception as e:  # noqa: BLE001 - report as a failed check
        audit.check('story scrub (scroll-driven waffle and bars)', False, str(e)[:2000])
        return
    audit.check(
        'story scrub: the waffle starts empty and fills with the party step',
        desktop['top']['pfill'] == 0
        and 0 < desktop['partyHalf']['pfill'] < desktop['partyHalf']['party'],
        f'top {desktop["top"]["pfill"]}, half {desktop["partyHalf"]["pfill"]}'
        f' of {desktop["partyHalf"]["party"]}',
    )
    audit.check(
        'story scrub: the flag overlay completes exactly at the flag step',
        desktop['flagFull']['pfill'] == desktop['flagFull']['party']
        and desktop['flagFull']['fon'] == desktop['flagFull']['flagged'],
        f'{desktop["flagFull"]["fon"]} of {desktop["flagFull"]["flagged"]} flagged',
    )
    audit.check(
        'story scrub: the stacked segments reveal in phase order',
        desktop['corpQuarter']['aipac'] >= 0.99 and 0 < desktop['corpQuarter']['corp'] < 1,
        f'aipac {desktop["corpQuarter"]["aipac"]}, corp {desktop["corpQuarter"]["corp"]}',
    )
    audit.check(
        'story scrub: each stacked segment completes while its step is centred',
        segments_complete_at_centre(desktop),
        f'aipac {desktop["aipacCentre"]["aipac"]} at its centre, '
        f'corp {desktop["corpCentre"]["corp"]} at its centre, '
        f'rest {desktop["indivCentre"]["rest"]} at its centre',
    )
    audit.check(
        'story scrub: scrolling back to the top reverses it exactly',
        desktop['backTop']['pfill'] == 0 and desktop['backTop']['fon'] == 0,
        f'pfill {desktop["backTop"]["pfill"]}, fon {desktop["backTop"]["fon"]}',
    )
    audit.check(
        'story scrub: the phone layout scrubs the waffle too',
        mobile['top']['pfill'] == 0
        and mobile['end']['pfill'] == mobile['end']['party']
        and mobile['end']['fon'] == mobile['end']['flagged'],
        f'top {mobile["top"]["pfill"]}, end {mobile["end"]["fon"]}'
        f' of {mobile["end"]["flagged"]} flagged',
    )


def deterministic(audit, site):
    """determinism (apart from the generation timestamp)"""
    pages = site.pages()
    before = {page.kind: page.path.read_bytes() for page in pages}
    build_main()

    def strip_ts(b):
        return re.sub(rb'Generated [0-9-]+ [0-9:]+ UTC', b'Generated TS', b)

    for page in pages:
        after = page.path.read_bytes()
        audit.check(
            f'generator deterministic apart from timestamp ({page.kind})',
            strip_ts(before[page.kind]) == strip_ts(after),
        )
