# Nexus integration route — Disagreement Engine

## Update 16 Dec 2026 (owner): pass claimed by the owner himself
- The Nexus Pass email arrived 15 Dec; the owner **claimed the pass
  himself on 16 Dec 2026**, completing the claim page's **card +
  auto-renew after the 7 free days** step himself (no card details are
  recorded in this repo). The API key reaches the parent only via a
  secure card — no agent receives or holds a key, and the PAY RULE
  below still stops any agent from touching card/billing steps. Exact
  activation steps, the one-command smoke (`scripts/nexus_smoke.py`),
  the per-call ledger export (`app/cli.py --ledger`), judge evidence,
  and the mock-only demo contingency live in
  `docs/NEXUS-ACTIVATION-RUNBOOK.md`. Mock mode remains the default
  until the parent wires the dashboard values and smoke passes (§0
  claimed by the owner — but claimed is not yet proven usage).

## Approval (verified 2026-12-12 22:10 WIB, Gmail demboklowor17@gmail.com)
- APPROVED: "Your Fireworks Ultra-fast Buildathon registration is approved!"
  from fireworks-ultra-fast-buildathon-no-reply@hackersquad.io,
  sent 2026-12-12 06:47 WIB. Build week Dec 14–20.
- Dashboard: https://ultra-fast-buildathon.fireworks.ai/dashboard/invite-friends
  (invite link in approval email; sign-in route = GitHub kingklowor-zkv,
  NEVER Google).
- Next steps in email: Discord https://discord.gg/fireworks-ai,
  calendar https://ultra-fast-buildathon.fireworks.ai/#schedule,
  and WAIT: Mon Dec 14 an email arrives with coupon code + redemption
  instructions for 7 free days of Fireworks Nexus. Nexus signup MUST use
  the exact same email: demboklowor17@gmail.com.
- Optional booster: 5 invited friends registered = Ultra-fast access Day 0;
  20 = also one $1,000 raffle entry. Optional, no judging points.

## Integration shape (hardened 17 Dec 2026 — PR "nexus wiring hardening")
- Code is env-configured OpenAI-compatible: `ENGINE_MODE=nexus`,
  `NEXUS_BASE_URL`, `NEXUS_API_KEY`, optional `NEXUS_MODELS` (exactly 3
  distinct panel ids — enforced with a friendly error otherwise),
  `NEXUS_ESCALATION_MODEL`, `NEXUS_TIMEOUT_S` (default 60, 1–120),
  `NEXUS_MAX_ATTEMPTS` (default 3, 1–5), `NEXUS_FALLBACK` (`off`|`mock`).
  See ../.env.example. The server does NOT auto-load `.env`: source it
  (`set -a; . ./.env; set +a`) or export the vars. Key never committed/logged;
  `/api/config` + `cli.py --config` show wiring booleans, model names, the
  model-id source (`env` / `default-nexus` / `default-mock`), the retry policy,
  `missing_nexus_vars` and `config_problems` — never the key value and never
  the base URL (a URL can embed a token; only a boolean is reported).
- **Env handling.** Values are normalized: surrounding quotes, stray
  whitespace and a pasted `Bearer ` prefix are stripped (a bare `Bearer`
  counts as unset). A key containing a character that cannot legally sit in an
  HTTP header fails at preflight with a fixable message. `NEXUS_BASE_URL`
  must be `https` for a non-local host — the bearer token is never sent in
  cleartext (plaintext http is allowed for loopback only).
- **Model ids.** Unset `NEXUS_MODELS`/`NEXUS_ESCALATION_MODEL` default, in
  nexus mode, to real documented Fireworks ids: panel `glm-latest`,
  `deepseek-flash-latest`, `minimax-latest`; adjudicator `kimi-latest`
  (docs.fireworks.ai/nexus/open-models; the public catalog at
  `GET /v1/serverless/models` mirrors them). They are version-tracking
  aliases, not pinned snapshots; availability on the account is never assumed
  — an unavailable id surfaces as a visible `not_found` error entry. Mock mode
  keeps the `model-a/b/c` placeholders because the mock panel is hash-seeded
  by (claim|model) and the calibration expectations depend on those names.
  The requested id is what goes on the wire; `routed_model` is only ever the
  id the API returned (`not_returned` when absent), never a copy.
