# Nexus activation runbook — usage proof, exact steps + evidence

State at writing (15 Dec 2026, owner-provided): the Nexus Pass email has
**arrived**, but the claim page requires a **card + auto-renew after the
7 free days**. The owner's decision on those card terms is **pending**.
**No claim, card, or key exists** yet — nothing in this repo or on this
machine holds a Nexus credential, and mock mode remains the honest
default. This runbook is ready for the moment a key exists; it invents
no base URL, model id, price, or card term.

Executable aids (all stdlib, key value never printed):

| Aid | Command | Proves |
|-----|---------|--------|
| Preflight | `python3 app/cli.py --config` | wiring booleans + missing-var names only |
| Smoke | `python3 scripts/nexus_smoke.py` | one live panel claim; exit 2 clean with no/invalid key wiring, exit 1 if panel/adjudicator calls fail, exit 0 only on a parsed nexus panel (+ adjudicator when fired); stdout one JSON doc with `smoke: OK/FAILED` |
| Ledger export | `python3 app/cli.py --ledger` | flat per-call rows from local history: `routed_model` (model id from the API response, `not_returned` when absent), latency, tokens, attempts, `cost_usd_est` with `cost_is_estimated: true` |
| Rehearsal | `python3 scripts/rehearsal.py --mode nexus --base-url http://127.0.0.1:8090 --json <path>` | live splits table + per-claim `ledger_rows`; exits 2 before any claim if the server is nexus-but-not-ready |
| Calibration | `python3 scripts/calibration.py --mode nexus --base-url http://127.0.0.1:8090 --json <path>` | 16-claim expected-vs-observed report: split/escalation/consensus rates vs mock baseline (expected split 0.50, escalation 0.25); live deviations are measurements unless `--strict`; mock run is a hard 16/16 gate (see `docs/CALIBRATION-CLAIMS.md`) |

## 0. Decision gate — STOP before any card step (owner only)

- [ ] Owner reads the exact claim terms on the claim page: card hold
  amount (if any), what auto-renews, the price after day 7, and the
  cancel-by date/time. Screenshot/save the terms page (private, never
  committed).
- [ ] Owner explicitly approves **or declines** card + auto-renew.
  Agents never enter card details, never accept auto-renew, and never
  type a key into chat, git, or this repo.
- [ ] Record the decision + date here (update this file with date and
  the cancel-by date only — no card data, no key, no billing info):
  - Decision: `[PENDING — do not claim until filled]`
  - If approved: free period ends / cancel-by: `[FILL AT CLAIM TIME]`
- [ ] If declined or still pending at submit time: go to §7 (mock-only
  contingency). Do not claim "Nexus usage" that does not exist.

## 1. Redeem (only after §0 approval)

1. Open the claim link from the Nexus Pass email; redeem with the exact
   email used at registration (see `docs/NEXUS-INTEGRATION.md`).
2. Complete the owner-side claim form yourself (card entry happens only
   in that page, never via an agent).
3. Note privately: claim date/time (WIB), free-period end, cancel-by
   date, and the dashboard URL. Do not paste the key anywhere shared.

## 2. Wire the environment from verified dashboard values

```bash
cp .env.example .env && chmod 600 .env   # .env is gitignored; never commit it
# Fill REAL values locally from the Nexus dashboard / redemption docs:
#   ENGINE_MODE=nexus
#   NEXUS_BASE_URL=<exact Nexus OpenAI-compatible base from dashboard>
#   NEXUS_API_KEY=<key — local .env only, never printed by any script>
#   NEXUS_MODELS=<exactly 3 distinct open-weight panel ids, comma-separated>
#   NEXUS_ESCALATION_MODEL=<reasoning model id>
#   NEXUS_TIMEOUT_S=60                     # optional, range 1-120
set -a; . ./.env; set +a                  # server does NOT auto-load .env
```

- Update `PRICES` in `app/engine.py` only from dashboard pricing, and
  note the pricing date in the commit/PR. Until then every cost stays
  labeled `cost_is_estimated: true` — the ledger never presents the
  placeholder default as a billed price.
- Verify with `git status`: `.env` and `history.jsonl` must be ignored.

## 3. Preflight (no network, proves wiring only)

```bash
python3 app/cli.py --config
# expect: "mode": "nexus", "ready_for_nexus": true,
#         "missing_nexus_vars": [], "config_problems": []
```

Sanity negative control (before filling values, or in a clean shell):
`python3 scripts/nexus_smoke.py` must exit 2 naming the missing vars,
with no traceback and no key value anywhere in stdout/stderr.

## 4. One-command smoke (first live calls)

```bash
python3 scripts/nexus_smoke.py
# exit 0: stdout is one JSON document with "smoke": "OK", "mode": "nexus"
#         and ledger_rows with per-call routed_model / latency_ms /
#         tokens_in / tokens_out / attempts / cost_usd_est
#         (cost_is_estimated: true on every row); panel AND any
#         adjudicator call parsed
# exit 1: "smoke": "FAILED" — some call (panel or escalation) errored/
#         unparsed; rows still emit, record which routed_model/error,
#         fix wiring/models, re-run
```

Capture stdout to a private evidence file outside git (e.g.
`~/nexus-evidence/smoke-YYYYMMDD-HHMM.json`). Stdout is exactly one
parseable JSON document on every exit path (preflight fields merged into
the payload on exit 0/1; human status lines go to stderr) — verify with
`python3 -m json.tool <file> >/dev/null`. Eyeball it once to confirm
no key material is present before filing it. Tokens may honestly be
`null` if the API returns no usable `usage` — that is recorded as null,
never fabricated as 0, and says so in the submission limitations.

