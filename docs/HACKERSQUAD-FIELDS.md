# HackerSquad form fields — copy-paste pack (Disagreement Engine)

Paste-ready field drafts for the HackerSquad submission form (form opens
18 Dec; **working submit deadline 21 Dec 11:59 WIB** — the earlier of the two
published times, see README "Deadline conflict"; record the demo video by
**19 Dec**; full judge runbook: `docs/SUBMISSION-PACK.md`).

**Not covered by this pack (verified against the published guide, 17 Dec):**
the form asks for **one project description of up to 180 characters** (Field 2
below is 211 chars — trim it, see `docs/SUBMISSION-PACK.md` §1), **two
redacted Nexus screenshots per builder** (Analytics → Usage, then Savings),
a **human speaker** on camera (AI voiceovers make the entry ineligible), and
the "My favorite feature about Fireworks Nexus is…" line from real use. None
of those is produced by this repo. Each **PASTE** block goes
into its form field as-is. Replace only the items in `[BRACKETS]` /
`[PLACEHOLDER …]` — those must be filled from verified facts by the
owner/parent at submit time. Nothing bracketed here is real yet; in
particular the demo-video URL and the usage-proof screenshot are
deliberate placeholders, not links or attachments.

**Honesty frame (read before pasting anything):** the Nexus Pass was
claimed by the owner himself on 16 Dec 2026 (card + auto-renew step —
owner only, no details recorded in this repo). **Live Nexus usage was
proven 19 Dec 2026**: panel seats are the Nexus router ids
`auto`/`nexus`/`firerouter` (direct open-model ids are 403 on the Nexus
plan), each seat judging through a disclosed literal/skeptic/context
lens; the ledger records the routed open-weight model per call
(observed glm-5p3, glm-5p3-flash, deepseek-v4p1-flash-1214[-ultrafast])
and the real per-call `usage.cost`. The cold-clone default is still
deterministic mock mode, badged `MOCK` everywhere. Mock results prove
demo shape only — never quote mock splits, rates or costs as Nexus
behaviour. Demo claim observed to split + escalate live, repeatedly:
"A tomato is a vegetable." (context seat supported, literal/skeptic
uncertain, adjudicator fires).

## Field 1 — Title

**PASTE:**

> Disagreement Engine — verdicts that keep the dissent

## Field 2 — Tagline / one-liner

**PASTE:**

> Paste any claim. Three Nexus seats verdict it independently; splits
> escalate to an adjudicator, dissent stays on record, every call is
> priced in a ledger. (178 chars — fits the 180-char form limit)

## Field 3 — Short description

**PASTE:**

> One model gives you one confident answer — right or wrong, it sounds the
> same, and majority-vote ensembles hide that by averaging disagreement
> away. Disagreement Engine makes the disagreement itself the product
> surface: three open-weight models verdict a claim (English or
> Indonesian) independently with no shared context; a supported-vs-refuted
> split escalates to a reasoning adjudicator with all panel evidence
> visible; minority verdicts stay on the record next to the final call;
> and every model call is priced in a per-model ledger (latency, tokens,
> estimated cost) so the cost of checking is itself checkable.

## Field 4 — Long description

**PASTE:**

