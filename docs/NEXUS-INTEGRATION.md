# Nexus integration route — Disagreement Engine

## Approval (verified 2026-12-12 22:10 WIB, Gmail demboklowor17@gmail.com)
- APPROVED: "Your Fireworks Ultra-fast Buildathon registration is approved!"
  from fireworks-ultra-fast-buildathon-no-reply@hackersquad.io,
  sent 2026-12-12 06:47 WIB. Build week Dec 14–20.
- Dashboard: https://ultra-fast-buildathon.fireworks.ai/dashboard/invite-friends
  (invite link in approval email; sign-in route = GitHub kingklowor-zkv,
  NEVER Google — see ../../STATE.md).
- Next steps in email: Discord https://discord.gg/fireworks-ai,
  calendar https://ultra-fast-buildathon.fireworks.ai/#schedule,
  and WAIT: Mon Dec 14 an email arrives with coupon code + redemption
  instructions for 7 free days of Fireworks Nexus. Nexus signup MUST use
  the exact same email: demboklowor17@gmail.com.
- Optional booster: 5 invited friends registered = Ultra-fast access Day 0;
  20 = also one $1,000 raffle entry. Optional, no judging points.

## Integration shape (built now, wired at coupon arrival)
- Code is env-configured OpenAI-compatible: `ENGINE_MODE=nexus`,
  `NEXUS_BASE_URL`, `NEXUS_API_KEY`, `NEXUS_MODELS` (3 open-weight panel),
  `NEXUS_ESCALATION_MODEL`. See ../.env.example. Key never committed/logged;
  `/api/config` + `cli.py --config` show wiring booleans only.
- `_nexus_call` posts `{base}/chat/completions`, retries 429/503 with
  backoff, records usage tokens + `routed_model` (model field returned by
  the API) per call into the ledger — that ledger + history.jsonl is the
  demo-side evidence matching the private Nexus usage-proof screenshot.
- ⚠️ UNVERIFIED until Dec 14 coupon/redemption docs: exact Nexus base URL,
  model ids available under Nexus Auto open-weights-only, per-call pricing
  (ledger cost stays marked estimated), and whether redemption asks for a
  card hold / auto-renew. General Fireworks inference API
  (api.fireworks.ai/inference/v1, accounts/fireworks/models/<id>) is a
  candidate surface only — do NOT assume it equals Nexus or that usage
  there counts as Nexus usage proof. Verify from the redemption email /
  Nexus dashboard first.
- ⛔ PAY RULE gate at redemption: if a card hold, paid plan, or auto-renew
  is required to claim the 7 free days, STOP — that is Rendi's explicit
  decision, never assumed. No card step has been taken.

## Dec 14 wiring checklist (agent)
1. Read coupon email (Gmail demboklowor17@gmail.com); redeem with same email.
2. Card/auto-renew check → PAY RULE stop if present.
3. From Nexus dashboard/docs: base URL, 3 open-weight model ids +
   1 reasoning escalation id, pricing → fill .env (0600, uncommitted),
   update PRICES in app/engine.py.
4. Smoke: `cli.py --config` ready_for_nexus=true → one real claim →
   panel + escalation + ledger with routed_model names; screenshot usage
   dashboard (redacted) for HackerSquad private proof.
5. Fresh public GitHub repo in build week; disclose 12 Dec pre-build
   scaffold as prior prep (rules: new project in build week + disclose
   substantial prior work). Demo video by 19 Dec; submit close
   21 Dec 14:59 WIB via HackerSquad.