## 5. Per-call ledger export (the judge-reconcilable artifact)

```bash
python3 app/cli.py --ledger > ~/nexus-evidence/ledger-export.json
python3 app/cli.py --history   # optional: raw run rows behind the export
```

Each row: `ts`, `claim`, `mode`, `final_verdict`, requested `model`,
`routed_model` (from the API response), `latency_ms`, `tokens_in`,
`tokens_out`, `attempts`, `cost_usd_est`, `cost_is_estimated`. History
rows written before routed-model capture existed export
`routed_model: "not_returned"` — honest, not backfilled.

## 6. Live rehearsal + demo claim selection

```bash
python3 app/server.py   # terminal 1; badge must read NEXUS · LIVE
python3 scripts/rehearsal.py --mode nexus --base-url http://127.0.0.1:8090 \
    --json ~/nexus-evidence/rehearsal-live.json
```

- Also run the calibration set live once (`scripts/calibration.py
  --mode nexus --base-url ... --json ...`): file its observed-vs-expected
  split/escalation rates next to the rehearsal table — deviations from the
  mock baseline (split 0.50 / escalation 0.25) are the live measurement,
  never edit expectations to force a pass.
- Replace the mock sample in `docs/SUBMISSION-PACK.md` §8 only with this
  labeled live output (date, panel models, escalation model).
- Demo claim = observed supported+refuted split (escalation fires) in
  at least 2 of 3 live runs; keep one clear-supported and one
  clear-refuted backup (`docs/REHEARSAL-CLAIMS.md` selection rules).
  If nothing splits reliably live, say so — do not fake a split.
- Record Variant B (§7) only after the smoke passes and the ledger
  frame is reconcilable with the dashboard (§8).

## 7. Demo contingency — decide by §0 outcome, never blur the variants

Both variants keep the same 90-second beats in
`docs/SUBMISSION-PACK.md` §5; only the backend and the disclosure differ.

| Situation | Cut | Honest labeling |
|-----------|-----|-----------------|
| §0 approved, §4 smoke exit 0 (§6 gates met) | **Variant B — Nexus live** | `NEXUS · LIVE` badge visible; claim typed live on camera; ledger frame matches dashboard proof |
| §0 declined/pending, or no working key by record time | **Variant A — mock-only** | `MOCK · OFFLINE DEMO` badge + per-result MOCK banner visible throughout; submission text states plainly that no live Nexus usage is claimed |
| §0 approved but smoke exit 1 / rehearsal does not split | Fix and re-run §4–§6; if unresolved by deadline, fall back to Variant A with the same disclosure | Never submit Variant A footage captioned as Nexus, and never quote mock splits as a measured split rate |

Eligibility honesty: if the rules require real Nexus usage proof and
§0 stays pending/declined, a mock-only submission may be ineligible or
score as no-Nexus-usage. That is the owner's call to make explicitly
(claim with card terms, submit disclosed-mock, or withdraw) — this repo
must not paper over it.

## 8. Evidence pack for judges (private HackerSquad upload)

Capture privately; upload only what the form asks for, redacted:

- [ ] Smoke stdout (§4): `mode: nexus`, ledger_rows present, key absent
      (script guarantees it; still visually confirm before upload).
- [ ] Ledger export (§5) covering the demo recording window.
- [ ] Live rehearsal `--json` + splits table (§6) with date/models.
- [ ] Dashboard screenshot: panel/escalation model ids + usage in the
      build window covering the smoke/demo timestamps, token/cost
      totals. Redact: API key, card digits, billing details, email.
- [ ] Cross-check before submitting: every `routed_model` in the video
      ledger frame appears in the dashboard screenshot; smoke
      timestamp falls inside the dashboard usage window; ledger token
      sums reconcile with dashboard totals (costs remain labeled
      estimates until pricing is wired).
- [ ] Demo video (Variant B if §7 allows): ledger frame on screen must
      be the same numbers as the ledger export for that claim.

## 9. Cleanup / rollback

- [ ] Owner cancels auto-renew before the date recorded in §0 if the
      free period is not being continued (owner action in the billing
      portal; agents do not touch billing).
- [ ] Unset secrets in shared shells (`unset NEXUS_API_KEY` etc.);
      keep the local `.env` at 0600 or delete it after the submit.
- [ ] `git status` clean except intended files; `.env`/`history.jsonl`
      still ignored; no key in any committed diff (search the diff for
      the key prefix before pushing — locally, never printed here).

## 10. Troubleshooting

| Symptom | Meaning / fix |
|---------|---------------|
| Smoke exit 2, names missing vars | Env not sourced or incomplete (§2); names only, never values |
| Smoke exit 2, `ENGINE_MODE is 'mock'` | Smoke refuses mock by design; set `ENGINE_MODE=nexus` in the sourced env |
| Smoke exit 1, rows show `error` entries | Live call failures; read per-row error type, check base URL/model ids/rate limits in dashboard terms |
| `routed_model: "not_returned"` | API omitted the model field; recorded honestly — dashboard screenshot is then the model proof |
| Tokens `null` / totals `—` | API returned no usable `usage`; never fabricated |
| Rehearsal exit 2 on nexus server | Server not `ready_for_nexus`; fix §2–§3, no table is emitted |
| Claim page asks for card/auto-renew | §0 gate — stop, owner decision, nothing claimed by agents |
