# Scrollytelling references (mobile-first)

Checked live on 2026-11-30. Sources for designing and implementing the
story page with phones as the primary screen. Re-check before relying on
a version number.

## Libraries we vendor

The versions in `receipts/site/templates/vendor/` were the latest on npm
when checked:

| Library | Vendored | Latest on npm |
| --- | --- | --- |
| scrollama | 3.2.0 | 3.2.0 |
| d3 | 7.9.2 | 7.9.2 |
| @observablehq/plot | 0.6.19 | 0.6.19 |

- Scrollama moved from `russellgoldenberg/scrollama` to
  <https://github.com/russellsamora/scrollama>. The old path no longer
  resolves.

## Guides

- The Pudding, "Responsive scrollytelling best practices":
  <https://pudding.cool/process/responsive-scrollytelling/>. Keep native
  scrolling (no swipe/tap hijacking). Keep JS breakpoints in sync with
  CSS media queries via `matchMedia`. On resize, update charts rather
  than rebuild them. Pacing matters more on small screens.
- The Pudding, "Scrollytelling sticky":
  <https://pudding.cool/process/scrollytelling-sticky/>, the
  `position: sticky` pattern the story uses.
- Scrollama docs: throttle resize handlers, update the DOM, then call
  `scroller.resize()`. The starter is desktop-centric; mobile needs its
  own layout (full-width sticky graphic, text cards scrolling over it).
- Chrome, scrollytelling guidance (includes a `prefers-reduced-motion`
  override for scroll animations):
  <https://developer.chrome.com/docs/modern-web-guidance/guides/ui-behaviors/scrollytelling>

## Templates and kits (patterns to borrow, not to adopt wholesale)

- The Pudding `svelte-starter` (SvelteKit; Scrolly, Slider, Tap
  components; LayerCake charts):
  <https://github.com/the-pudding/svelte-starter>. Newer, more
  opinionated: <https://github.com/the-pudding/plain>.
- Reuters Graphics Kit, `reuters-graphics/bluprint_graphics-kit`, docs at
  <https://reuters-graphics.github.io/docs_graphics-kit>. Component
  library `@reuters-graphics/graphics-components` (Svelte 5).
- Closeread, Quarto scrollytelling format built on Scrollama:
  <https://github.com/qmd-lab/closeread>, <https://closeread.netlify.app>.
- Observable Framework, static site generator with build-time data
  loaders in any language including Python:
  <https://github.com/observablehq/framework>,
  <https://observablehq.com/framework/loaders>. The closest structural
  match to `build_site.py` if the site ever outgrows it.

## Platform support

- CSS scroll-driven animations (`animation-timeline: scroll()/view()`)
  ship in Safari since 26:
  <https://www.webkit.org/blog/17101/a-guide-to-scroll-driven-animations-with-just-css/>.
  Safari 27.3 beta still fixes `animation-timeline` matching bugs
  (<https://developer.apple.com/documentation/safari-release-notes/safari-27_3-release-notes.md>),
  so test on a real iPhone before depending on them.

## Claude plugins considered

From the Anthropic plugin directory: dataink (visualization review,
data storytelling), frontend-design, Axe Accessibility (Deque), Design.
