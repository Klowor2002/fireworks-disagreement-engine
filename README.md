# Disagreement Engine

**Fireworks Ultra-fast Buildathon — Indie track** (build week 14–20 Dec 2026,
submit close 21 Dec 14:59 WIB via HackerSquad)

Paste any claim. In Nexus mode, three open-weight models verdict it
**independently** via Fireworks Nexus. If they split, a deeper reasoning
model adjudicates with all the evidence on the table. The final verdict
**preserves the dissent** instead of averaging it away — and every call
lands in an on-screen cost/latency ledger, so you can see exactly what
the truth-check cost (estimated cents; see the ledger notes below).

> **Cold-clone default is MOCK mode** — deterministic, offline, $0, and
> badged `MOCK` in the UI, `/api/config`, CLI JSON (`"mode": "mock"`), and
> every verdict. Mock proves the demo shape only; it never claims a live
> Nexus verdict. Live mode needs the coupon-gated Nexus env below
> (placeholders only in `.env.example`).

In Nexus mode Nexus is load-bearing, not decorative: multi-model routing +
disagreement escalation *is* the product. Remove Nexus and there is no
live panel, no split, no escalation, no ledger.

## How it works

1. **Panel** — 3 open-weight models, no shared context, each returns
   `{verdict: supported|refuted|uncertain, confidence, evidence, source_hint}`.
2. **Agreement score** — majority verdict + dissent list.
3. **Escalation** — only on a real conflict (supported AND refuted both
   present, including 1-1-1) does a reasoning model adjudicate with the full
   panel evidence; its verdict is final, dissent stays visible. A 2+1
   uncertain split keeps the majority verdict with dissent noted, no
   adjudicator call.
4. **Ledger** — per-model latency, tokens in/out, estimated USD cost, wall time.
5. **Degraded runs are labeled** — a failed or unparsed call becomes an
   uncertain/0% entry, so a dead key would still read "agreement 1.0".
   Every result therefore carries `degraded` and `failed_calls` (history rows
   too, `null` on rows written before the flag existed), ledger exports mark
   each row `failed`, and the UI shows a "Degraded verdict" banner instead of
   the agreement/dissent headline.

## Run it

```bash
python3 app/server.py              # terminal 1: http://127.0.0.1:8090, mock mode, $0
python3 app/cli.py "a claim"       # terminal 2: CLI verdict; --config / --history too
python3 scripts/rehearsal.py --mode mock   # fixed 10-claim splits table (mock-labeled)
python3 scripts/calibration.py --mode mock # 16-claim calibration: expected-vs-observed classes + split/escalation rates (mock gate; docs/CALIBRATION-CLAIMS.md)
python3 scripts/nexus_smoke.py "a claim"   # one-command Nexus proof: exit 2 clean with no key (never prints the key); stdout is one parseable JSON doc
python3 app/cli.py --ledger      # per-call ledger export from local history (routed model, latency, tokens, est. cost)
python3 tests/test_engine.py       # offline tests (also: tests/test_server.py, tests/test_server_robustness.py, tests/test_nexus_hardening.py, tests/test_rehearsal.py, tests/test_usage_proof.py, tests/test_calibration.py)
```

Mock mode is deterministic and offline (hash-seeded verdicts) so the demo
shape works with no key and no spend. Real mode:

```bash
ENGINE_MODE=nexus NEXUS_BASE_URL="<nexus-openai-compatible-base>" \
NEXUS_API_KEY="<key>" NEXUS_MODELS="<m1>,<m2>,<m3>" \
NEXUS_ESCALATION_MODEL="<reasoning-model>" python3 app/server.py
```

Copy `.env.example` to `.env` (0600, gitignored) as a checklist and source it
(`set -a; . ./.env; set +a`) — the server does not auto-load `.env`, the vars
must be in the process environment. `NEXUS_TIMEOUT_S` (optional, default 60,
range 1–120) bounds each Nexus call attempt. **Still to verify by the
parent once the key is wired** (the owner claimed the Nexus Pass himself
on 16 Dec 2026; the key reaches the parent only via a secure card — no
agent holds it — see Status box and `docs/NEXUS-ACTIVATION-RUNBOOK.md`):
exact Nexus base URL, open-weight model ids, and whether usage/pricing
is returned per call. `NEXUS_BASE_URL` is the OpenAI-compatible base
(without a trailing `/chat/completions`; a pasted full endpoint is also
accepted and de-duplicated — the code appends `/chat/completions` once).
It must be `https` unless the host is loopback (`localhost`, `127.0.0.0/8`,
`::1`), because plain http to a remote host would put `NEXUS_API_KEY` on the
wire in cleartext. The client never follows a redirect to another host or
scheme, ignores `http_proxy`/`https_proxy`, and redacts the key from error
strings. The server binds `127.0.0.1` only and answers `403` to a `Host`
header that is not a loopback name (DNS-rebinding gate; add a tunnel
hostname with `ENGINE_ALLOWED_HOSTS=host1,host2`).
Until verified, ledger cost stays an explicit estimate and `routed_model`
shows `not_returned` when the API omits it.

## Status / honesty box

- Pre-build scaffold prepared 12 Dec (concept locked during that prep;
  those notes are not part of this repo);
  official build week starts 14 Dec. Per rules (new project started during
  build week; disclose substantial prior work), the submission repo is
  created fresh in build week and this scaffold is disclosed as prior
  prep, with the Nexus integration + product built 14–19 Dec.
- Application submitted 11 Dec, **APPROVED 12 Dec 06:47 WIB** (email verified). The Nexus Pass email **arrived** (owner-confirmed 15 Dec) and the owner **claimed the pass himself on 16 Dec 2026** (card/auto-renew terms accepted by the owner only; no card details are recorded in this repo). The API key reaches the parent only via a secure card — no agent receives or holds a key. Activation steps and judge evidence are in `docs/NEXUS-ACTIVATION-RUNBOOK.md`. Nexus base URL, model ids and pricing stay unverified placeholders until the parent wires the dashboard values and the §4 smoke passes; signup must use demboklowor17@gmail.com. See docs/NEXUS-INTEGRATION.md.
- **No Nexus key exists in this repo and no live Nexus usage is claimed by agents** — mock mode remains the flawless, honestly labeled default until the parent wires the key and the smoke passes.
- Costs in the ledger are **estimates** until Nexus pricing is wired from
  the dashboard; the UI says so.
- AI assistance disclosed per rules (built with an AI coding assistant).

**Judge runbook + submission pack:** `docs/SUBMISSION-PACK.md` (cold-clone
steps with expected outputs, 90-second demo scripts, honest limitations).
**Nexus activation (pass claimed by owner 16 Dec; parent wires the key via secure card):**
`docs/NEXUS-ACTIVATION-RUNBOOK.md`. Rehearsal harness: `scripts/rehearsal.py`;
one-command live proof: `scripts/nexus_smoke.py`.

## Cut list (ship discipline)

No accounts, no history DB beyond a local log, no extension. English +
Indonesian claims. Demo-ready target 19 Dec (clash week: Fiber/Cortensor/
Code Olympics, per the buildathon rules).

## Prior-work disclosure

Concept research, architecture prep, and an initial mock-mode scaffold were
prepared 12–13 Dec 2026, before build week. The public repository was created
in build week (14 Dec 2026); Nexus wiring, rehearsal-claim measurement, demo,
and submission hardening happen in build week. Mock mode is deterministic and
labeled as mock wherever it appears; no real model verdict is claimed from it.
