"""The pages run: their scripts parse, they serve, the smoke test passes, the build repeats."""

import re
import subprocess
import tempfile
import threading
import time
import urllib.request
from contextlib import contextmanager
from dataclasses import dataclass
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


# The phone-width story, in both of its compositions. With motion,
# the pinned mode (html.mscrolly) runs: every step appears once and
# no two visible cards overlap. With reduced motion the stacked
# composition stays: no takeover, no pin, every step appears once,
# no overlaps, and no step is taller than its card — the pinned
# mode's step heights are scaffolding and must not leak into it.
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
    mscrolly: document.documentElement.classList.contains('mscrolly'),
    wafflePos: getComputedStyle(document.querySelector('.waffles')).position,
    steps,
    overlaps,
    maxVisibleCards: Math.max(...seen),
  };
}
"""


@dataclass(frozen=True)
class Phone:
    """A phone the story is scrolled on. The tag marks its check labels;
    the Chromium phone's is empty, so its labels read as they always have."""

    tag: str
    engine: str
    device: str | None = None

    def page_options(self, playwright):
        if self.device is None:
            return {'viewport': {'width': 390, 'height': 844}}
        options = dict(playwright.devices[self.device])
        options.pop('default_browser_type', None)
        return options


# Playwright's WebKit is Safari's engine with the iPhone's viewport,
# touch, pixel ratio and user agent, not iOS Safari itself: it has no
# address bar, so the resize check below stands in for one, and a pass
# on a real iPhone stays the final word.
CHROMIUM_PHONE = Phone('', 'chromium')
WEBKIT_IPHONE = Phone(' [WebKit iPhone 15]', 'webkit', 'iPhone 15')


