# Nexus activation runbook — usage proof, exact steps + evidence

State at writing (updated 16 Dec 2026, owner-provided): the Nexus Pass
was **claimed by the owner himself on 16 Dec 2026** — the owner alone
completed the claim page's **card + auto-renew after the 7 free days**
step; no card details are recorded in this repo. The API key reaches
the **parent only via a secure card** — no agent receives, holds, or
types a key. Nothing in this repo holds a Nexus credential, and mock
mode remains the honest default until the parent wires the key from
the dashboard and §4 smoke passes. This runbook invents no base URL,
model id, price, or card term: those come only from the dashboard /
redemption docs the parent reads at §2.

Executable aids (all stdlib, key value never printed):

| Aid | Command | Proves |
|-----|---------|--------|
| Preflight | `python3 app/cli.py --config` | wiring booleans + missing-var names only |
| Smoke | `python3 scripts/nexus_smoke.py` | one live panel claim; exit 2 clean with no/invalid key wiring (stdout is the preflight JSON doc — `missing_nexus_vars`, no `smoke` field, no traceback, key never printed), exit 1 if panel/adjudicator calls fail, exit 0 only on a parsed nexus panel (+ adjudicator when fired); on exit 0/1 stdout is one JSON doc with `smoke: OK/FAILED` |
| Ledger export | `python3 app/cli.py --ledger` | flat per-call rows from local history: `routed_model` (model id from the API response, `not_returned` when absent), latency, tokens, attempts, `cost_usd_est` with `cost_is_estimated: true` |
| Rehearsal | `python3 scripts/rehearsal.py --mode nexus --base-url http://127.0.0.1:8090 --json <path>` | live splits table + per-claim `ledger_rows`; exits 2 before any claim if the server is nexus-but-not-ready |
| Calibration | `python3 scripts/calibration.py --mode nexus --base-url http://127.0.0.1:8090 --json <path>` | 16-claim expected-vs-observed report: split/escalation/consensus rates vs mock baseline (expected split 0.50, escalation 0.25); live deviations are measurements unless `--strict`; mock run is a hard 16/16 gate (see `docs/CALIBRATION-CLAIMS.md`) |

## 0. Decision gate — DONE by the owner (16 Dec 2026); agents never touch card steps

- [x] Owner read the exact claim terms on the claim page: card hold
  amount (if any), what auto-renews, the price after day 7, and the
  cancel-by date/time. Screenshot/save the terms page (private, never
  committed).
- [x] Owner explicitly approved card + auto-renew and **claimed the
  pass himself on 16 Dec 2026**. Agents never enter card details, never
  accept auto-renew, and never type a key into chat, git, or this repo;
  the key reaches the parent only via a secure card.
- [ ] Parent records the cancel-by date here (date only — no card data,
  no key, no billing info):
  - Decision: claimed by the owner himself on 16 Dec 2026
  - Free period ends / cancel-by: `[FILL AT CLAIM TIME — parent only]`
- [ ] If the key is not wired, or smoke does not pass, by record/submit
  time: go to §7 (mock-only contingency). Do not claim "Nexus usage"
  that does not exist — a claimed pass is not yet proven usage.

## 1. Redeem — done by the owner (16 Dec 2026); parent picks up at §2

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
#   NEXUS_BASE_URL=<exact Nexus OpenAI-compatible base from dashboard,
#     WITHOUT a trailing /chat/completions — code appends it exactly once;
#     a pasted full endpoint (.../chat/completions) is de-duplicated>
#   NEXUS_API_KEY=<key — local .env only, never printed by any script>
#   NEXUS_MODELS=<exactly 3 distinct panel ids>   # optional: defaults to
#       glm-latest,deepseek-flash-latest,minimax-latest (documented Fireworks
#       "Latest" aliases) when left unset
#   NEXUS_ESCALATION_MODEL=<reasoning model id>   # optional: default kimi-latest
#   NEXUS_TIMEOUT_S=60                     # optional, range 1-120, per attempt
#   NEXUS_MAX_ATTEMPTS=3                   # optional, range 1-5
#   NEXUS_FALLBACK=off                     # 'mock' = labeled offline fallback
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
| §2 wired by parent (§0 claimed 16 Dec), §4 smoke exit 0 (§6 gates met) | **Variant B — Nexus live** | `NEXUS · LIVE` badge visible; claim typed live on camera; ledger frame matches dashboard proof |
| Key not yet wired (§2–§3 incomplete), or no working key by record time | **Variant A — mock-only** | `MOCK · OFFLINE DEMO` badge + per-result MOCK banner visible throughout; submission text states plainly that no live Nexus usage is claimed (the owner claiming the pass on 16 Dec is not itself usage proof) |
| §4 smoke exit 1 / rehearsal does not split after wiring | Fix and re-run §4–§6; if unresolved by deadline, fall back to Variant A with the same disclosure | Never submit Variant A footage captioned as Nexus, and never quote mock splits as a measured split rate |

Eligibility honesty: if the rules require real Nexus usage proof, a
mock-only submission may be ineligible or score as no-Nexus-usage even
though the pass was claimed on 16 Dec — claimed ≠ used. Usage proof is
the §4 smoke exit 0 + §5 ledger + §8 dashboard evidence; until the
parent produces it, this repo must not paper over the gap.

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
| Claim page asks for card/auto-renew | Owner-only step (§0, claimed 16 Dec) — agents never enter card details or accept auto-renew; parent continues at §2 with the dashboard values |
| Smoke 404s on every row with a `.../chat/completions` path in the error | Base URL pasted as the full endpoint — code de-duplicates the suffix, but the clean fix is the bare base (`.../v1`) per §2 |
| Card shows `auth` / HTTP 401, attempts 1 | Key rejected. 401 is terminal by design (never retried). Re-paste the key from the dashboard; quotes, whitespace and a `Bearer ` prefix are stripped automatically, so a bare `Bearer` means the key itself is missing |
| Card shows `rate_limited` / HTTP 429, attempts 3 | Provider rate limit (per account **and per model** — docs.fireworks.ai/serverless/rate-limits). `Retry-After` was honored and clamped to 30s; re-run, or lower concurrency. Retried 3× by default (`NEXUS_MAX_ATTEMPTS`) |
| Card shows `timeout`, attempts N | No answer within `NEXUS_TIMEOUT_S`. Raise it (max 120) or check the endpoint; a client timeout is never shown as an "uncertain" verdict |
| Card shows `not_found` / HTTP 404 | Model id or base URL is wrong. Unset `NEXUS_MODELS` to use the documented defaults (`glm-latest`, `deepseek-flash-latest`, `minimax-latest`; adjudicator `kimi-latest`) or fix the ids from the dashboard |
| Card shows `network` | Could not reach the endpoint — check `NEXUS_BASE_URL` (must be `https` for a non-local host) and connectivity |
| `/api/verdict` returns HTTP 502 | Every model call failed; the body carries per-call diagnostics (`health`, `panel`). This is deliberate: an all-failed panel must never look like a 200 unanimous result. Fix the wiring and re-run |
| Result carries `fallback_mode: "mock"` | `NEXUS_FALLBACK=mock` was set and a call failed, so the panel was re-run offline. These are **not** live verdicts and are excluded from usage proof; smoke/rehearsal/calibration refuse to run in this state |
