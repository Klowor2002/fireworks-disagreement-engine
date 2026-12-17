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

## Integration shape (built now, wired at coupon arrival)
- Code is env-configured OpenAI-compatible: `ENGINE_MODE=nexus`,
  `NEXUS_BASE_URL`, `NEXUS_API_KEY`, `NEXUS_MODELS` (exactly 3 distinct
  open-weight panel ids — enforced with a friendly error otherwise),
  `NEXUS_ESCALATION_MODEL`, optional `NEXUS_TIMEOUT_S` (default 60, 1–120).
  See ../.env.example. The server does NOT auto-load `.env`: source it
  (`set -a; . ./.env; set +a`) or export the vars. Key never committed/logged;
  `/api/config` + `cli.py --config` show wiring booleans, model names,
  `missing_nexus_vars` and `config_problems` — never the key value.
- `_nexus_call` posts `{base}/chat/completions` (a pasted full endpoint
  ending `/chat/completions` is de-duplicated so the suffix is never
  doubled; fresh request per attempt,
  `NEXUS_TIMEOUT_S` per attempt), retries 429/503 up to 3 attempts with
  backoff (1.5s, 3s), records usage tokens + `routed_model` (model field returned by
  the API; `not_returned` when absent) per call into the ledger, plus the
  attempt count. Tokens/cost are `null` (shown "—") when the API returns no
  usable `usage`, never a fabricated 0 — that ledger + history.jsonl is the
  demo-side evidence matching the private Nexus usage-proof screenshot.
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
