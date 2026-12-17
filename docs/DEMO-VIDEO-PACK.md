# Demo-video pack — shot list ≤2:30, exact click path, narration (re-verified 17 Dec 2026)

**Record:** 19 Dec 2026 · **Submit close:** 21 Dec 14:59 WIB (HackerSquad form opens 18 Dec).
This file sits on branch `demo-video-pack-17dec`, stacked on PR #8's head
(`hackersquad-fields-and-count-fix`, which was still **OPEN**, base `main`, when
checked with `gh pr view 8` on 17 Dec — not merged yet). It supersedes the
16 Dec timings below where they differ.

**Honesty frame (applies to every frame):** the owner claimed the Nexus Pass
himself on 16 Dec 2026; **no agent in this thread holds a key and no live
Nexus usage is claimed here.** The default, recordable cut is the **mock
rehearsal**: deterministic, offline, $0, badged `MOCK · OFFLINE DEMO` in the
header, plus a `MOCK verdict:` banner inside every result (`app/server.py:250`,
`app/server.py:288-290`). Keep both badges in frame — never crop, blur or
narrate over them. A live cut may only be recorded after the parent wires the
key via the secure card and `scripts/nexus_smoke.py` exits 0
(`docs/NEXUS-ACTIVATION-RUNBOOK.md`); until then every number on screen is a
mock estimate, and the narration below says so out loud.

## 0. What was re-verified live on 17 Dec (fresh clone, this branch)