@contextmanager
def phone_tab(phone):
    """A fresh page on the phone, closed with its browser."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = getattr(playwright, phone.engine).launch()
        try:
            yield browser.new_page(**phone.page_options(playwright))
        finally:
            browser.close()


def run_mobile_story_check(story_path, reduced=False, phone=CHROMIUM_PHONE):
    """Scroll the Story page at a phone width; the layout it found."""
    with phone_tab(phone) as tab:
        errors = []
        tab.on('pageerror', lambda error: errors.append(str(error)))
        if reduced:
            tab.emulate_media(reduced_motion='reduce')
        tab.goto(story_path.resolve().as_uri())
        tab.wait_for_timeout(600)
        result = tab.evaluate(MOBILE_STORY_JS)
        if errors:
            raise RuntimeError(f'page errors: {errors}')
        return result


def steps_exactly_once(found):
    """Every step stands in the DOM exactly once (the doubling guard)."""
    names = [s['step'] for s in found['steps']]
    return len(names) == len(set(names)) and len(names) > 0


def mobile_story_layout(audit, site):
    """mobile story layout (pinned charts with motion, stacked without)"""
    phone_story_layout(audit, site, CHROMIUM_PHONE)


def mobile_story_layout_webkit(audit, site):
    """mobile story layout under WebKit with the iPhone 15 profile"""
    phone_story_layout(audit, site, WEBKIT_IPHONE)


def phone_story_layout(audit, site, phone):
    try:
        pinned = run_mobile_story_check(site.story.path, phone=phone)
        stacked = run_mobile_story_check(site.story.path, reduced=True, phone=phone)
    except Exception as e:  # noqa: BLE001 - report as a failed check
        audit.check(f'mobile story layout{phone.tag}', False, str(e)[:2000])
        return
    audit.check(
        f'mobile story{phone.tag}: the pinned mode engages at phone width, not the desktop takeover',
        pinned['mscrolly'] and not pinned['scrolly'],
    )
    audit.check(
        f'mobile story{phone.tag}: every step appears exactly once (pinned)',
        steps_exactly_once(pinned),
        f'{len(pinned["steps"])} steps',
    )
    audit.check(
        f'mobile story{phone.tag}: no two visible step cards overlap while scrolling (pinned)',
        pinned['overlaps'] == 0,
        f'{pinned["overlaps"]} overlapping pairs',
    )
    audit.check(
        f'mobile story{phone.tag}: reduced motion keeps the stacked layout — no pin, no takeover',
        not stacked['mscrolly'] and not stacked['scrolly'] and stacked['wafflePos'] == 'static',
        f'mscrolly {stacked["mscrolly"]}, waffle position {stacked["wafflePos"]}',
    )
    audit.check(
        f'mobile story{phone.tag}: every step appears exactly once (stacked)',
        steps_exactly_once(stacked),
        f'{len(stacked["steps"])} steps',
    )
    worst = max(stacked['steps'], key=lambda s: s['stepH'] - s['cardH'])
    audit.check(
        f'mobile story{phone.tag}: no step is taller than its card plus slack (stacked)',
        worst['stepH'] <= worst['cardH'] + 64,
        f'worst: {worst["step"]} step {worst["stepH"]}px vs card {worst["cardH"]}px',
    )
    audit.check(
        f'mobile story{phone.tag}: no two visible step cards overlap while scrolling (stacked)',
        stacked['overlaps'] == 0,
        f'{stacked["overlaps"]} overlapping pairs',
    )


# The scrub: the waffle's party fill and flag overlay and the stacked
# bars' reveals follow the scroll position — partial mid-step, exact
# at the ends, exactly reversed on the way back — under the desktop
# takeover and the pinned phone layout alike (both drive progress
# from the step boxes). The phone probes additionally pin the pinned
# layout itself: the chart's box stays under the top bar across a
# scroll range, the beat's last step centred means the final state,
# and past the beat the chart releases and scrolls away.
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
  const box = sel => {
    const el = document.querySelector(sel);
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return {top: r.top, bottom: r.bottom};
  };
  const scrollStep = (id, frac) => {
    const el = document.querySelector('.scrolly-step[data-step="' + id + '"]');
    const r = el.getBoundingClientRect();
    window.scrollTo(0, r.top + window.scrollY + r.height * frac - window.innerHeight * 0.5);
  };
  const out = {
    top: probe(),
    vh: window.innerHeight,
    mscrolly: document.documentElement.classList.contains('mscrolly'),
    topbar: box('.topbar'),
  };
  scrollStep('waffle_party', 0.25);
  await sleep(350);
  out.partyQuarter = probe();
  scrollStep('waffle_party', 0.5);
  await sleep(350);
  out.partyCentre = {...probe(), pin: box('#beat-waffle .waffles')};
  window.scrollBy(0, 300);
  await sleep(350);
  out.pinLater = box('#beat-waffle .waffles');
  scrollStep('waffle_flag', 0.25);
  await sleep(350);
  out.flagQuarter = {
    ...probe(),
    pin: box('#beat-waffle .waffles'),
    card: box('.scrolly-step[data-step="waffle_flag"] .card'),
  };
  scrollStep('waffle_flag', 0.5);
  await sleep(350);
  out.flagCentre = probe();
  scrollStep('stacked_individual', 0.5);
  await sleep(350);
  out.indivCentre = {...probe(), pin: box('#beat-stacked .beat-pin')};
  scrollStep('member', 0.5);
  await sleep(350);
  out.memberFirst = box('#beat-member .beat-pin');
  scrollStep('member_zoom', 0.5);
  await sleep(500);
  out.memberLast = {
    ...box('#beat-member .beat-pin'),
    state: document.querySelector('#beat-member .beat-graphic').getAttribute('data-state'),
  };
  const ranked = document.getElementById('beat-ranked');
  const rr = ranked.getBoundingClientRect();
  window.scrollTo(0, rr.top + window.scrollY - 200);
  await sleep(350);
  out.release = {pin: box('#beat-waffle .waffles'), row: box('#beat-ranked .rank-row')};
  window.scrollBy(0, 300);
  await sleep(350);
  out.releaseLater = box('#beat-waffle .waffles');
  window.scrollTo(0, 0);
  await sleep(350);
  out.backTop = probe();
  return out;
}
""".replace('PROBE', SCRUB_PROBE_JS)


def run_story_scrub_checks(story_path):
    """Scroll the Story page on desktop and phone widths; what the scrub showed."""
    return run_desktop_scrub(story_path), run_phone_scrub(story_path, CHROMIUM_PHONE)


def run_desktop_scrub(story_path):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            tab = browser.new_page(viewport={'width': 1280, 'height': 900})
            return scrub_on(tab, story_path, STORY_SCRUB_DESKTOP_JS)
        finally:
            browser.close()


def run_phone_scrub(story_path, phone):
    with phone_tab(phone) as tab:
        return scrub_on(tab, story_path, STORY_SCRUB_MOBILE_JS)


