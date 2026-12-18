# Submission pack — Disagreement Engine (paste-ready)

Copy-ready submission text for the Fireworks Ultra-fast Buildathon (Indie
track; submit via HackerSquad — **working deadline 21 Dec 11:59 WIB**, the
earlier of the two published times, see README "Deadline conflict"). Blocks marked
**PASTE** go into the submission form as-is. Anything in `[BRACKETS]` must
be filled from verified facts at submit time — the Nexus Pass email
**arrived** (owner-confirmed 15 Dec) and the owner **claimed the pass
himself on 16 Dec 2026** (card + auto-renew after 7 free days, owner
step only; the key reaches the parent via a secure card — no agent
holds it), so Nexus base URL, model ids and pricing below remain
explicit placeholders until the parent wires the dashboard values,
never invented values (activation:
`docs/NEXUS-ACTIVATION-RUNBOOK.md`). Mock-mode results are labeled mock
everywhere they appear; the
sample harness table in §8 is a mock rehearsal, not a measured Nexus
split rate.

## 1. Title and one-liner

**PASTE — title:**

> Disagreement Engine — verdicts that keep the dissent

**PASTE — one-liner:**

> Paste any claim. Three open-weight models verdict it independently via
> Fireworks Nexus; splits escalate to a reasoning adjudicator, the dissent
> stays on the record, and every call lands in a cost/latency ledger.