- **Timeout / retry.** `NEXUS_TIMEOUT_S` bounds one attempt.
  `_nexus_call` posts `{base}/chat/completions` (a pasted full endpoint is
  de-duplicated), fresh request per attempt, and retries only
  `429/500/502/503/504` (Fireworks guides/reliability) with exponential
  backoff + jitter; `Retry-After` (delta-seconds or HTTP-date) on 429/503 is
  honored and clamped to 30s, with the clamp reported in the error entry.
  `401/403/404/400/402` are terminal — a rejected key is never retried. A
  response larger than 1 MiB and a non-JSON 200 body are protocol errors, not
  verdicts. A client-side timeout surfaces as `error_kind: "timeout"`, never
  as an uncertain verdict.
- **Never a silent fallback.** Every failed call is a visible error entry
  (`error_kind`, `error_status`, attempts, retryable, `error_detail` = the
  provider's own non-secret message, null tokens/cost — never a fabricated 0).
  A partial failure keeps the surviving live verdicts (HTTP 200 +
  `health.failed`); a run where **every** call failed returns **HTTP 502** with
  the per-call diagnostics, because three uncertain fallbacks at
  `agreement 1.0` otherwise read as a real unanimous verdict. The only
  automatic fallback is explicit: `NEXUS_FALLBACK=mock` re-runs the panel
  offline and labels it `fallback_mode: "mock"` + `fallback_from: "nexus"`
  per entry + `fallback_errors`; `nexus_smoke.py`, `rehearsal.py` and
  `calibration.py` all refuse to run while it is set, and a fallback entry is
  counted as a failed call everywhere. Error strings are scrubbed of the key
  as defense in depth.
- Per call the ledger records usage tokens + `routed_model` + attempts. That
  ledger + history.jsonl is the demo-side evidence matching the private Nexus
  usage-proof screenshot.
- ⚠️ UNVERIFIED until the parent wires the claimed pass (claimed by the
  owner 16 Dec) and dashboard/redemption docs confirm: exact Nexus base URL,
  model ids available under Nexus Auto open-weights-only, per-call pricing
  (ledger cost stays marked estimated), and whether redemption asks for a
  card hold / auto-renew. General Fireworks inference API
  (api.fireworks.ai/inference/v1, accounts/fireworks/models/<id>) is a
  candidate surface only — do NOT assume it equals Nexus or that usage
  there counts as Nexus usage proof. Verify from the redemption email /
  Nexus dashboard first.
- ⛔ PAY RULE gate at redemption: if a card hold, paid plan, or auto-renew
  is required to claim the 7 free days, STOP — that is Rendi's explicit
  decision, never assumed. (Done: the owner claimed the pass himself on
  16 Dec 2026; agents take no card/billing step and hold no key.)

## Dec 14 wiring checklist (agent)
1. Read coupon email (Gmail demboklowor17@gmail.com); redeem with same
   email — done by the owner himself (runbook §0; claimed 16 Dec 2026).
2. Card/auto-renew check → PAY RULE stop for agents if present (owner step).
3. From Nexus dashboard/docs: base URL, 3 open-weight model ids +
   1 reasoning escalation id, pricing → fill .env from .env.example
   (0600, uncommitted; placeholders only in the committed example), source
   it into the shell environment (the server does not auto-load .env),
   update PRICES in app/engine.py.
4. Smoke: `cli.py --config` ready_for_nexus=true → one real claim →
   panel + escalation + ledger with routed_model names; screenshot usage
   dashboard (redacted) for HackerSquad private proof.
5. Fresh public GitHub repo in build week; disclose 12 Dec pre-build
   scaffold as prior prep (rules: new project in build week + disclose
   substantial prior work). Demo video by 19 Dec; submit close
   21 Dec 14:59 WIB via HackerSquad.