def scrub_on(tab, story_path, script):
    errors = []
    tab.on('pageerror', lambda error: errors.append(str(error)))
    tab.goto(story_path.resolve().as_uri())
    tab.wait_for_timeout(700)
    result = tab.evaluate(script)
    if errors:
        raise RuntimeError(f'page errors: {errors}')
    return result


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
    story_scrub_mobile(audit, mobile, CHROMIUM_PHONE)


def story_scrub_webkit(audit, site):
    """story scrub (phone) under WebKit with the iPhone 15 profile"""
    try:
        mobile = run_phone_scrub(site.story.path, WEBKIT_IPHONE)
    except Exception as e:  # noqa: BLE001 - report as a failed check
        audit.check(f'story scrub (phone){WEBKIT_IPHONE.tag}', False, str(e)[:2000])
        return
    story_scrub_mobile(audit, mobile, WEBKIT_IPHONE)


def pin_in_view(pin, topbar, vh):
    """A pinned chart's box sits fully in the viewport, its top at or
    below the top bar's bottom edge (never tucked behind it)."""
    return pin['top'] >= topbar['bottom'] - 1 and pin['bottom'] <= vh


def mobile_segments_at_centre(mobile):
    """The stacked segments at the last stacked step's centre: the
    earlier phases complete (within the rendered-value tolerance) and
    the last completes by the halfway remap."""
    centre = mobile['indivCentre']
    return centre['aipac'] >= 0.99 and centre['corp'] >= 0.99 and centre['rest'] >= 0.9


def sweep_complete_at_centre(shown, total):
    """A waffle sweep probed at its own step's centre shows
    floor(progress * seats), and progress there can read 0.9998, a seat
    short of the total, so completion is judged within the same
    tolerance as the stacked segments."""
    return shown >= 0.99 * total


def story_scrub_mobile(audit, m, phone):
    """story scrub (phone): the pinned charts complete in view"""
    audit.check(
        f'story scrub (phone){phone.tag}: the pinned mode is running and the waffle starts empty',
        m['mscrolly'] and m['top']['pfill'] == 0,
        f'mscrolly {m["mscrolly"]}, top {m["top"]["pfill"]}',
    )
    audit.check(
        f'story scrub (phone){phone.tag}: the waffle pins under the top bar and stays pinned',
        pin_in_view(m['partyCentre']['pin'], m['topbar'], m['vh'])
        and abs(m['pinLater']['top'] - m['partyCentre']['pin']['top']) <= 2,
        f'pin top {m["partyCentre"]["pin"]["top"]} then {m["pinLater"]["top"]}, '
        f'top bar bottom {m["topbar"]["bottom"]}',
    )
    audit.check(
        f'story scrub (phone){phone.tag}: the party sweep is partial at the quarter, complete at the centre',
        0 < m['partyQuarter']['pfill'] < m['partyQuarter']['party']
        and sweep_complete_at_centre(m['partyCentre']['pfill'], m['partyCentre']['party']),
        f'quarter {m["partyQuarter"]["pfill"]}, centre {m["partyCentre"]["pfill"]}'
        f' of {m["partyCentre"]["party"]}',
    )
    audit.check(
        f"story scrub (phone){phone.tag}: the flag overlay completes at the flag step's centre",
        m['flagCentre']['pfill'] == m['flagCentre']['party']
        and sweep_complete_at_centre(m['flagCentre']['fon'], m['flagCentre']['flagged']),
        f'{m["flagCentre"]["fon"]} of {m["flagCentre"]["flagged"]} flagged',
    )
    card = m['flagQuarter']['card']
    visible = min(card['bottom'], m['vh']) - max(card['top'], m['flagQuarter']['pin']['bottom'])
    audit.check(
        f'story scrub (phone){phone.tag}: the flag sweep plays while its card is readable below the pin',
        0 < m['flagQuarter']['fon'] < m['flagQuarter']['flagged'] and visible >= 150,
        f'fon {m["flagQuarter"]["fon"]} of {m["flagQuarter"]["flagged"]}, '
        f'{visible:.0f}px of the card below the pin',
    )
    audit.check(
        f"story scrub (phone){phone.tag}: the stacked segments complete at the last step's centre, bars pinned",
        mobile_segments_at_centre(m) and pin_in_view(m['indivCentre']['pin'], m['topbar'], m['vh']),
        f'aipac {m["indivCentre"]["aipac"]}, corp {m["indivCentre"]["corp"]}, '
        f'rest {m["indivCentre"]["rest"]}',
    )
    audit.check(
        f'story scrub (phone){phone.tag}: the member panel pins across its beat, ending on the zoom view',
        abs(m['memberLast']['top'] - m['memberFirst']['top']) <= 2
        and m['memberLast']['state'] == 'member_zoom',
        f'pin top {m["memberFirst"]["top"]} then {m["memberLast"]["top"]}, '
        f'state {m["memberLast"]["state"]}',
    )
    audit.check(
        f'story scrub (phone){phone.tag}: past the beat the waffle releases and the next beat renders',
        abs(m['releaseLater']['top'] - (m['release']['pin']['top'] - 300)) <= 3
        and 0 <= m['release']['row']['top'] < m['vh'],
        f'pin top {m["release"]["pin"]["top"]} then {m["releaseLater"]["top"]}, '
        f'ranked row top {m["release"]["row"]["top"]}',
    )
    audit.check(
        f'story scrub (phone){phone.tag}: scrolling back to the top reverses it exactly',
        m['backTop']['pfill'] == 0 and m['backTop']['fon'] == 0,
        f'pfill {m["backTop"]["pfill"]}, fon {m["backTop"]["fon"]}',
    )


