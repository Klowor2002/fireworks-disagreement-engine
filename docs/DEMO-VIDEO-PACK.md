# Demo-video pack — shot list, rehearsal timings, submission fields (16 Dec 2026)

**Honesty frame (applies to the whole pack):** the owner claimed the Nexus
Pass himself on 16 Dec 2026; **no agent in this thread holds a key and no live
Nexus usage is claimed here.** Variant A (mock) below was rehearsed live in
this session with measured timings. Variant B (live Nexus) is rehearsed only
as far as the no-key pending state allows; its live timings are explicitly
*unmeasured* and must be measured after the parent wires the key via the
secure card and `scripts/nexus_smoke.py` exits 0 (`docs/NEXUS-ACTIVATION-RUNBOOK.md`).
Mock is badged `MOCK · OFFLINE DEMO` in the header, the result banner and every
JSON/ledger field — keep that visible in Variant A; never cut it out.

Canonical commands use the default port 8090. This rehearsal ran the same
code on `PORT=18090` (18091 for the Nexus-mode probe) because port 8090 was
occupied by sandbox platform infra on the rehearsal machine; timings are
localhost either way. Fresh numbers supersede the 15–16 Dec table in
`docs/DEMO-PLAN.md` where they differ. Page size moved again with the 17 Dec
hostile-judge audit fixes (`app/server.py` gained the confidence-basis label,
the verdict-of-record dissent wording and the mock routed-column disclosure):
**24,884 bytes**, measured `len(server.PAGE.encode())` on 17 Dec. Earlier
counts in this file (23,648B) and in `docs/DEMO-PLAN.md` (22,737B) are dated
measurements of the page as it was then — re-measure on the recording machine
instead of quoting any of them.

## 0. Pre-record setup (off-camera, ~1 min)

```bash
# terminal 1 — server (expected stdout: "Disagreement Engine on http://127.0.0.1:8090 mode=mock")
python3 app/server.py
# terminal 2 — verify, before recording
curl -s http://127.0.0.1:8090/health
python3 app/cli.py --config
python3 app/cli.py "The Eiffel Tower was completed in 1889."
python3 scripts/rehearsal.py --mode mock        # optional: 10-claim splits table
python3 scripts/calibration.py --mode mock      # optional: 16/16, split 8/16 gate
```

Pre-record browser rules: open the page and **wait for the badge to settle**
(it now reads `MODE · LOADING` first, then the real mode — F6 in
`docs/FACE-AUDIT.md`); warm-load once (rehearsal: browser launch→loaded
878ms on a warm machine; allow ~4s on a cold one). Record ≥1280×720 desktop;
the mobile face is for judges' phones, not the video frame.

## Variant A — mock rehearsal cut (rehearsed live 16 Dec, post-fix)

System timings measured this session (CPython 3.12.3, Linux x86_64, localhost):
`GET /` 0.6ms ×3 (23,648B at the time, warm — now 24,884B after the 17 Dec
audit fixes); `POST /api/verdict` Eiffel **168ms ×3**
(panel + escalation in one response); CLI verdict **0.23–0.24s ×3**;
rehearsal harness (10 claims) **1.43s**; calibration harness (16 claims)
**1.90s**; browser chip→textarea **85ms**, click→everything-rendered **264ms**
(badge `MOCK · OFFLINE DEMO`, MOCK banner, `model-c said refuted` dissent,
adjudication card and 4-call ledger all present; final verdict `supported`).

| Clock | Shot | Action / command on camera | Say (script) | Measured system time |
|---|---|---|---|---|
| 0:00 (10s) | S1 Landing, badge settled | Static landing frame; mouse rests on headline | "One model gives you one confident answer. When it's wrong, it sounds exactly the same." | 0s (pre-loaded) |
| 0:10 (15s) | S2 Real input | Click the **Eiffel Tower** sample chip, then "Convene the panel" (or type a claim live) | "Paste any claim — watch, I'll run the identical flow live on Nexus for the submission cut." | chip fill 85ms; click→render 264ms |
| 0:25 (25s) | S3 Panel splits | Slow scroll over the three verdict cards (they arrive in **one** render — narrate section by section, do not expect card-by-card streaming) | Narrate each verdict + confidence; point at the header badge: "Rehearsal backend — hash-seeded, offline, $0. The badge says so." | POST 168ms total fits easily |
| 0:50 (20s) | S4 Escalation + dissent | Scroll to Adjudication card, then back up to the dissent line | "Supported-versus-refuted summons the adjudicator — and the minority verdict stays on the record. We don't average the disagreement away." | included in the 168ms |
| 1:10 (10s) | S5 Ledger | Scroll to the ledger table; hold on the total row | "Every call priced: latency, tokens, estimated cost. In mock these are illustrative estimates — the UI says so." | 0ms extra (same response) |
| 1:20 (10s) | S6 Honest close | Hold on verdict of record + MOCK banner | "This cut is the mock rehearsal, badged as such. The submission cut runs the same flow on live Nexus." `[Variant A never states a Nexus favourite-feature line as experience]` | 0s |

