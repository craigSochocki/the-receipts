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

# Plain <script> blocks per page (the page's own script, inlined by the
# build; JSON payloads carry attributes and
# are not counted), and a marker proving the right script is embedded.
EXPECTED_SCRIPTS = {'story': 1, 'explore': 1, 'methodology': 0}
SCRIPT_MARKERS = {'story': 'function initReveal', 'explore': 'const PAGE_SIZES'}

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


# The story's layout. Every chart sits in the normal flow of the page:
# nothing is pinned, the page never scrolls sideways, and each beat's
# chart stands beside its cards on a wide screen and above them on a
# phone. With motion, a chart below the fold waits for its one reveal
# and every chart is fully shown once the reader has scrolled past it;
# with reduced motion there is no reveal and every chart is there from
# the start.
STORY_LAYOUT_JS = r"""
async () => {
  document.documentElement.style.scrollBehavior = 'auto';
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const graphics = [...document.querySelectorAll('.beat-graphic')];
  const pinned = [...document.querySelectorAll('.beat, .beat *')]
    .filter(el => ['sticky', 'fixed'].includes(getComputedStyle(el).position)).length;
  const belowFold = graphics.filter(g => g.getBoundingClientRect().top > window.innerHeight);
  const waitingBelowFold = belowFold.filter(g => parseFloat(getComputedStyle(g).opacity) < 0.05).length;
  const total = document.body.scrollHeight;
  // Jumps of a screen and a half, as a fast fling or an anchor link
  // would: a chart scrolled straight past must still end up revealed.
  for (let y = 0; y <= total; y += Math.round(window.innerHeight * 1.5)) {
    window.scrollTo(0, y);
    await sleep(60);
  }
  await sleep(300);
  // Every chart has been passed: each must be marked revealed. Then each
  // is read where a reader sees it, back on screen, since an engine may
  // not run a transition for an element off screen (WebKit holds it).
  const marked = graphics.filter(g => !document.documentElement.classList.contains('reveal')
    || g.classList.contains('revealed')).length;
  let shown = 0;
  for (const g of graphics) {
    g.scrollIntoView({block: 'center'});
    await sleep(800);
    if (parseFloat(getComputedStyle(g).opacity) > 0.99) shown++;
  }
  const placement = [...document.querySelectorAll('.beat')].map(beat => {
    const chart = beat.querySelector('.beat-graphic').getBoundingClientRect();
    const card = beat.querySelector('.story-step .card').getBoundingClientRect();
    return {beside: chart.right <= card.left + 1, above: chart.bottom <= card.top + 1};
  });
  window.scrollTo(0, 0);
  return {
    overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
    pinned,
    reveal: document.documentElement.classList.contains('reveal'),
    belowFold: belowFold.length,
    waitingBelowFold,
    charts: graphics.length,
    marked,
    shown,
    beats: placement.length,
    beside: placement.filter(p => p.beside).length,
    above: placement.filter(p => p.above).length,
  };
}
"""


@dataclass(frozen=True)
class Screen:
    """A screen the story is read on. The tag marks its check labels."""

    tag: str
    engine: str
    device: str | None = None
    viewport: tuple[int, int] = (390, 844)

    def page_options(self, playwright):
        if self.device is None:
            return {'viewport': {'width': self.viewport[0], 'height': self.viewport[1]}}
        options = dict(playwright.devices[self.device])
        options.pop('default_browser_type', None)
        return options


# Playwright's WebKit is Safari's engine with the iPhone's viewport,
# touch, pixel ratio and user agent, not iOS Safari itself: a pass on a
# real iPhone stays the final word.
CHROMIUM_PHONE = Screen('phone', 'chromium')
WEBKIT_IPHONE = Screen('phone, WebKit iPhone 15', 'webkit', 'iPhone 15')
DESKTOP = Screen('desktop', 'chromium', viewport=(1280, 900))


