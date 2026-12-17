# Judge-face audit — 16 Dec 2026 (stacked on `merge-order-nexus-verify`)

**Verdict: desktop face passes at the premium bar; mobile had one
judge-blocking defect (ledger clipped) plus four smaller proven state/overflow
defects. All six proven defects below are fixed in this branch with
before/after browser screenshots. No unproven aesthetic changes were made.**

Method (real browser, not HTML reading): Playwright-core + system Chromium
driving the real `app/server.py` UI at desktop 1280×900 and mobile 390×844
(`isMobile`), mock mode for the panel flows plus a Nexus-mode (not-configured)
server for the badge check. Flows exercised: landing/empty state, empty-claim
submit, sample-chip verdict (Eiffel Tower: 2 supported / 1 refuted, escalated),
dissent card, adjudication, ledger (incl. scrolled-to-end on mobile), loading
state (route delayed 1.8s), panel-error state (route aborted), config-fail
state (`/api/config` aborted), long-unbroken-token claim (531 chars), and the
mode badge during a delayed `/api/config` on a Nexus-mode server. Overflow was
measured in-page (`scrollWidth` vs viewport, element bounds), not eyeballed.
No console/page errors were observed in any run. Screenshots:
`docs/face-audit/before-*` / `after-*` (the four `before-landing`/`after-*`
files without a viewport prefix are the earlier PR #1 pass, retained).
The sandbox port 8090 was occupied by platform infra, so rehearsal servers
ran on 18090/18091; the app itself is unchanged by that.

## Findings (verified, fixed)

### F1 — High · `app/server.py:125,129-135` (pre-fix) · mobile ledger columns clipped off-screen
- **Scenario:** judge opens the verdict on a 390px phone and scrolls to the
  cost/latency ledger — the product's receipt. The 6-column table rendered
  **607px wide inside the 342px ledger container** (`overflow:hidden`, no
  scroll wrapper, legacy 20px cell padding): Latency, Tokens and Cost columns
  landed at right=437–632 against a 390px viewport and were cut off with no
  way to reach them. The total cost was invisible on mobile.
- **Evidence:** `before-mobile-ledger.png` (only Model/Routed/Attempts
  visible, `LAT…` cut at the edge); measured tableW 607 / ledgerW 342 / vw 390.
- **Fix:** table wrapped in `.ledger-scroll{overflow-x:auto}` (`:127`, template
  `:313`), `table{min-width:560px}` (`:132`), mobile cell padding 20px→12px
  (`:154`). Desktop unchanged (970px table, no scroll).
- **After:** page `scrollWidth == vw == 390`, no page-level overflow;
  `after-mobile-ledger.png` shows the cut `LAT…` header signalling a sideways
  scroll, `after-mobile-ledger-scrolled-end.png` shows Latency/Tokens/Cost and
  the $0.000208 total reached by swiping (scrollW 560 / clientW 340).

### F2 — Medium · `app/server.py:93-94` (pre-fix) · long unbroken claim token breaks the whole page
- **Scenario:** judge pastes a viral claim containing a long unbroken token
  (URL/hashtag/run-on word, no spaces). `.final .claim` had `min-width:260px`
  and no wrap rule, so the verdict-of-record `<q>` rendered as **one 3,256px
  line**; document `scrollWidth` 3303 at a 390px viewport — the entire page
  became horizontally scrollable garbage.
- **Evidence:** `before-mobile-longclaim.png` (3303×3409 full-page capture;
  claim line runs off the right edge).
- **Fix:** `.final .claim{min-width:0}` plus
  `.final .claim q,.evidence,.escalation p{overflow-wrap:anywhere}` (`:93-94`).
- **After:** qRight 342 ≤ 390, `scrollWidth == 390`, claim wraps inside the
  verdict card (`after-mobile-longclaim.png`).

### F3 — Medium · `app/server.py:251` (pre-fix `loadConfig` catch) · config failure leaves a blank results area
- **Scenario:** `/api/config` fails (server mid-restart, proxy hiccup). The
  catch updated the badge/footer but rendered nothing into `#out`: a large
  blank gap between the steps and the footer reads as "still loading forever".
- **Evidence:** `before-desktop-config-fail.png` (`#out` text empty); badge
  correctly read `MODE UNKNOWN` but the main area said nothing.
- **Fix:** on config failure with no result yet, render an explicit error in
  `#out` ("Mode unknown — configuration could not be loaded… Reload the page")
  (`:255`). A loaded verdict is never wiped by this path (`!lastResult` guard).
- **After:** `after-desktop-config-fail.png` shows the error block in place.

### F4 — Medium · `app/server.py:269-270` (pre-fix `run()`) · empty-claim submit is silent
- **Scenario:** judge clicks "Convene the panel" with an empty textarea. Code
  only refocused the field: no message, the button/area look unchanged, reads
  as a dead button next to the demo's main action.
- **Evidence:** automated click left `#out` text, button label and page state
  identical (only `document.activeElement` changed).
- **Fix:** persistent inline hint under the textarea
  (`<p class=hint id=hint role=alert>` `:182`, shown `:274`, hidden on input
  `:230` and on a valid submit), textarea `aria-describedby=hint`. A previous
  verdict on screen is not destroyed by an empty click.
- **After:** `after-mobile-empty-hint.png` / `after-desktop-empty-hint.png`
  show "Paste a claim first — type or pick a sample above…" under the field.

### F5 — Low-Medium · `app/server.py:278,314` (pre-fix) · stale Export stays live after a failed run
- **Scenario:** a successful verdict enables "Export verdict JSON"; a
  following run fails ("Panel could not convene"). The error replaced the
  result on screen but Export stayed enabled and `lastResult` still held the
  old verdict — downloading it under an error banner exports a stale record
  that contradicts the screen.
- **Evidence:** aborted-route run reached the error state with
  `exportEnabled: true` (`before-desktop-error-stale-export.png`, button lit).
- **Fix:** disable Export at submit and clear `lastResult` + disable Export in
  the catch (`:275`, `:319`); success re-enables it (unchanged).
- **After:** same aborted-route run now reports `exportEnabled: false`;
  `after-desktop-error.png` shows the greyed button plus a retry hint.

### F6 — Low · `app/server.py:164` (pre-fix static badge) · badge pre-claims MOCK on a Nexus-mode server
- **Scenario:** on a live Nexus server the static HTML badge read
  `MOCK · OFFLINE DEMO` until `/api/config` resolved. Locally that is ~100ms,
  but on a slow first load — or the first frame of a Variant B (live) demo
  recording — the badge mislabels a live server as mock.
- **Evidence:** Nexus-mode server with `/api/config` delayed 2.5s: badge read
  `MOCK · OFFLINE DEMO` during the delay, then `NEXUS NOT CONFIGURED`
  (`before-nexus-badge-flash.png`).
- **Fix:** static badge now reads `MODE · LOADING` (`:167`) and claims a mode
  only once config resolves (JS mapping unchanged: mock / Nexus-not-configured
  / Nexus-live / config-error). `tests/test_server.py:44-51` updated to assert
  the neutral initial badge *and* that the mock label still exists in the JS
  mapping; the `noscript` copy already explains the mock default.
- **After:** same delayed-config probe reads `MODE · LOADING` during the
  delay, then `NEXUS NOT CONFIGURED` (`after-nexus-badge-flash.png`).

## Verified passes (no defect, no change made)

- **Desktop landing + verdict hierarchy:** hero → composer → steps → verdict
  of record → panel cards → adjudication → ledger reads cleanly at 1280px;
  mode badge `MOCK · OFFLINE DEMO`, per-result MOCK banner, dissent line and
  `model-c said refuted` all present (`before/after-desktop-verdict.png`
  identical in structure).
- **Mobile landing/panel/dissent/escalation:** 390px stacking works; verdict
  word, confidence meters, dissent highlight (`is-dissent` border + label) and
  adjudication card all wrap without page overflow (`scrollWidth == 390` on
  landing and verdict, before F1's in-container table clip).
- **Empty state (normal load):** three-seat "The panel is seated" block
  renders from `/api/config` panel models.
- **Loading state:** spinner copy + disabled "Panel deliberating…" button
  (`after-desktop-loading.png`); unchanged by this branch.
- **Mode badge after config resolves:** mock / `NEXUS NOT CONFIGURED` /
  `NEXUS · LIVE` / `CONFIG ERROR` mapping and the honesty footer are correct;
  only the pre-resolution claim (F6) was wrong.
- **Desktop ledger:** all six columns + total fit at 1280px before and after.
- **Header on mobile:** wordmark wraps to two lines beside the badge — cramped
  but no overflow/clipping measured; left as-is (unproven aesthetic).
- **Sample chips:** ellipsis truncation with full text in `title` and exact
  fill on click (verified value equality) — intentional, unchanged.

## Screenshots index (`docs/face-audit/`)

| Surface | Before | After |
|---|---|---|
| Desktop landing (1280) | `before-desktop-landing.png` | `after-desktop-landing.png` |
| Mobile landing (390) | `before-mobile-landing.png` | `after-mobile-landing.png` |
| Desktop verdict result | `before-desktop-verdict.png` | `after-desktop-verdict.png` |
| Mobile verdict result | `before-mobile-verdict.png` | `after-mobile-verdict.png` |
| Dissent (verdict-of-record block) | `before-desktop-dissent.png` | `after-desktop-dissent.png`, `after-mobile-dissent.png` |
| Ledger desktop | (same in before-desktop-verdict) | `after-desktop-ledger.png` |
| Ledger mobile (F1) | `before-mobile-ledger.png` | `after-mobile-ledger.png` + `after-mobile-ledger-scrolled-end.png` |
| Long-token claim (F2) | `before-mobile-longclaim.png` | `after-mobile-longclaim.png` |
| Config-fail state (F3) | `before-desktop-config-fail.png` | `after-desktop-config-fail.png` |
| Empty-claim hint (F4) | — (silent; no visible state) | `after-mobile-empty-hint.png`, `after-desktop-empty-hint.png` |
| Error state (F5) | `before-desktop-error-stale-export.png` | `after-desktop-error.png` |
| Badge flash, Nexus server (F6) | `before-nexus-badge-flash.png` | `after-nexus-badge-flash.png` |
| Loading state | (same) | `after-desktop-loading.png` |

## Tests after the fix

Exact commands and counts are in the PR body / demo pack; summary: all five
test files pass, 35 test functions (13 engine + 1 server + 3 rehearsal +
12 usage-proof + 6 calibration), calibration mock 16/16 split 8/16.