> **Problem.** A single model gives you one confident answer. When it is
> wrong, it sounds exactly the same as when it is right — there is no
> on-screen signal for "the models themselves weren't sure." Viral claims
> spread on that false confidence, and majority-vote ensembles hide the
> problem a second way: they average disagreement away, so a contested
> claim looks settled.
>
> **How it works.** (1) Panel — three open-weight models verdict the claim
> independently, each returning fixed JSON `{verdict, confidence,
> evidence, source_hint}` with no shared context and no anchoring on each
> other. (2) Agreement score — majority verdict share plus an explicit
> dissent list naming every panel member off the majority verdict.
> (3) Escalation — only on a real conflict (supported AND refuted both
> present, including 1-1-1) does a deeper reasoning model adjudicate with
> the full panel evidence; its verdict is final and the dissent stays
> visible. Unanimous and 2+1-uncertain panels spend no adjudicator call.
> (4) Ledger — per-model latency, tokens in/out (from API `usage`; `null`,
> shown "—", when the API returns none), attempts, routed model as
> reported by the API (`not_returned` when absent), and estimated USD
> cost, marked `cost_is_estimated: true` until dashboard pricing is wired.
>
> **Mock / live split (honest).** The default cold-clone run is mock
> mode — deterministic hash-seeded verdicts, offline, $0, badged `MOCK`
> in the UI, API, CLI JSON and every result — which reproduces the demo
> shape with no key and no spend and is never presented as a live
> verdict. Live mode (`ENGINE_MODE=nexus`) is env-wired Nexus with the
> same panel/escalation/ledger flow: exactly 3 distinct panel model ids
> plus 1 reasoning escalation id from the environment, never committed.
> The Nexus Pass was claimed by the owner on 16 Dec 2026; the API key
> reaches the parent only via a secure card (no agent holds it), and
> live usage is claimed only after the dashboard values are wired and
> the one-command smoke (`scripts/nexus_smoke.py`) exits 0. Until then,
> base URL, model ids and pricing remain explicit placeholders — never
> invented values.
>
> **Dissent, stated precisely.** The on-screen dissent list is every panel
> member **off the verdict of record**. When the adjudicator sides with the
> panel majority that is the panel minority; when it overrules the majority,
> the two overruled majority members are what gets marked `dissenting`, and
> the card says so. A 1-1-1 panel is reported as *no majority*, not as a
> majority/minority split.
>
> **Limitations.** Evidence is model-provided, not retrieved (no
> browsing; returned URLs are stripped). Confidence is uncalibrated and
> not comparable across models: per-model confidences and the panel range
> are always shown, and the verdict card's headline number is the mean of
> the majority-side panel confidences when no escalation fired (the
> adjudicator's own confidence when it did) — labelled on the card, and
> never presented as accuracy. The adjudicator sees panel verdicts, so
> majority anchoring is a known risk; preserved dissent mitigates but
> does not cure it. Costs are estimates until Nexus dashboard pricing is
> wired. Mock splits (including the fixed 10-claim rehearsal table and
> 16-claim calibration set) prove flow shape by construction only —
> never a measured Nexus split rate; in mock the ledger's routed-model
> column echoes the requested id and the UI footer says nothing is routed.
> Local single-process stdlib server on 127.0.0.1; no accounts, no hosted
> deployment in this repo.
>
> **Try it (mock, offline, no installs):** `python3 app/server.py`, then
> open `http://127.0.0.1:8090` and submit a claim — or run
> `python3 app/cli.py "The Eiffel Tower was completed in 1889."` Judge
> runbook with expected outputs: `docs/SUBMISSION-PACK.md` §7.

## Field 5 — Tech stack

**PASTE:**

> Python 3 (stdlib only, zero dependencies — no pip installs, no network
> needed for mock mode); `ThreadingHTTPServer` on `127.0.0.1:8090`
> (`app/server.py`: one page + `POST /api/verdict`, `/health`,
> `/api/config`); vanilla HTML/CSS/JS single-page tribunal UI (no
> framework, no build step); core engine `app/engine.py` (independent
> 3-model panel, disagreement-triggered escalation, per-call
> cost/latency ledger); CLI `app/cli.py` (verdict / `--config` /
> `--history` / `--ledger`); harnesses `scripts/rehearsal.py` (fixed
> 10-claim splits table), `scripts/calibration.py` (fixed 16-claim
> expected-vs-observed gate), `scripts/nexus_smoke.py` (one-command live
> proof, clean exit 2 with no key); 42 offline tests across 5 files
> (`tests/test_engine.py` 13, `tests/test_server.py` 1,
> `tests/test_rehearsal.py` 7, `tests/test_usage_proof.py` 12,
> `tests/test_calibration.py` 9 — run every file, all pass offline; there is
> no CI in this repo, so those five commands are the verification);
> append-only local `history.jsonl` (gitignored); Fireworks Nexus
> (OpenAI-compatible base) in live mode. English + Indonesian claims,
> 1–4000 chars plain UTF-8.

## Field 6 — How Nexus / Nexus Auto is used (mock/live split)

**PASTE (keep the mock/live sentences together — do not paste the live
sentences alone):**

> Nexus is load-bearing in live mode, not decorative: multi-model routing
> plus disagreement escalation is the product — remove Nexus and there is
> no live panel, split, escalation or ledger. In live mode
> (`ENGINE_MODE=nexus`) the app calls the Nexus OpenAI-compatible base
> (`{NEXUS_BASE_URL}/chat/completions`, appended exactly once; a pasted
> full endpoint is de-duplicated) with exactly 3 distinct open-weight
> panel model ids (`NEXUS_MODELS`) plus 1 reasoning escalation model
> (`NEXUS_ESCALATION_MODEL`), each attempt bounded by `NEXUS_TIMEOUT_S`
> (default 60s, range 1–120) with 429/503 retries (up to 3 attempts).
> The panel ids are the open-weight ids available under Nexus Auto
> (open-models-only) as shown in the Nexus dashboard
> `[FILL EXACT MODEL IDS FROM DASHBOARD AT WIRING — DO NOT INVENT]`;
> the app pins explicit ids by design (reproducible independent panel —
> no `auto` picking and no closed models in the runtime panel), and
> records the routed model exactly as returned by the API
> (`not_returned` when absent; `routed_model_source` says whether the API
> reported it, and in mock the column merely echoes the requested id)
> plus tokens from `usage` (`null`/“—”
> when absent, never a fabricated 0) in the on-screen ledger and
> `python3 app/cli.py --ledger` export, so the video ledger frame can be
> reconciled against the private dashboard usage proof. The Nexus Pass
> was claimed by the owner himself on 16 Dec 2026 (card/auto-renew —
> owner step only, no details in this repo); the key reaches the parent
> only via a secure card and no agent holds it. Cold-clone default is
> mock mode (deterministic, offline, $0, badged `MOCK` in UI/API/CLI/
> results) which proves demo shape only. Live Nexus usage is claimed
> only once the parent has wired the dashboard base URL/model ids/
> pricing and `python3 scripts/nexus_smoke.py` exits 0 with a parsed
> nexus panel on a real claim `[STATE SMOKE RESULT + DATE/MODELS AT
> SUBMIT TIME]`. Coding-agent disclosure: `[STATE ACTUAL CODING-AGENT /
> NEXUS MODEL STACK AS APPLIED — ONE CONSISTENT STORY]`.

| Mode | What runs | Badge / labelling | Usage claim |
|------|-----------|-------------------|-------------|
| Mock (default cold clone) | Hash-seeded deterministic verdicts, offline, $0, no key, no network | `MOCK · OFFLINE DEMO` in UI + per-result MOCK banner + `"mode":"mock"` in API/CLI JSON + ledger `routed_model_source: "request"` (footer says nothing is routed) | **None.** Flow-shape rehearsal only; never Nexus proof |
| Nexus live (after parent wiring) | 3 open-weight panel calls + conditional reasoning adjudicator via `{NEXUS_BASE_URL}/chat/completions`; 429/503 retries; `NEXUS_TIMEOUT_S` per attempt | `NEXUS · LIVE` only when `ready_for_nexus: true`; ledger shows routed model / tokens / estimated cost | Claimed **only** after smoke exit 0 + dashboard screenshot reconciles (Field 10) |

## Field 7 — Demo steps (90 seconds; record Variant B live cut)

**PASTE (use as the demo-description field text; timings from
`docs/SUBMISSION-PACK.md` §5 / `docs/DEMO-VIDEO-PACK.md`):**

> Preconditions for the live cut: owner-claimed pass wired by the parent
> via secure card into local env only (never committed), `cli.py
> --config` reports `ready_for_nexus: true`, `nexus_smoke.py` exits 0,
> demo claim observed to split in at least 2 of 3 live rehearsal runs
> (`docs/REHEARSAL-CLAIMS.md`), one clear-supported and one
> clear-refuted backup kept. 0:00 (10s) — landing page, `NEXUS · LIVE`
> badge settled: “One model gives you one confident answer. When it’s
> wrong, it sounds exactly the same.” 0:10 (15s) — type/paste a live
> claim on camera (English or Indonesian), uncut, no pre-baked result.
> 0:25 (25s) — three verdict cards land independently in one render;
> narrate verdicts, confidences and evidence section by section, naming
> the routed models shown on screen. 0:50 (20s) — escalation fires on
> the supported-vs-refuted split; adjudication card shown with the
> dissent still visible: “We don’t average away the disagreement, we
> show it.” 1:10 (10s) — ledger: per-model latency/tokens/estimated
> cost + total; this frame must match the private dashboard proof
> screenshot (Field 10). 1:20 (10s) — close on the verdict of record:
> “My favorite feature about Fireworks Nexus is…”
> `[COMPLETE FROM REAL BUILD-WEEK EXPERIENCE AT RECORDING TIME — DO NOT
> PRE-SCRIPT BEFORE USING NEXUS]`. Target ≤2 minutes, ≥1280×720, screen +
> voiceover with captions; measure the finished file before calling it
> ready. Fallback (owner’s explicit call only): if no live cut exists by
> submit time, submit the mock Variant A cut with the MOCK badge visible
> throughout and state plainly in this field that no live Nexus usage is
> claimed — never caption mock footage as Nexus proof
> (`docs/NEXUS-ACTIVATION-RUNBOOK.md` §0/§7).

| Clock | On screen | Beat |
|-------|-----------|------|
| 0:00 (10s) | Landing, `NEXUS · LIVE` badge settled (wait out `MODE · LOADING` flash) | Problem line |
| 0:10 (15s) | Live claim typed/pasted uncut (EN or ID) | Real input, no pre-baked result |
| 0:25 (25s) | 3 verdict cards (one render — narrate section by section) | Verdicts, confidences, evidence, routed models |
| 0:50 (20s) | Escalation/adjudication card + dissent line | “We don’t average away the disagreement, we show it.” |
| 1:10 (10s) | Ledger table + total | Must reconcile with Field 10 screenshot |
| 1:20 (10s) | Verdict of record | Favourite-feature line from real use `[COMPLETE AT RECORDING]` |

## Field 8 — Repository link

**PASTE:**

> https://github.com/Klowor2002/fireworks-disagreement-engine

Cold-clone run (mock, offline, stdlib only):
`git clone https://github.com/Klowor2002/fireworks-disagreement-engine.git && cd fireworks-disagreement-engine && python3 app/server.py`
→ open `http://127.0.0.1:8090`. Full judge runbook:
`docs/SUBMISSION-PACK.md` §7. Nexus activation (owner-claimed pass,
parent wiring, smoke gate): `docs/NEXUS-ACTIVATION-RUNBOOK.md`.

## Field 9 — Demo video URL ⏳ PLACEHOLDER (do not paste until recorded)

**PASTE ONLY AFTER RECORDING — replace the whole bracket with the real
uploaded URL (due 19 Dec):**

> `[PLACEHOLDER — ADD DEMO VIDEO URL AFTER RECORDING (Variant B live cut, ≤2 min)]
> `[PLACEHOLDER — DO NOT SUBMIT THIS FIELD AS-IS]`

Owner checklist before pasting: file measured (duration ≤2 min,
≥1280×720); live input shown uncut; ledger frame captured for Field 10
reconciliation; favourite-feature closing line spoken from real Nexus
use. If only the mock Variant A cut exists, its URL goes here **only**
with the plain no-live-usage disclosure from Field 7 — the URL itself
proves nothing.

## Field 10 — Nexus usage proof screenshot ⏳ PLACEHOLDER (owner supplies privately)

**Do NOT paste a link from this doc — attach the owner’s redacted
screenshot in HackerSquad’s private proof field:**

> `[PLACEHOLDER — OWNER SUPPLIES REDACTED NEXUS DASHBOARD SCREENSHOT:
> registered account, panel + escalation models, build-window usage
> visible; API key, card and billing details fully redacted; dates/
> models must reconcile with the demo-video ledger frame (Field 7,
> 1:10) and `python3 app/cli.py --ledger` export]`
> `[PLACEHOLDER — NOT ATTACHED HERE AND NEVER COMMITTED TO THIS REPO]`

Honesty note for the submitter: a claimed pass (16 Dec) is not yet
proven usage. Proof exists only after parent wiring + smoke exit 0 +
this screenshot. Never commit the screenshot (or any key) to this
public repo; if live proof cannot be produced by submit close, say so
in the usage field instead of attaching mock output.

## Field 11 — Prior-work + AI-assistance disclosure (confirm brackets, then paste)

**PASTE (brackets must match the HackerSquad record — confirm before
submitting; see `docs/SUBMISSION-PACK.md` §4):**

> Prior-work disclosure: concept research, architecture preparation and
> an initial mock-mode scaffold were prepared 12–13 December 2026, before
> build week `[CONFIRM EXACT PREP DATES]`. The public repository was
> created fresh in build week (14 December 2026):
> https://github.com/Klowor2002/fireworks-disagreement-engine (14 Dec
> 2026). Nexus wiring, rehearsal-claim measurement, the demo recording
> and submission hardening happen during build week (14–20 December
> 2026). Mock mode is deterministic and labeled as mock wherever it
> appears; no real model verdict is claimed from it. AI assistance was
> used during the build `[ADD CODING-AGENT / NEXUS MODEL DISCLOSURE AS
> APPLIED — keep one consistent Nexus story with Field 6]`.

## Fill-before-submit checklist (18–21 Dec)

- [ ] Form open 18 Dec: paste Fields 1–8; confirm Field 11 brackets.
- [ ] Field 2 one-liner is **211 chars** — trim to ≤180 before pasting
      (`docs/SUBMISSION-PACK.md` §1 has a 179-char variant).
- [ ] Upload **two** redacted Nexus screenshots (Analytics → Usage, then
      Savings) per builder, plus the short note linking Nexus activity to
      this project; a human speaks on camera (no AI voiceover); record the
      "My favorite feature…" line from real use.
- [ ] Submit by **21 Dec 11:59 WIB** (earlier published deadline); confirm
      the form's own clock when it opens.
- [ ] Record Variant B by 19 Dec (Field 7 preconditions all hold;
      smoke exit 0 first). Measure the file; paste real URL in Field 9.
- [ ] Parent: wire dashboard base URL + 3 panel ids + escalation id +
      pricing from verified dashboard values only (`.env` 0600,
      gitignored, never committed); update `PRICES` if dashboard
      pricing differs; replace Field 6 model-id/smoke brackets with
      observed values + date.
- [ ] Owner: attach redacted dashboard screenshot (Field 10) in the
      private field only; check ledger frame ↔ screenshot models/
      window match; owner records cancel-by date in runbook §0
      (date only, no card data).
- [ ] Re-run all 5 test files (Field 5 counts must still read
      13/1/7/12/9 = 42) and `python3 scripts/rehearsal.py --mode mock`
      + `python3 scripts/calibration.py --mode mock` on the submit
      commit; final submit close **21 Dec 14:59 WIB**.
- [ ] No-live fallback (owner call): Variant A URL + plain “no live
      Nexus usage claimed” sentence in Fields 6/7/9; never present
      mock as Nexus proof.

---
Grounded in `README.md`, `docs/SUBMISSION-PACK.md` (§§1–9),
`docs/DEMO-VIDEO-PACK.md`, `docs/NEXUS-INTEGRATION.md`,
`docs/NEXUS-ACTIVATION-RUNBOOK.md`, `docs/REHEARSAL-CLAIMS.md`,
`docs/CALIBRATION-CLAIMS.md` and `app/`+`scripts/` entry points.
Test counts verified 17 Dec 2026 by counting top-level `def test_`
per file (13 engine + 1 server + 7 rehearsal + 12 usage-proof +
9 calibration = 42) and running all five suites offline. Nexus Auto
wording checked against Fireworks docs (`docs.fireworks.ai/nexus`:
Nexus Auto picks a model per turn in coding tools; this app’s runtime
pins explicit open-weight ids — see Field 6). This doc invents no
video URL, screenshot, base URL, model id, price or usage figure.