@contextmanager
def screen_tab(screen):
    """A fresh page on the screen, closed with its browser."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = getattr(playwright, screen.engine).launch()
        try:
            yield browser.new_page(**screen.page_options(playwright))
        finally:
            browser.close()


def read_story(story_path, screen, reduced=False):
    """Scroll the Story page top to bottom on the screen; what it found."""
    with screen_tab(screen) as tab:
        errors = []
        tab.on('pageerror', lambda error: errors.append(str(error)))
        if reduced:
            tab.emulate_media(reduced_motion='reduce')
        tab.goto(story_path.resolve().as_uri())
        tab.wait_for_timeout(400)
        found = tab.evaluate(STORY_LAYOUT_JS)
        if errors:
            raise RuntimeError(f'page errors: {errors}')
        return found


def check_story(audit, story_path, screen):
    """The story on one screen, with motion and with reduced motion."""
    label = f'story layout ({screen.tag})'
    try:
        moving = read_story(story_path, screen)
        still = read_story(story_path, screen, reduced=True)
    except Exception as e:  # noqa: BLE001 - report as a failed check
        audit.check(label, False, str(e)[:2000])
        return
    wide = screen.viewport[0] > 760 and screen.device is None
    check_layout(audit, label, 'motion', moving, wide)
    check_layout(audit, label, 'reduced motion', still, wide)
    audit.check(
        f'{label}: charts below the fold wait for their reveal (motion)',
        moving['reveal']
        and moving['belowFold'] > 0
        and moving['waitingBelowFold'] == moving['belowFold'],
        f'{moving["waitingBelowFold"]} of {moving["belowFold"]} waiting',
    )
    audit.check(
        f'{label}: no reveal under reduced motion',
        not still['reveal'] and still['waitingBelowFold'] == 0,
    )


def check_layout(audit, label, mode, found, wide):
    """Nothing pinned, the chart placed by its cards, every chart shown."""
    audit.check(
        f'{label}: nothing pinned, no sideways scroll ({mode})',
        found['pinned'] == 0 and not found['overflow'],
        f'{found["pinned"]} pinned elements, overflow {found["overflow"]}',
    )
    where = 'beside' if wide else 'above'
    audit.check(
        f'{label}: every chart sits {where} its cards ({mode})',
        found[where] == found['beats'] and found['beats'] > 0,
        f'{found[where]} of {found["beats"]} beats',
    )
    audit.check(
        f'{label}: every chart passed is revealed, and fully shown in view ({mode})',
        found['marked'] == found['charts'] == found['shown'] and found['charts'] > 0,
        f'{found["marked"]} revealed, {found["shown"]} shown, of {found["charts"]} charts',
    )


EXPLORE_LAYOUT_JS = r"""
async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const drawer = document.getElementById('detail');
  const closed = getComputedStyle(drawer).display;
  const controls = [...document.querySelectorAll('.explore-search select, .explore-search .btn')]
    .filter(el => el.offsetParent !== null);
  const short = controls.filter(el => el.getBoundingClientRect().height < 44).length;
  const overflow = document.documentElement.scrollWidth > document.documentElement.clientWidth + 1;
  document.querySelector('#explore-table tbody tr').click();
  await sleep(400);
  const open = getComputedStyle(drawer);
  return {closed, openDisplay: open.display, openPosition: open.position,
          controls: controls.length, short, overflow};
}
"""


def read_explore(explore_path, screen):
    """Load Explore on the screen; its layout, the drawer closed and open."""
    with screen_tab(screen) as tab:
        errors = []
        tab.on('pageerror', lambda error: errors.append(str(error)))
        tab.goto(explore_path.resolve().as_uri())
        tab.wait_for_timeout(600)
        found = tab.evaluate(EXPLORE_LAYOUT_JS)
        if errors:
            raise RuntimeError(f'page errors: {errors}')
        return found


def check_explore(audit, explore_path, screen):
    """No sideways scroll, real tap targets, and the drawer an overlay."""
    label = f'explore layout ({screen.tag})'
    try:
        found = read_explore(explore_path, screen)
    except Exception as e:  # noqa: BLE001 - report as a failed check
        audit.check(label, False, str(e)[:2000])
        return
    audit.check(f'{label}: no sideways scroll', not found['overflow'])
    audit.check(
        f'{label}: every control is a 44px tap target',
        found['controls'] > 0 and found['short'] == 0,
        f'{found["short"]} of {found["controls"]} controls under 44px',
    )
    audit.check(
        f'{label}: the member drawer is hidden until opened, then an overlay',
        found['closed'] == 'none'
        and found['openDisplay'] != 'none'
        and found['openPosition'] == 'fixed',
        f'closed {found["closed"]}; open {found["openDisplay"]}, {found["openPosition"]}',
    )


def story_layout(audit, site):
    """story and explore layout on a phone and on a desktop (Chromium)"""
    check_story(audit, site.story.path, CHROMIUM_PHONE)
    check_story(audit, site.story.path, DESKTOP)
    check_explore(audit, site.explore.path, CHROMIUM_PHONE)
    check_explore(audit, site.explore.path, DESKTOP)


def story_layout_webkit(audit, site):
    """story and explore layout under WebKit with the iPhone 15 profile"""
    check_story(audit, site.story.path, WEBKIT_IPHONE)
    check_explore(audit, site.explore.path, WEBKIT_IPHONE)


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