Fresh clone of `Klowor2002/fireworks-disagreement-engine`, checked out at
`6f8dcdc` (PR #8 head) → new stacked branch. Server booted with
`PORT=18090 python3 app/server.py` — on this sandbox 8090 is held by platform
infra (`kappu`, see `ss -ltnp`), which is why the 16 Dec rehearsal also used
18090; on the recording machine use the canonical `python3 app/server.py`
(port 8090) if it is free. Timings are localhost either way.

Browser-driven states (Capy browser tool, desktop 1440×900 and mobile
390×844 touch; system Chromium CLI as a second, in-machine equivalent —
Playwright MCP is **requested, not connected**, see final report):

| # | State | Desktop 1440×900 | Mobile 390px |
|---|---|---|---|
| 1 | Landing, badge settled | PASS — header badge `MOCK · OFFLINE DEMO`, headline + composer + 10 sample chips, empty state “The panel is seated.” | PASS — badge fits, headline wraps, chips single-column |
| 2 | Sample claim filled | PASS — Eiffel chip fills textarea, counter `39 chars` | PASS — same, wraps to 2 lines in textarea |
| 3 | Verdict of record | PASS — `Supported`, 62%, agreement 67%, “Panel minority preserved: model-c said refuted” | PASS — same card, stacked layout, auto-scrolled into view |
| 4 | Panel + dissent | PASS — model-a `supported` 83%, model-b `supported` 87%, model-c `refuted` 58% + `dissenting` tag | PASS — cards stack 1-column, model-c card highlighted |
| 5 | Adjudication | PASS — `⚖ Adjudication`, `SUPPORTED`, `model-reasoning · 62% conf.` | PASS — same, pill wraps below heading |
| 6 | Ledger | PASS — 4 calls, total `wall 166 ms`, `$0.000208` (all columns visible) | PASS with note F1 — table scrolls **inside** its card; Latency/Tokens/Cost need a horizontal swipe at 390px |
| 7 | Empty-claim guard | PASS — Convene with empty textarea shows “Paste a claim first — type or pick a sample above, then convene the panel.” focusing the textarea | (same code path, `app/server.py:274`) |
| 8 | Console errors | none (`console read level=error` → `[]` desktop + mobile) | none |

Reference frames already in this repo (verified to match the 17 Dec states):
`docs/face-audit/after-desktop-landing.png`, `after-desktop-verdict.png`,
`after-desktop-dissent.png`, `after-desktop-ledger.png`,
`after-mobile-landing.png`, `after-mobile-verdict.png`, `after-mobile-dissent.png`,
`after-mobile-ledger.png`. Fresh 17 Dec screenshots of every state above were
captured during this verification (desktop + 390px) and handed back with the
PR report; they are not committed here to avoid duplicating the face-audit set.

### Measured timings, 17 Dec (CPython 3.12.3, Linux x86_64, localhost, mock)

```
GET /            18.1ms cold, then 0.5ms / 1.1ms warm   (23,648 bytes ×3)
POST /api/verdict Eiffel   169.4 / 169.2 / 169.3 ms ×3  (supported, escalated, 4 calls, $0.000208)
POST Great Wall            68.8ms  (uncertain, no escalation, dissent model-b:refuted)
POST Goldfish              78.9ms  (refuted, no escalation, dissent model-b:uncertain)
POST Minum air es… (ID)    150.9ms (refuted, escalated, dissent model-a:supported)
CLI verdict (Eiffel)       257ms wall, exit 0
rehearsal.py --mode mock   1,457ms, exit 0  (10/10, consensus 1, splits 9, escalations 5, failed 0)
calibration.py --mode mock 1,898ms, exit 0  (16/16 classes, split 8/16, escalation 4/16)
browser chip click settle  130ms (desktop + mobile); Convene click settle 113–114ms
in-page ledger wall        166ms desktop / 168ms mobile (same run shape as POST above)
Chromium CLI cold shot     886ms desktop landing / 680ms mobile screenshot (one-time, pre-record)
```

Offline tests on this branch (re-run 17 Dec, all exit 0): `test_engine.py`
13 + `test_server.py` 1 + `test_rehearsal.py` 7 + `test_usage_proof.py` 12 +
`test_calibration.py` 9 = **42 test functions, 5/5 files pass.**

No-key Nexus probes (the fallback state, re-run 17 Dec):

```
ENGINE_MODE=nexus python3 app/cli.py --config
# → "mode":"nexus", "ready_for_nexus":false,
#   "missing_nexus_vars":["NEXUS_BASE_URL","NEXUS_API_KEY"], exit 0
ENGINE_MODE=nexus python3 app/cli.py "The Eiffel Tower was completed in 1889."
# → exit 2 in 53ms, "error: Nexus mode is not configured: set NEXUS_BASE_URL; set NEXUS_API_KEY…" (no traceback)
ENGINE_MODE=nexus python3 scripts/nexus_smoke.py "The Eiffel Tower was completed in 1889."
# → one JSON doc + error line, exit 2 in 48ms, key never printed (none set)
```

### Verified findings from this drive (no demo-blocking defect)

| # | Severity | Location | What happens | Fix / handling |
|---|---|---|---|---|
| F1 | Low — mobile ledger columns need swipe | `app/server.py:127` (`.ledger-scroll{overflow-x:auto}`) + `:132` (`table{min-width:560px}`) | At 390px the Latency/Tokens/Cost columns are off-card until a horizontal swipe **inside** the ledger; page itself does not overflow (mobile full-page shot clean), Total row wraps and stays visible | **Not fixed** (only proven demo-blocking defects get fixes). Video frame is desktop ≥1280px where all columns show; narration §2 S7 tells the presenter to swipe on mobile or stay desktop |
| F2 | Info — automation wait string | `app/server.py:87-89` (`.section-label{text-transform:uppercase}`) + `:292` (“Verdict of record”) | A browser `wait` for the literal text `Verdict of record` timed out on desktop even though the card had rendered (rendered label is CSS-uppercased `VERDICT OF RECORD`); waiting on `Panel minority preserved` settled immediately on mobile | No code change. §1 click path uses `Panel minority preserved` as the settle string — use that in any scripted re-drive |
| — | — | landing → chip → Convene → verdict → dissent → adjudication → ledger, desktop + 390px, empty guard, console | All states render as described above; no console errors; Export button enables after a verdict | No fix needed; nothing demo-blocking was proven |

## 1. Exact click path (human presenter steps; automation refs from the 17 Dec drive in brackets)

Preconditions off-camera: server running (§3), browser warm-loaded once,
badge settled (it flashes `MODE · LOADING` first — `app/server.py:167` — then
reads `MOCK · OFFLINE DEMO`, `:250`). Record desktop ≥1280×720 (verified at
1440×900); the 390px pass is a judge-phone check, not the video frame, except
for the optional S7 beat.

1. **Load** `http://127.0.0.1:8090/` (or `:18090` if 8090 is occupied — same
   app, same timings; say the port you actually used only if asked, it is not
   part of the product story). Wait until the header badge reads
   `MOCK · OFFLINE DEMO`. [wait text `MOCK`]
2. **Rest mouse on the headline** “Don't average the disagreement away.”
   (`app/server.py:173`). Do not scroll yet — landing frame must show the
   lede (“Three open-weight models verdict it independently — no shared
   context…”) and the composer.
3. **Click the sample chip** `EN The Eiffel Tower was completed in 1889.`
   — the 4th chip (`SAMPLES[3]`, `app/server.py:216`; automation ref `[e21]`
   desktop / `[e19]` mobile, accessible name `ENThe Eiffel Tower was completed in 1889.`).
   Textarea fills with the full claim and the counter reads `39 chars`
   (chip handler `app/server.py:228-229`).
   *Live-cut variant:* type/paste your own claim instead — uncut, no pre-baked
   result. Keep the Eiffel claim as the rehearsed fallback.
4. **Click the orange `Convene the panel` button** (`app/server.py:185`;
   automation ref `[e28]` desktop / `[e26]` mobile) — or press `⌘/Ctrl+Enter`
   with the textarea focused (`:232`). Button disables and its label flips to
   `Panel deliberating…`; loading line reads “Three models are reading the
   claim independently — no shared context, no peeking.” (`:276-278`). In mock
   this lasts ~0.17s — do not narrate over the spinner, cut straight to the
   rendered result. (In a live cut this hold can be seconds: `NEXUS_TIMEOUT_S`
   default 60s/attempt — hold honestly, never fake liveness.)
5. **Result auto-scrolls into view** (`out.scrollIntoView`, `:318`). Settle
   string for any scripted drive: wait for `Panel minority preserved`
   (finding F2), **not** `Verdict of record`.
6. **Slow-scroll the result top-to-bottom, in this order:** Verdict of record
   card → “The panel · independent verdicts” cards (left→right desktop,
   top→bottom mobile) → Adjudication card → Cost & latency ledger → Total row.
   Cards arrive in one render (single POST response) — narrate section by
   section over a pan, do not expect card-by-card streaming.
7. **Optional on-camera extra (10s max, only if the cut has slack):** click
   `Export verdict JSON` (now enabled, `:283`) and show the downloaded
   `disagreement-verdict.json` head — `"mode": "mock"`, `"cost_is_estimated": true`
   in the ledger. Skip it if it eats the honest-close beat.

Empty-claim guard (do **not** demo this): Convene with an empty textarea only
shows the inline hint and refocuses the field (`:274`). If you misclick it
live, the hint is on-screen for <1s of footage — keep rolling, click the chip,
continue; do not restart the take for it.

## 2. Second-by-second shot list — target 2:20, hard cap 2:30

Core beats map 1:1 onto Field 7's 90-second live cut
(`docs/HACKERSQUAD-FIELDS.md` §7); the extra time here is presenter pacing,
the honest-mock close, and the optional mobile beat. If the published rules
cap the video at ≤90s or ≤2:00, cut S6's second half and all of S7 — the
remaining beats land at ~1:30 exactly as Field 7 describes. System latency is
~0.17s of the whole 2:20 (POST 169ms); everything else is narration pace.

| Clock (dur) | Shot | Action on camera | Narration (grounded in what the UI shows — verbatim phrases in quotes) | Measured system time |
|---|---|---|---|---|
| 0:00 (15s) | S1 Landing | Static landing frame, badge settled `MOCK · OFFLINE DEMO`; mouse rests under the headline | “One model gives you one confident answer. When it's wrong, it sounds exactly the same. This engine is built so you can *see* the disagreement instead — the headline says it: ‘Don't average the disagreement away.’” | 0s (pre-loaded; warm GET ~1ms) |
| 0:15 (20s) | S2 Real input | Click Eiffel chip → textarea shows `The Eiffel Tower was completed in 1889.` / `39 chars`; click `Convene the panel`; hold through the brief loading line | “Paste any claim — English or Indonesian. I'll use a sample chip so this rehearsal is reproducible: ‘The Eiffel Tower was completed in 1889.’ Convene the panel.” | chip settle 130ms; POST 169ms |
| 0:35 (25s) | S3 Verdict of record | Result auto-scrolls to the verdict card; hold on the whole card (claim, meta line, Supported + meter, dissent line) | “Verdict of record: **Supported**. Agreement **67%**, three of three parsed, confidence range **58% to 87%** — and read the dissent line: ‘Panel minority preserved: model-c said refuted — kept on the record, not averaged away.’” Then, pointing at the top banner: “And the banner in yellow: ‘MOCK verdict: deterministic offline demo — not a live Nexus model call. Costs are estimates.’ This rehearsal cut is mock, badged as mock. Same screens will run live Nexus in the submission cut.” | included in 169ms |
| 1:00 (25s) | S4 Panel splits | Slow scroll/pan across the three cards: model-a `supported` 83% conf., model-b `supported` 87% conf., model-c `refuted` 58% conf. + amber `dissenting` tag; each card footer shows ms / tokens / est. cost | “Three models, no shared context. Model-a and model-b say supported; model-c dissents — refuted, 58 percent — and its card stays highlighted instead of being averaged into the majority. Evidence here is model-provided, not retrieved — every mock card even says ‘[mock] … replace with Nexus output.’” | included |
| 1:25 (20s) | S5 Escalation | Scroll to the `⚖ Adjudication` card; rest on the pill + `model-reasoning · 62% conf.` line | “Supported-versus-refuted is a real conflict, so a reasoning model adjudicates with all the evidence on the table: ‘[mock] escalation weighs panel evidence; dissent kept below.’ Its verdict is final — the minority stays on the record anyway. Agreement never gets escalated for show; only a split like this spends the extra call.” | escalation is 84ms of the 169ms |
| 1:45 (15s) | S6 Ledger | Scroll to `Cost & latency ledger`; hold on the header line then the Total row | “Every call priced: four calls — three panel, one adjudicator — latency and tokens per model, total **$0.000208**, wall **166 milliseconds** on this run. The header qualifies it in plain text: ‘mock · 4 calls · model-provided, not retrieved · estimates until Nexus pricing is wired.’ Mock dollars are illustrative estimates, not a bill.” | 0ms extra (same response) |
| 2:00 (10s) | S7 Honest close | Scroll back up / cut to the verdict card with the MOCK banner + header badge both in frame; still hold | “That's the whole loop — panel, split, adjudication, dissent preserved, receipt. This cut is the offline mock rehearsal at zero cost. **[Live cut only, after smoke passes:] My favorite feature about Fireworks Nexus is…** `[complete from real build-week use at recording time — never pre-scripted, never said over mock footage]`” | 0s |
| 2:10 (10s) | S8 Mobile check *(optional; cut first if rules cap length)* | Cut to a 390px-wide view (phone or resized window) of the same result: single-column cards, then swipe **inside** the ledger card | “On a judge's phone it's the same story stacked in one column — and the ledger table scrolls inside its own card, so swipe it sideways here; the total stays pinned while the cost columns slide. Desktop is where I recorded the main cut.” | 0ms extra |

Total: **2:20** (2:10 without S8). After export, measure the file
(duration/resolution) and watch the whole cut before calling it ready; if it
lands over 2:30, tighten S4/S5 pauses first — never speed-talk the S3/S7
honesty lines.

### Fallback if the Nexus key is still unwired (the expected path)

This is not a degraded plan B — it is the cut as rehearsed above:

1. **Record Variant A (mock) exactly as §2**, badge + banner in frame
   throughout. Replace only the bracketed S7 line with: “The live Nexus cut
   follows the same flow once the key is wired and the one-command smoke
   passes; until then no live Nexus usage is claimed.” Never caption mock
   footage as Nexus proof, and never state a favourite-feature line as
   experience over mock renders.
2. **Submission wording stays honest:** Demo-steps field states plainly that
   the submitted video is the mock rehearsal with no live Nexus usage claimed
   (owner's explicit call, `docs/NEXUS-ACTIVATION-RUNBOOK.md` §0/§7;
   `docs/HACKERSQUAD-FIELDS.md` Field 7 fallback). Usage-proof screenshot
   field remains `[OWNER SUPPLIES redacted dashboard screenshot …]` — agents
   hold no key and fabricate none.
3. **If the key gets wired before 19 Dec**, the live cut replaces S2–S6 with
   the same beats on a pre-observed splitting claim (≥2 of 3 rehearsals),
   badge reading `NEXUS · LIVE`, routed models named as returned by the API,
   ledger frame reconciled with the dashboard screenshot. Re-time one live
   POST before rolling: each attempt can take up to `NEXUS_TIMEOUT_S`
   (default 60s, range 1–120) plus retries — if a live POST threatens the
   2:30 cap, hold on the loading state honestly or stay on Variant A.
   `MODE · LOADING` → `NEXUS · LIVE` settle behaves like the mock flash in S1.

## 3. Recording checklist

Off-camera setup (~1 min):

```bash
python3 app/server.py                 # terminal 1 — expected: "Disagreement Engine on http://127.0.0.1:8090 mode=mock"
curl -s http://127.0.0.1:8090/health  # → {"ok": true, "mode": "mock", … "config_problems": []}
python3 app/cli.py --config           # → "mode":"mock", "ready_for_nexus":false
python3 app/cli.py "The Eiffel Tower was completed in 1889."
# → final_verdict "supported", escalated true, dissent model-c, ledger 4 calls $0.000208 (257ms on 17 Dec)
python3 scripts/rehearsal.py --mode mock    # optional off-camera: 10/10, splits 9, escalations 5 (1.46s)
python3 scripts/calibration.py --mode mock  # optional off-camera: 16/16 classes (1.90s)
```

- [ ] Fresh clone / this branch checked out; `git status` clean except ignored `history.jsonl`
- [ ] Server up on the port you will actually record; `/health` + `--config` verified **before** rolling
- [ ] Browser ≥1280×720 (1440×900 rehearsed), warm-loaded once, badge settled `MOCK · OFFLINE DEMO` (wait out `MODE · LOADING`)
- [ ] Captions on; mouse path rehearsed: chip → Convene → verdict (auto-scroll) → panel → adjudication → ledger total → back to verdict/banner
- [ ] Narration lines S3/S6/S7 read verbatim at least once — percentages, `$0.000208` and `166ms` are from the 17 Dec run; if your run differs, say *your* on-screen numbers, not these
- [ ] Whole cut watched; file duration measured ≤2:30 and resolution ≥1280×720 before calling it ready
- [ ] Mobile 390px spot-check done separately (single-column, ledger swipes inside its card — F1); not filmed unless S8 is in
- [ ] Live-cut additions (§2 fallback step 3) only after: smoke exit 0, `--config → ready_for_nexus: true`, live POST timed, split claim observed 2/3, dashboard proof reconciles with the ledger frame
- [ ] Submitting the mock cut = state plainly that no live Nexus usage is claimed; demo-video URL and usage-proof fields stay `[PLACEHOLDER …]` until the real file/screenshot exist (`docs/HACKERSQUAD-FIELDS.md`)

## Submission fields — draft (grounded in code; owner fills brackets at submit)

**Title (paste):** Disagreement Engine — verdicts that keep the dissent

**Tagline / one-liner (paste):** Paste any claim. Three open-weight models
verdict it independently via Fireworks Nexus; splits escalate to a reasoning
adjudicator, the dissent stays on the record, and every call lands in a
cost/latency ledger.

**Description (paste-ready):** One model gives you one confident answer —
right or wrong, it sounds the same, and majority-vote ensembles hide that by
averaging disagreement away. This engine makes disagreement the product
surface: a 3-model panel verdicts with no shared context
(`app/engine.py` `run_panel`, fixed-JSON `{verdict, confidence, evidence,
source_hint}` per model); agreement + an explicit dissent list are shown;
only a supported-vs-refuted conflict (including 1-1-1) escalates to a
reasoning adjudicator with all panel evidence, while unanimous and
2+1-uncertain panels spend no adjudicator call; every call lands in an
on-screen per-model ledger (latency, tokens in/out from API `usage` or `—`
when absent, routed model as returned or `not_returned`, estimated cost with
`cost_is_estimated: true` until dashboard pricing is wired). Confidence is
shown per model and as a range, never averaged across models. English and
Indonesian claims accepted. Cold-clone default is deterministic offline mock
(badged `MOCK` in UI/API/CLI/results) so judges can run the demo shape at $0
with no key; live mode is env-wired Nexus (`ENGINE_MODE=nexus`,
`NEXUS_BASE_URL`, `NEXUS_API_KEY`, `NEXUS_MODELS`, `NEXUS_ESCALATION_MODEL` —
placeholders only in `.env.example`, no secret in the repo).

**Tech (paste):** Python 3 stdlib only, zero dependencies (`app/server.py`
docstring: "Stdlib-only server: one page + POST /api/verdict. No deps, no
accounts"); ThreadingHTTPServer on 127.0.0.1; vanilla HTML/CSS/JS single-page
tribunal UI; CLI (`app/cli.py`: verdict / `--config` / `--history` / `--ledger`);
local append-only `history.jsonl` (gitignored); rehearsal + calibration
harnesses (`scripts/rehearsal.py`, `scripts/calibration.py`,
`scripts/nexus_smoke.py`); 42 offline tests across 5 files; Fireworks Nexus
(OpenAI-compatible base) in live mode — unconfigured in this repo until the
owner's claimed pass is wired by the parent (see runbook).

**Novelty (paste):** (1) Dissent is a first-class surface — minority verdicts
stay on the record next to the final call instead of being averaged away.
(2) Escalation is disagreement-triggered and spend-aware: no adjudicator call
unless supported and refuted actually collide. (3) The truth-check is priced
on screen per call, with honest `null` tokens/routed-model handling instead
of fabricated zeros. (4) Independent no-shared-context panel + preserved
minority makes split claims legible at a glance, in English or Indonesian.

**Honest limitations (paste short form; full text `docs/SUBMISSION-PACK.md` §6):**
evidence is model-provided, not retrieved (URLs stripped); confidence is
uncalibrated and not comparable across models; the adjudicator sees panel
verdicts (anchoring risk, mitigated — not cured — by preserved dissent);
costs are estimates until Nexus pricing is wired; mock mode proves flow
shape only, never a measured split rate (mock calibration: 16/16 class
matches by construction, split 8/16, escalation 4/16).

**Owner-filled fields (do not invent):**
- Demo video URL: `[ADD AFTER RECORDING]`
- Private Nexus usage proof: `[OWNER SUPPLIES redacted dashboard screenshot —
  registered account, panel+escalation models, build-window usage; agents
  hold no key and claim no live usage]`
- Prior-work + AI-assistance disclosure: `[CONFIRM VERBATIM per
  docs/SUBMISSION-PACK.md §4 before submitting]`
- Favorite-feature line: `[COMPLETE FROM REAL NEXUS USE AT RECORDING TIME]`

## README first-screen check — PASS (re-checked 17 Dec, no edit needed)

Top of `README.md`: title → intro → cold-clone MOCK honesty blockquote (every
badge location stated before any command) → How it works (panel / agreement /
escalation / ledger) → Run commands needing no installs. No stale counts on
the first screen (test files named without numbers). Unchanged from the
16 Dec check; no README edit in this PR.
