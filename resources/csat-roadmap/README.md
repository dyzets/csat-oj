# CSAT self-study roadmap

The public JSON and five notebook SVGs are copied byte-for-byte from CSAT Portal's
public self-study snapshot. The original learning data is from `csat-roadmap`
commit `a30fc0e142b4295d2482594417a8e15d7a4779f7`. `source.json` records the copied
asset hashes and Portal source revision used by this adaptation.

The page is `templates/roadmap.html`, rendered by the existing Django/Jinja stack.
Its `data-roadmap` and `data-diagram-*` attributes use Django `static()` so the
runtime does not assume `/static/` or `/self-study/` as a deployment prefix.
`boot.js` mounts the isolated runtime and restores it after browser back/forward
cache navigation. There is no React, Next.js, API credential or student state.

`runtime.js` and `roadmap.css` adapt Portal's `lib/self-study-runtime.js` and
`components/marketing/self-study-roadmap.css`. The adaptations use the OJ header
for viewport offsets, `body[data-theme]` for theme, and a non-`nav` class picker
to avoid the OJ's global navbar rules. The contact dock is hidden on this page
because the map toolbar occupies the lower viewport. The enrollment link opens
the existing consultation section at `https://portal.csatoj.vn/lo-trinh#tu-van`.

Desktop diagrams use native document scrolling. At widths up to 680px, the body
owns horizontal overflow while the document keeps vertical scrolling. This
prevents a wide SVG from inflating the layout viewport on touch browsers.
Viewport calculations use `document.documentElement.clientWidth`; the shared
scroll helper preserves horizontal positions for zoom, search, focus and drag.
Fixed controls use viewport units so the toolbar, header and topic drawer remain
inside the device screen. These overrides are scoped to the roadmap route.
The notebook controls also override the OJ's forced white button text so labels
and icons retain contrast in both themes.

Topic links open the corresponding problem tag on CSATOJ. They do not represent
assignments, submission progress, mastery or access to private Portal lessons.

When updating the public snapshot, update all six data/SVG assets together,
their paths in the template and checksums in `source.json`. Keep the five views
(full/A/B/C/DP), list/diagram, accent-insensitive search, topic drawer, history,
keyboard, zoom/download, error retry, mobile, print and no-JavaScript fallback.

Run `node scripts/test-roadmap.mjs` with Playwright installed; set
`PLAYWRIGHT_MODULE` to an existing Playwright package if it is outside this
checkout. By default this uses installed Microsoft Edge and an isolated local
HTML fixture built from the real template; set `BASE_URL` to a local OJ preview
to verify the same behaviors in the complete Django shell. No browser download
or production write is performed. `SCREENSHOT_DIR` optionally saves QA images.
The checks include a touch-enabled 375px viewport, initial topic centering,
toolbar and drawer bounds, and search navigation to a distant topic. A template
fixture with the full shell verifies frontend integration, not Django database,
authentication, deployment or production routing behavior.