Reference frames for framing: `docs/face-audit/after-desktop-landing.png`,
`after-desktop-verdict.png`, `after-desktop-dissent.png`, `after-desktop-ledger.png`.

## Variant B — live Nexus cut (record only after wiring; pending-key rehearsal done)

Preconditions (all must hold; runbook `docs/NEXUS-ACTIVATION-RUNBOOK.md` §0–§6):
owner claimed pass 16 Dec (done, owner step); parent wired key from secure
card into local env only (never committed); smoke passes; a demo claim
observed to split in ≥2 of 3 live rehearsals; ledger frame reconcilable with
the private dashboard proof screenshot (owner-supplied, redacted).

Pending-key rehearsal actually run this session (no key present):

```bash
ENGINE_MODE=nexus python3 app/cli.py --config
# → "mode":"nexus", "ready_for_nexus":false,
#   "missing_nexus_vars":["NEXUS_BASE_URL","NEXUS_API_KEY"], exit 0
ENGINE_MODE=nexus python3 app/cli.py "The Eiffel Tower was completed in 1889."
# → exit 2, "error: Nexus mode is not configured: set NEXUS_BASE_URL; set NEXUS_API_KEY…" (no traceback)
ENGINE_MODE=nexus python3 scripts/nexus_smoke.py "The Eiffel Tower was completed in 1889."
# → one JSON doc + error line, exit 2 in 0.04s, key never printed (none set)
```

| Clock | Shot | Action | Say | Timing status |
|---|---|---|---|---|
| 0:00 (10s) | S1 Landing, `NEXUS · LIVE` badge | Wait for badge settle before rolling (now flash-safe: `MODE · LOADING` → `NEXUS · LIVE`) | Same problem line as Variant A | **Unmeasured live** — measure badge settle after wiring |
| 0:10 (15s) | S2 Live input, uncut | Type/paste the pre-observed splitting claim on camera (EN or ID) | "No pre-baked result — this input is happening now." | Presenter-paced |
| 0:25 (25s) | S3 Panel cards | Narrate verdicts, confidences, routed models as returned by the API | Name routed models on screen (they must match the dashboard proof) | **Unmeasured live** — each attempt can take up to `NEXUS_TIMEOUT_S` (default 60s, range 1–120) plus retries; time one live POST before recording and pick the claim/beat accordingly. If slow, hold on the loading state honestly — never fake liveness or timing |
| 0:50 (20s) | S4 Escalation + dissent | Adjudication card; dissent still visible | "We don't average away the disagreement, we show it." | Unmeasured live |
| 1:10 (10s) | S5 Ledger | Per-model latency/tokens/cost + total; this frame must match the dashboard screenshot | "Every call priced" + costs-are-estimates caveat until dashboard pricing is wired | Unmeasured live |
| 1:20 (10s) | S6 Close | Verdict of record | "My favorite feature about Fireworks Nexus is…" `[COMPLETE FROM REAL BUILD-WEEK EXPERIENCE ONLY — do not pre-script before live use]` | — |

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
shown per model and as a range; the verdict card's headline number is the
mean of the majority-side panel confidences when no escalation fired and the
adjudicator's own confidence when it did, labelled on the card and never
presented as accuracy. English and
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

## README first-screen check — PASS (no edit needed)

Checked the rendered top of `README.md` (title → intro → mock honesty box →
How it works → Run): buildathon/deadline context in the first lines; what it
does and the Nexus-is-load-bearing claim immediately; the cold-clone MOCK
default with every badge location stated in a blockquote right after the
intro (before any command); the 4-step panel/escalation/ledger explanation
before Run; copy-paste run commands needing no installs; estimates qualified
in the same first paragraph ("estimated cents; see the ledger notes") and
again in the status box. No stale counts on the first screen (test files are
named without numbers). The Status/honesty box sits below Run — acceptable:
the first screen already carries the honesty load. No README change made.

## Recording checklist

- [ ] Variant A: server up, badge settled `MOCK · OFFLINE DEMO`, warm-loaded, ≥1280×720, captions on
- [ ] Watch the whole cut; measure file duration/resolution before calling it ready
- [ ] Variant B only after: smoke exit 0, `--config` → `ready_for_nexus: true`, live POST timed, split claim observed 2/3 runs, dashboard proof reconciles with the ledger frame
- [ ] Submitting Variant A without live proof = state plainly that no live Nexus usage is claimed (owner's explicit call, runbook §0/§7) — never present mock as Nexus proof