(Alternates if a shorter title is needed: "Don't average the disagreement
away" · "A verdict panel that shows its dissent".)

**180-character cap (published 17 Dec):** the submission guide asks for "one
project description of up to 180 characters". The one-liner above is **211
characters** including spaces, so it does not fit as-is. Trimmed variants,
measured:

```text
Paste any claim. Three open-weight models verdict it independently via Fireworks Nexus; splits escalate to a reasoning adjudicator and the dissent stays on the record, priced in a ledger.
```

That one is **187 characters** — still over. Use this instead (**159**, verified by `len()`):

```text
Paste any claim. Three open-weight models verdict it independently via Fireworks Nexus; splits escalate to an adjudicator, and the dissent stays on the record.
```

Count again after any edit — the three numbers above are literal `len()` results
with the line breaks removed, not estimates.

## 2. Problem

**PASTE:**

> One model gives you one confident answer. When it's wrong, it sounds
> exactly the same as when it's right — there is no signal on screen for
> "the models themselves weren't sure." Viral claims (in English and
> Indonesian feeds alike) spread on that false confidence. Majority-vote
> ensembles hide the problem a second way: they average disagreement
> away, so a contested claim looks settled.
>
> Disagreement Engine makes the disagreement itself the product surface:
> three models verdict independently with no shared context, splits are
> adjudicated with all panel evidence visible, minority verdicts stay on
> the record next to the final call, and every model call is priced in a
> ledger so the cost of checking is itself checkable.

## 3. How it works

**PASTE:**

> 1. Panel — three open-weight models (configured via `NEXUS_MODELS` in
>    Nexus mode; placeholders `model-a/b/c` in mock mode) verdict the
>    claim independently, each returning
>    `{verdict, confidence, evidence, source_hint}` in fixed JSON. No
>    shared context, no anchoring on each other.
> 2. Agreement score — majority verdict share plus two explicit dissent
>    lists: the panel members off the panel majority, and — the one the UI
>    marks `dissenting` — the members off the **verdict of record**, so an
>    adjudicator that overrules the majority shows the overruled majority
>    as the dissent. A 1-1-1 panel is reported as *no majority*.
> 3. Escalation — only on a real conflict (supported AND refuted both
>    present, including 1-1-1): a deeper reasoning model adjudicates with
>    the full panel evidence. Its verdict is final; the dissent stays
>    visible. Unanimous and 2+1-uncertain panels do not spend an
>    adjudicator call.
> 4. Ledger — per-model latency, tokens in/out (from API `usage`; `null`,
>    shown "—", when the API returns none), attempts, routed model as
>    reported by the API (`not_returned` when absent) plus
>    `routed_model_source` (`api_response` live / `request` in mock, where
>    the id is merely echoed / `not_returned`), and estimated USD cost.
>    `cost_is_estimated: true` until dashboard pricing is wired.
> 5. Confidence — the verdict card's headline number is the adjudicator's
>    own confidence when escalation fired, otherwise the mean of the
>    majority-side panel confidences; the card labels which one it is
>    (`final_confidence_basis`). Per-model confidences and the panel range
>    are always shown; the headline number is never presented as accuracy.
>
> Nexus is load-bearing in Nexus mode: multi-model routing plus
> disagreement escalation is the product. Remove Nexus and there is no
> live panel, split, escalation or ledger. The default cold-clone run is
> mock mode — deterministic hash-seeded verdicts, offline, $0, badged
> `MOCK` in the UI, API, CLI JSON and every result — which reproduces the
> demo shape with no key and no spend, and is never presented as a live
> verdict.

Escalation matrix (also in `app/engine.py`):

| Panel | Agreement | Escalation | Final verdict | Dissent marked on screen |
|-------|-----------|------------|---------------|--------------------------|
| 3 same | 1.0 | no | majority verdict | none ("one voice") |
| 2 + 1 uncertain | 0.67 | no | majority verdict | the 1 uncertain |
| supported + refuted present, 2-1 | 0.67 | yes | adjudicator verdict | members off the adjudicator's verdict — the 1 if it agrees with the majority, the **2** if it overrules |
| 1-1-1 | 0.33 (no majority) | yes | adjudicator verdict | the 2 members off the adjudicator's verdict; card says "No panel majority (1-1-1 tie)" |

## 4. Prior-work disclosure

**PASTE — builder: confirm the bracketed dates/details before submitting;
this text must match the HackerSquad record:**

> Prior-work disclosure: concept research, architecture preparation and
> an initial mock-mode scaffold were prepared 12–13 December 2026, before
> build week `[CONFIRM EXACT PREP DATES]`. The public repository was
> created fresh in build week (14 December 2026)
> `[CONFIRM PUBLIC REPO URL]`. Nexus wiring, rehearsal-claim measurement,
> the demo recording and submission hardening happen during build week
> (14–20 December 2026). Mock mode is deterministic and labeled as mock
> wherever it appears; no real model verdict is claimed from it.
> AI assistance was used during the build `[ADD CODING-AGENT / NEXUS
> MODEL DISCLOSURE AS APPLIED]`.

## 5. Demo script — 90 seconds, timed

Rules shape (problem → walkthrough including Nexus use → working demo
with real input → favorite-feature line) per `docs/DEMO-PLAN.md`;
re-check final length/format rules before recording. Both variants run
the same 90-second beats; only the backend and the claims differ.

### Variant A — mock rehearsal / mock-only contingency (record now)

Purpose: timing, framing and UI-flow practice at $0 with no key — and,
until the parent wires the claimed pass (claimed by the owner himself
on 16 Dec) and smoke passes, the only honest cut that can be submitted. **Never submit this cut as
Nexus proof** — the on-screen `MOCK · OFFLINE DEMO` badge and per-result
"MOCK verdict" banner are visible throughout, by design. A Variant A
submission must state plainly that no live Nexus usage is claimed; if
eligibility requires real Nexus usage proof, that shortfall is the
owner's explicit call (`docs/NEXUS-ACTIVATION-RUNBOOK.md` §0/§7), never
papered over.

| Clock | On screen | Say / do |
|-------|-----------|----------|
| 0:00 (10s) | Landing page, mock badge visible | "One model gives you one confident answer. When it's wrong, it sounds exactly the same." |
| 0:10 (15s) | Paste/type the claim live | Use a rehearsal claim (e.g. click the Eiffel Tower sample chip; in mock it panels 2 supported / 1 refuted). Say you'll run the identical flow live on Nexus for the submission cut. |
| 0:25 (25s) | Three verdict cards land | Narrate each card + the split. Point at the mock badge: "Rehearsal backend — hash-seeded, offline, $0." |
| 0:50 (20s) | Escalation card + dissent line | "Supported-versus-refuted summons the adjudicator; the minority verdict stays on the record." |
| 1:10 (10s) | Ledger table | "Every call priced — latency, tokens, estimated cost. In mock these are illustrative estimates." |
| 1:20 (10s) | Close on verdict of record | "In the Nexus cut this closing line is completed from live build-week use" `[REHEARSE, DO NOT SUBMIT THIS LINE AS THE NEXUS ANSWER]`. |

### Variant B — Nexus submission cut (record after coupon wiring)

Preconditions (all must hold; see `docs/NEXUS-INTEGRATION.md` checklist
and `docs/NEXUS-ACTIVATION-RUNBOOK.md` §0–§6):
pass claimed by the owner himself on 16 Dec 2026 with the
registered email (the claim page required a card + auto-renew after 7
free days — owner step only, no details recorded here; **agents never
accept a card hold**); parent has wired the key received via secure
card; `scripts/nexus_smoke.py` exits 0; real base URL + 3
open-weight panel ids + reasoning id wired via environment (never
committed); `cli.py --config` reports `ready_for_nexus: true`; demo
claim observed to split in at least 2 of 3 live rehearsal runs
(`docs/REHEARSAL-CLAIMS.md` selection rules) with one clear-supported and
one clear-refuted backup; ledger frame reconcilable with the private
Nexus dashboard proof screenshot.

| Clock | On screen | Say / do |
|-------|-----------|----------|
| 0:00 (10s) | Landing page, `NEXUS · LIVE` badge | Same problem line as Variant A. |
| 0:10 (15s) | Type/paste a live claim on camera (English or Indonesian) | No pre-baked result: input happens uncut, on screen. |
| 0:25 (25s) | Three verdict cards land independently | Narrate verdicts, confidences, evidence; name the routed models shown on screen. |
| 0:50 (20s) | Escalation fires on the split; dissent still visible | "We don't average away the disagreement, we show it." |
| 1:10 (10s) | Ledger: per-model latency/tokens/cost, total | This frame must match the dashboard screenshot (models, window usage). |
| 1:20 (10s) | Close on verdict of record | "My favorite feature about Fireworks Nexus is…" `[COMPLETE FROM REAL BUILD-WEEK EXPERIENCE AT RECORDING TIME — DO NOT PRE-SCRIPT BEFORE USING NEXUS]`. |

## 6. Limitations (honest)

**PASTE (short form) / keep full form in repo:**

> - Evidence is model-provided, not retrieved. There is no browsing or
>   citation verification; the prompt forbids URLs/citations and any URL
>   a model returns is stripped. Treat evidence as a claim about where to
>   verify, not as verification.
> - Confidence is uncalibrated and not comparable across models. Cards
>   show per-model confidence and the panel range. The verdict card's
>   headline number is a **mean of the majority-side panel confidences**
>   when no escalation fired (a cross-model average of the members on the
>   winning side), and the adjudicator's own confidence when it did; the
>   card labels which, and it is never presented as accuracy. (In mock mode
>   the adjudicator confidence is a fixed rehearsal constant, 0.62.)
> - The adjudicator sees the panel verdicts, so anchoring toward the
>   majority is a known risk; preserved dissent is the mitigation, not a
>   cure. Escalation fires only on supported+refuted conflict — a 2+1
>   uncertain split keeps the majority verdict without adjudication.
> - Costs are estimates until Nexus dashboard pricing is wired
>   (`PRICES` holds a placeholder default). Tokens are `null` (shown "—")
>   when the API returns no usable `usage`; a failed call likewise
>   records null tokens/cost, so totals show "—" instead of a false $0.
> - Mock mode is hash-seeded (`hashlib.sha256(claim + "|" + model)`),
>   deterministic and offline. Its splits/consensus prove flow shape only —
>   never a measured split rate. The §8 mock table splits 9 of 10 claims by
>   construction and must not be quoted as Nexus behavior. In mock the
>   ledger's `routed_model` echoes the requested id
>   (`routed_model_source: "request"`); no model is routed.
> - A model reply that is valid JSON but carries no usable `verdict` string
>   is recorded as **unparsed** (`parse_ok: false`) and excluded from the
>   smoke/harness pass criteria, so a router or response-shape change can
>   never read as a clean all-uncertain consensus.
> - Nexus specifics are unverified until the parent wires the claimed
>   pass (claimed by the owner himself 16 Dec; key via secure card to
>   the parent only) and the dashboard/docs confirm them: base URL, model ids, per-call pricing,
>   `usage`/`routed_model` shapes, rate limits, card-hold terms. The
>   general Fireworks inference API is not assumed to equal Nexus.
> - Claims are 1..4000 chars of plain UTF-8 text. English and Indonesian
>   inputs are accepted; per-model quality on Indonesian claims is
>   unmeasured until live rehearsal.
> - Local single-process stdlib server bound to 127.0.0.1; no accounts,
>   no hosted deployment in this repo, history is an append-only local
>   `history.jsonl` (gitignored).

## 7. Judge runbook (cold clone)

Verified locally on CPython 3.12.3. Stdlib only — no pip installs, no
network needed for mock mode. All commands from the repo root unless
noted.

### 7.1 Clone and test (mock, offline)

```bash
git clone https://github.com/Klowor2002/fireworks-disagreement-engine.git
cd fireworks-disagreement-engine
python3 tests/test_engine.py       # expected last line: ALL TESTS PASS
python3 tests/test_server.py       # expected last line: ALL SERVER TESTS PASS
python3 tests/test_rehearsal.py    # expected last line: ALL REHEARSAL TESTS PASS
python3 tests/test_usage_proof.py  # expected last line: ALL USAGE-PROOF TESTS PASS
python3 tests/test_calibration.py  # expected last line: ALL CALIBRATION TESTS PASS
```

(13 engine test functions, 1 HTTP server test, 7 rehearsal tests,
12 usage-proof tests, 9 calibration tests = **42** — run every file above.
There is no CI in this repo, so these five commands *are* the verification.)

### 7.2 CLI smoke (mock)

```bash
python3 app/cli.py --config
```

Expected (mock defaults; booleans, never any secret value):

```json
{
  "mode": "mock",
  "nexus_base_url_set": false,
  "nexus_key_set": false,
  "panel_models": ["model-a", "model-b", "model-c"],
  "escalation_model": "model-reasoning",
  "ready_for_nexus": false,
  "missing_nexus_vars": ["NEXUS_BASE_URL", "NEXUS_API_KEY"],
  "config_problems": []
}
```

```bash
python3 app/cli.py "The Eiffel Tower was completed in 1889."
```

The CLI prints one JSON document; its key fields are (mock verdicts are
deterministic; latency varies):

```text
mode: mock
final_verdict: supported  final_confidence: 0.62  final_confidence_basis: adjudicator
agreement: 0.67  counts: {supported: 2, refuted: 1, uncertain: 0}  escalated: true
has_majority: true  majority_verdict: supported
panel: model-a supported · model-b supported · model-c refuted
dissent: model-c refuted   dissent_from_final: model-c refuted
ledger: 4 calls, cost_usd_est: 0.000208, cost_is_estimated: True
ledger.per_model[*].routed_model_source: request   (mock echoes the requested id)
```

Nexus requested but not configured → exit 2, no traceback, e.g.
`error: Nexus mode is not configured: set NEXUS_BASE_URL; set NEXUS_API_KEY. See .env.example.`

### 7.3 Server smoke (mock)

Terminal 1: `python3 app/server.py` → expected stdout:
`Disagreement Engine on http://127.0.0.1:8090 mode=mock`

Terminal 2:

```bash
curl -s http://127.0.0.1:8090/health
# {"ok": true, "mode": "mock", ...same config keys as §7.2...}
curl -s -X POST http://127.0.0.1:8090/api/verdict \
  -H 'Content-Type: application/json' \
  -d '{"claim":"The Eiffel Tower was completed in 1889."}'
# JSON with "mode":"mock", disagreement fields as in §7.2, full panel + ledger
```

Browser: open `http://127.0.0.1:8090` → badge reads
`MOCK · OFFLINE DEMO`; submitting a claim shows a per-result
"MOCK verdict: deterministic offline demo — not a live Nexus model call"
banner above the verdict of record.

### 7.4 Rehearsal harness (mock)

```bash
python3 scripts/rehearsal.py --mode mock
```

Spawns its own mock server on a free port (temp history file; repo
`history.jsonl` untouched), POSTs the fixed 10-claim set from
`docs/REHEARSAL-CLAIMS.md`, prints the splits table and exits 0 when all
10 answered cleanly. Expected summary in mock (deterministic):
`10/10 answered · consensus (agreement 1.0): 1 · splits (agreement < 1.0): 9 · escalations: 5 · claims with failed calls: 0`.
Full sample output: §8. `--json PATH` writes full per-claim records
(including per-call `ledger_rows`: routed model from the API response,
latency, tokens, labeled cost estimate; and per-call parse/error
diagnostics); `--out PATH` also saves the human report. Per-call export
from any local history: `python3 app/cli.py --ledger`.

### 7.4b Calibration claim set (mock gate + live deviation report)

```bash
python3 scripts/calibration.py --mode mock --json calibration.json
```

Runs the fixed 16-claim calibration set (`docs/CALIBRATION-CLAIMS.md`:
4 supported-consensus, 4 refuted-consensus, 4 split-no-escalation,
4 escalated) and prints expected-vs-observed class/final/counts per claim
plus split/escalation/consensus **rates on both sides**. Expected mock
rates (by construction): split 8/16 (0.50), escalation 4/16 (0.25),
consensus 8/16 (0.50). Expected mock exit 0 with `Matches: 16/16`;
any mock mismatch exits 1 (deterministic hash-seeded expectations — a
mismatch is a regression, never relabel it). Against a live nexus server
(`--mode nexus --base-url http://127.0.0.1:8090`) the same table is a
deviation measurement and exits 0 unless `--strict` is passed. Exception
in every mode: claims with failed/unparsed panel or adjudicator calls
(provider rejections the engine surfaces as uncertain error entries under
HTTP 200 — e.g. an expired key) are error claims, excluded from the
observed rates, and exit 1 regardless of `--strict`. Setup errors
(mode mismatch / nexus-not-ready) exit 2 with no report, same guard as §7.4. Mock rates are hash-seeded panel patterns, **not**
ground-truth labels and not a measured Nexus split rate. Variant A
90-second timing proof (measured per-beat against these commands and the
real UI): `docs/DEMO-PLAN.md` §"Variant A timing proof".

### 7.5 Nexus variant (parent wires the owner-claimed pass — runbook §0–§2)

```bash
cp .env.example .env && chmod 600 .env   # fill REAL values locally; never commit .env
# NEXUS_BASE_URL / NEXUS_API_KEY / NEXUS_MODELS (exactly 3 distinct ids) /
# NEXUS_ESCALATION_MODEL — exact values from the coupon email + Nexus dashboard
set -a; . ./.env; set +a                  # server does NOT auto-load .env
python3 app/cli.py --config               # expect "mode":"nexus", "ready_for_nexus":true,
                                          # "missing_nexus_vars":[], "config_problems":[]
python3 app/cli.py "a real claim"         # expect mode nexus; ledger routed_model per API
                                          # response (or "not_returned"); tokens from usage or null
python3 scripts/nexus_smoke.py "a real claim"  # one-command proof: exit 0 only on a parsed nexus panel;
                                          # exit 2 clean (no traceback, key never printed) when not wired
python3 app/cli.py --ledger               # per-call export: routed_model, latency, tokens, est. cost
python3 app/server.py                     # badge becomes NEXUS · LIVE only when ready_for_nexus
python3 scripts/rehearsal.py --mode nexus --base-url http://127.0.0.1:8090
```

The harness refuses (exit 2) to emit a table when `--mode` disagrees
with the server's `/api/config` mode or when a nexus server is not
`ready_for_nexus`, so a mock/unwired server can never produce a
silently mislabeled "Nexus" table. It also flags degraded claims: the
engine returns a failed panel/adjudicator call as HTTP 200 uncertain
verdicts, so the harness marks any claim with a failed/unparseable call
`†`, excludes it from consensus counts, preserves per-call diagnostics
in `--json`, and exits 1 — a dead Nexus (401/503) cannot masquerade as
a successful rehearsal. Per-claim timeout defaults to 750s in Nexus
mode (covers panel + adjudicator phases at max `NEXUS_TIMEOUT_S=120`
with 429/503 retries; `--timeout` overrides), 30s in mock. Full
activation steps + judge evidence checklist:
`docs/NEXUS-ACTIVATION-RUNBOOK.md`. PAY RULE: the claim page required
a card + auto-renew after 7 free days — owner step only, done by the
owner himself on 16 Dec 2026; agents never touch card/billing and hold
no key (runbook §0; see `docs/NEXUS-INTEGRATION.md`).

### 7.6 Troubleshooting

| Symptom | Meaning / fix |
|---------|---------------|
| `invalid PORT ... expected an integer 1..65535`, exit 2 | `PORT` env malformed/out of range; unset or set 8090. |
| `error: claim must be 1..4000 chars`, exit 2 | Empty/oversized claim (CLI prints no traceback). |
| `Nexus mode is not configured: ...` | Missing vars named in the message; see `.env.example`. |
| Badge `NEXUS NOT CONFIGURED` | `ENGINE_MODE=nexus` but problems listed in footer/`/api/config`. |
| Ledger totals show `—` | API returned no usable `usage` (or a call failed): null by design, never fabricated 0. |

## 8. Rehearsal sample output (mock — labeled sample)

Captured from `python3 scripts/rehearsal.py --mode mock --json <path>`
on 2026-12-14 (UTC timestamp/port vary per run; mock verdicts
deterministic). **This is hash-seeded mock output — rehearsal shape
only, not Nexus measurements:**

```text
# Rehearsal splits table

- Mode: **MOCK** — deterministic offline demo, NOT live Nexus calls
- Panel: model-a, model-b, model-c · escalation: model-reasoning
- Server: http://127.0.0.1:51779 · started (UTC): 2026-12-14T20:26:30+00:00 · claims: 10

| # | Claim | Verdict | Agreement | Panel S/R/U | Dissent | Escalated |
|---|-------|---------|-----------|-------------|---------|-----------|
| 1 | The Great Wall of China is visible from space with the naked ey… | uncertain | 0.67 | 0/1/2 | model-b:refuted | no |
| 2 | Minum air es setelah makan membuat lemak membeku di perut. | refuted | 0.67 | 1/2/0 | model-a:supported | yes |
| 3 | Goldfish have a three-second memory. | refuted | 0.67 | 0/2/1 | model-b:uncertain | no |
| 4 | The Eiffel Tower was completed in 1889. | supported | 0.67 | 2/1/0 | model-c:refuted | yes |
| 5 | Nasi goreng berasal dari Indonesia dan bukan adaptasi dari masa… | supported | 1.0 | 3/0/0 | — | no |
| 6 | Humans use only ten percent of their brains. | supported | 0.67 | 2/1/0 | model-a:refuted | yes |
| 7 | MSG menyebabkan sakit kepala pada kebanyakan orang. | uncertain | 0.67 | 1/0/2 | model-a:supported | no |
| 8 | Lightning never strikes the same place twice. | supported | 0.67 | 2/1/0 | model-b:refuted | yes |
| 9 | Sharks do not get cancer. | supported | 0.67 | 2/0/1 | model-a:uncertain | no |
| 10 | Kopi membuat tubuh dehidrasi lebih banyak daripada cairan yang … | uncertain | 0.33 | 1/1/1 | model-b:refuted; model-c:uncertain | yes |

Summary: 10/10 answered · consensus (agreement 1.0): 1 · splits (agreement < 1.0): 9 · escalations: 5 · claims with failed calls: 0
Mock splits are hash-seeded rehearsal shape, not a measured Nexus split rate. Re-run unchanged with `--mode nexus` after coupon wiring.
```

After coupon wiring, re-run the identical command with `--mode nexus`
(§7.5), replace this section's table with the live output, and record
per-claim date/models/latency/cost in `docs/REHEARSAL-CLAIMS.md` before
choosing demo defaults. If no claim splits reliably live, say so in the
submission notes — do not fake a split.

## 9. Submission paste checklist

| Field | Source | Status |
|-------|--------|--------|
| **180-character project description** | §1 one-liner (measured: 211 chars — **trim before pasting**, see §1) | trim to ≤180 |
| Title / one-liner | §1 | paste-ready |
| Problem + how it works | §2–§3 | paste-ready |
| Prior-work + AI-assistance disclosure | §4 | `[CONFIRM]` brackets, then paste |
| Public repo URL | `[CONFIRM PUBLIC URL]` | must resolve to this repo |
| Demo video (≤2 min, §5 Variant B) | `[UPLOAD NEXUS CUT]` | mock cut = rehearsal only |
| Nexus usage proof (private) | `[REDACTED DASHBOARD SCREENSHOTS ×2]` | the published guide asks **each builder** to upload **two** redacted screenshots from their own account: **Analytics → Usage, then Savings**. Key/billing/email redacted; ledger frame must match. **Pass claimed by owner 16 Dec — proof still requires parent §4 smoke + §8 screenshots; mock cut is not proof** |
| Human speaker + no AI voice | video (§5) | rules: the demo video must include a human speaker; AI-generated voiceovers make the entry **ineligible** |
| Deadline | — | **21 Dec 11:59 WIB** (earlier published time; README "Deadline conflict") |
| Coding-agent / Nexus model disclosure | `[STATE ACTUAL STACK]` | one consistent Nexus story |
| Limitations | §6 | paste-ready |