# The iOS address bar collapses and returns mid-scroll, resizing the
# viewport under the reader; the step heights and pins re-measure on
# resize. Standing mid-beat with steps above, the reader must stay on
# the same step with the chart still pinned. The toolbar height is an
# approximation, not a measured figure.
ADDRESS_BAR_PX = 80
RESIZE_STEP = 'stacked_corp'

SCROLL_TO_STEP_CENTRE_JS = r"""
id => {
  document.documentElement.style.scrollBehavior = 'auto';
  const el = document.querySelector('.scrolly-step[data-step="' + id + '"]');
  const r = el.getBoundingClientRect();
  window.scrollTo(0, r.top + window.scrollY + r.height * 0.5 - window.innerHeight * 0.5);
}
"""

RESIZE_PROBE_JS = r"""
() => {
  const pin = document.querySelector('#beat-stacked .beat-pin').getBoundingClientRect();
  const active = document.querySelector('.scrolly-step.active');
  return {
    step: active ? active.getAttribute('data-step') : null,
    pin: {top: pin.top, bottom: pin.bottom},
    topbar: {bottom: document.querySelector('.topbar').getBoundingClientRect().bottom},
    vh: window.innerHeight,
  };
}
"""


def run_address_bar_resize(story_path, phone):
    """Stand mid-beat, then grow and shrink the viewport as the address
    bar would; the step and pin after each change."""
    with phone_tab(phone) as tab:
        errors = []
        tab.on('pageerror', lambda error: errors.append(str(error)))
        tab.goto(story_path.resolve().as_uri())
        tab.wait_for_timeout(700)
        tab.evaluate(SCROLL_TO_STEP_CENTRE_JS, RESIZE_STEP)
        tab.wait_for_timeout(350)
        width, height = tab.viewport_size['width'], tab.viewport_size['height']
        states = [tab.evaluate(RESIZE_PROBE_JS)]
        for resized in (height + ADDRESS_BAR_PX, height):
            tab.set_viewport_size({'width': width, 'height': resized})
            tab.wait_for_timeout(350)
            states.append(tab.evaluate(RESIZE_PROBE_JS))
        if errors:
            raise RuntimeError(f'page errors: {errors}')
        return states


def holds_step_and_pin(states):
    first = states[0]
    return all(
        state['step'] == RESIZE_STEP
        and pin_in_view(state['pin'], state['topbar'], state['vh'])
        and abs(state['pin']['top'] - first['pin']['top']) <= 2
        for state in states
    )


def address_bar_resize(audit, site):
    """address-bar resize under WebKit: same step, chart still pinned"""
    label = (
        f'story scrub (phone){WEBKIT_IPHONE.tag}: '
        'an address-bar resize keeps the step and the pinned chart'
    )
    try:
        states = run_address_bar_resize(site.story.path, WEBKIT_IPHONE)
    except Exception as e:  # noqa: BLE001 - report as a failed check
        audit.check(label, False, str(e)[:2000])
        return
    audit.check(
        label,
        holds_step_and_pin(states),
        '; '.join(
            f'height {s["vh"]}: step {s["step"]}, pin top {s["pin"]["top"]:.0f}' for s in states
        ),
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
