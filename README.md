# Disagreement Engine

**Fireworks Ultra-fast Buildathon — Indie track** (build week 14–20 Dec 2026,
submit close 21 Dec 14:59 WIB via HackerSquad)

Paste any claim. Three open-weight models verdict it **independently** via
Fireworks Nexus. If they split, a deeper reasoning model adjudicates with all
the evidence on the table. The final verdict **preserves the dissent** instead
of averaging it away — and every call lands in an on-screen cost/latency
ledger, so you can see exactly what the truth-check cost (cents).

Nexus is load-bearing, not decorative: multi-model routing + disagreement
escalation *is* the product. Remove Nexus and there is no panel, no split,
no escalation, no ledger.

## How it works

1. **Panel** — 3 open-weight models, no shared context, each returns
   `{verdict: supported|refuted|uncertain, confidence, evidence, source_hint}`.
2. **Agreement score** — majority verdict + dissent list.
3. **Escalation** — on any split, a reasoning model adjudicates with the full
   panel evidence; its verdict is final, dissent stays visible.
4. **Ledger** — per-model latency, tokens in/out, estimated USD cost, wall time.

## Run it

```bash
python3 app/server.py              # terminal 1: http://127.0.0.1:8090, mock mode, $0
python3 app/cli.py "a claim"       # terminal 2: CLI verdict; --config / --history too
python3 tests/test_engine.py       # offline tests (also: python3 tests/test_server.py)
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
range 1–120) bounds each Nexus call attempt. **Verify at kickoff (14 Dec):** exact Nexus base URL,
open-weight model ids, whether usage/pricing is returned per call, and that
claiming the Nexus pass needs no card hold / auto-renew (PAY RULE gate —
if a card is required, that is the builder's explicit decision, not assumed).

## Status / honesty box

- Pre-build scaffold prepared 12 Dec (concept locked during that prep;
  those notes are not part of this repo);
  official build week starts 14 Dec. Per rules (new project started during
  build week; disclose substantial prior work), the submission repo is
  created fresh in build week and this scaffold is disclosed as prior
  prep, with the Nexus integration + product built 14–19 Dec.
- Application submitted 11 Dec, **APPROVED 12 Dec 06:47 WIB** (email verified). Nexus promo-code email expected Mon 14 Dec (US time; 14 Dec 08:26 WIB heads-up email said it comes separately "tomorrow" from Sunday PT); signup must use demboklowor17@gmail.com. See docs/NEXUS-INTEGRATION.md.
- No registration/payment/card step taken by this scaffold.
- Costs in the ledger are **estimates** until Nexus pricing is wired from
  the dashboard; the UI says so.
- AI assistance disclosed per rules (built with an AI coding assistant).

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
