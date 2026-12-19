# Disagreement Engine

**Fireworks Ultra-fast Buildathon — Indie track** (build week 14–20 Dec 2026).
Submit via HackerSquad — **plan for the earlier published deadline, 21 Dec
11:59 WIB** (see "Deadline conflict" below).

Paste any claim. In Nexus mode, three independent seats verdict it via
Fireworks Nexus — each seat is a Nexus router id (`auto`, `nexus`,
`firerouter`) judging through a disclosed lens (literal / skeptic /
context), and the ledger names the open-weight model Nexus actually
routed each seat to. If they split, an adjudicator seat decides with all
the evidence on the table. The final verdict **preserves the dissent**
instead of averaging it away — and every call lands in an on-screen
cost/latency ledger with the real per-call cost Nexus returns.

> **Cold-clone default is MOCK mode** — deterministic, offline, $0, and
> badged `MOCK` in the UI, `/api/config`, CLI JSON (`"mode": "mock"`), and
> every verdict. Mock proves the demo shape only; it never claims a live
> Nexus verdict. Live mode needs the coupon-gated Nexus env below
> (placeholders only in `.env.example`). Two things a judge can check
> directly: in mock the ledger's `routed_model` **echoes the requested id**
> (`routed_model_source: "request"` — nothing is routed, and the UI footer
> says so), and a model reply with no usable `verdict` field is counted
> **unparsed**, never as a parsed "uncertain" vote.

## Deadline conflict — submit on the earlier one (verified 17 Dec 2026)

The organizer's pages disagree by three hours, so the repo plans to the
earlier time:

| Source | Deadline (UTC) | WIB |
|--------|----------------|-----|
| [what-to-submit](https://ultra-fast-buildathon.fireworks.ai/what-to-submit) | 2026-12-21 **04:59 UTC** (Sun 20 Dec 8:59 PM PST) | **21 Dec 11:59 WIB** |
| [official rules §5](https://ultra-fast-buildathon.fireworks.ai/rules) + kickoff slides | 2026-12-21 **07:59 UTC** (Sun 20 Dec 11:59 PM PST) | 21 Dec 14:59 WIB |

**Working deadline: 21 Dec 11:59 WIB.** Earlier repo docs that say "14:59 WIB"
are quoting the rules page; treat 11:59 WIB as the target and re-read both
pages on 18 Dec when the form opens. (HackerSquad's own form clock wins if it
differs again — check it at submit time.)

In Nexus mode Nexus is load-bearing, not decorative: multi-model routing +
disagreement escalation *is* the product. Remove Nexus and there is no
live panel, no split, no escalation, no ledger.

## How it works

1. **Panel** — 3 seats (`auto` / `nexus` / `firerouter` router ids),
   no shared context, each judging through a disclosed lens
   (literal / skeptic / context) and returning
   `{verdict: supported|refuted|uncertain, confidence, evidence, source_hint}`.
   Measured 19 Dec 2026: the same router answering three times converges
   (16 claims, 0 splits); lens diversity is what makes real disagreement
   visible (e.g. "A tomato is a vegetable" splits context-supported vs
   literal/skeptic-uncertain, reproducibly).
2. **Agreement score** — majority verdict + dissent list.
3. **Escalation** — any dissent (agreement < 1.0) summons the adjudicator
   seat with the full panel evidence; its verdict is final, dissent stays
   visible. Unanimous panels spend no adjudicator call. (Supported-vs-
   uncertain is the common real split on live Nexus; a supported+refuted-
   only trigger almost never fired in measurement, so it was widened
   19 Dec 2026.)
4. **Dissent** — the on-screen dissent list is every panel member **off the
   verdict of record**, so when the adjudicator overrules the panel majority
   the overruled majority is what gets marked `dissenting`. A 1-1-1 panel is
   reported as *no majority*, never as a majority/minority split.
5. **Ledger** — per-seat latency, tokens in/out, USD cost (the real
   `usage.cost` Nexus returns per call, `cost_is_estimated: false`; mock
   and cost-less responses stay labeled estimates), wall time, plus
   `routed_model` and whether the API actually reported it
   (`routed_model_source`: `api_response` | `request` (mock) | `not_returned`).
6. **Confidence** — per model and as a panel range. The verdict card's
   headline number is the adjudicator's own confidence when escalation
   fired; otherwise it is the **mean of the majority-side panel
   confidences**, and the card labels which of the two it is
   (`final_confidence_basis`). It is never presented as accuracy.

## Run it

```bash
python3 app/server.py              # terminal 1: http://127.0.0.1:8090, mock mode, $0
python3 app/cli.py "a claim"       # terminal 2: CLI verdict; --config / --history too
python3 scripts/rehearsal.py --mode mock   # fixed 10-claim splits table (mock-labeled)
python3 scripts/calibration.py --mode mock # 16-claim calibration: expected-vs-observed classes + split/escalation rates (mock gate; docs/CALIBRATION-CLAIMS.md)
python3 scripts/nexus_smoke.py "a claim"   # one-command Nexus proof: exit 2 clean with no key (never prints the key); stdout is one parseable JSON doc
python3 app/cli.py --ledger      # per-call ledger export from local history (routed model, latency, tokens, est. cost)
python3 tests/test_engine.py       # offline tests (also: tests/test_server.py, tests/test_rehearsal.py, tests/test_usage_proof.py, tests/test_calibration.py)
```

Mock mode is deterministic and offline (hash-seeded verdicts) so the demo
shape works with no key and no spend. Real mode:

```bash
ENGINE_MODE=nexus NEXUS_BASE_URL="https://api.fireworks.ai/inference/v1" \
NEXUS_API_KEY="<key>" NEXUS_MODELS="auto,nexus,firerouter" \
NEXUS_ESCALATION_MODEL="nexus" python3 app/server.py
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
Until verified, ledger cost stays an explicit estimate and `routed_model`
shows `not_returned` when the API omits it. Per the published Nexus API docs
([APIs and SDKs](https://docs.fireworks.ai/nexus/apis-and-sdks)) the
OpenAI-compatible base is `https://api.fireworks.ai/inference/v1` and the
response `model` field names the model that served the turn — that field is
exactly what `routed_model` records. The docs still do **not** confirm that
this endpoint counts as buildathon Nexus usage, so nothing here claims it.

## Status / honesty box

- Pre-build scaffold prepared 12 Dec (concept locked during that prep;
  those notes are not part of this repo);
  official build week starts 14 Dec. Per rules (new project started during
  build week; disclose substantial prior work), the submission repo is
  created fresh in build week and this scaffold is disclosed as prior
  prep, with the Nexus integration + product built 14–19 Dec.
- Application submitted 11 Dec, **APPROVED 12 Dec 06:47 WIB** (email verified). The Nexus Pass email **arrived** (owner-confirmed 15 Dec) and the owner **claimed the pass himself on 16 Dec 2026** (card/auto-renew terms accepted by the owner only; no card details are recorded in this repo). The API key reaches the parent only via a secure card — no agent receives or holds a key. Activation steps and judge evidence are in `docs/NEXUS-ACTIVATION-RUNBOOK.md`. Nexus base URL, model ids and pricing stay unverified placeholders until the parent wires the dashboard values and the §4 smoke passes; signup must use demboklowor17@gmail.com. See docs/NEXUS-INTEGRATION.md.
- **Live Nexus usage proven 19 Dec 2026** (key supplied by the owner via
  secure card, never in this repo): panel seats `auto`/`nexus`/`firerouter`
  all return 200 on `https://api.fireworks.ai/inference/v1`; direct
  open-model ids (e.g. `accounts/fireworks/models/glm-5p3`) are 403 on the
  Nexus plan ("includes the Nexus router (firerouter, nexus or auto) and
  Claude, GPT and Gemini models"), so the panel is router seats and the
  ledger records the routed open-weight model per call (observed:
  `glm-5p3`, `glm-5p3-flash`, `deepseek-v4p1-flash-1214`,
  `deepseek-v4p1-flash-1214-ultrafast`). Typical live panel: ~5–8s wall,
  3 calls, ~$0.001–0.002 real cost from `usage.cost`; a split adds the
  adjudicator call (~9s, ~$0.0018 observed). Mock remains the honestly
  labeled cold-clone default.
- **This repository has no branch protection, no CI and no releases.** Its
  `main` branch is a moving target: as of 17 Dec 2026 it is behind the open
  PR #8 / #9 / #10 / #11 branches, and judges who clone the default branch
  get an older doc set (e.g. the stale "6 rehearsal tests" / "35 offline
  tests" counts that PR #8 fixes). Anyone submitting should either merge the
  stack first or submit the exact commit SHA and say so, so the judged tree
  is reproducible.
- The submission requires **two redacted Nexus screenshots per builder**
  (Analytics → Usage, then Savings) plus a human speaker and a 180-character
  description; neither is produced by this repo. See
  `docs/SUBMISSION-PACK.md` §9 and `docs/HACKERSQUAD-FIELDS.md`.
- Ledger costs are the **real per-call `usage.cost`** in Nexus mode
  (`cost_is_estimated: false`); only mock / cost-less responses are
  estimates, and they are labeled as such.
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

## Repository hygiene

- **No license file.** The repo is public with no `LICENSE`, so judges have no
  explicit permission to reuse it (the buildathon rules ask for code you have
  permission to share). Add one before submitting if you intend the code to be
  reusable.
- **No CI.** There is no `.github/workflows/`, so the "42 tests, 5 files"
  claim in the docs is reproducible only by running the five commands in
  `docs/SUBMISSION-PACK.md` §7.1 — which is exactly what a judge will do.
- **Personal data in the docs.** `docs/NEXUS-INTEGRATION.md` and the Status
  box above name the registration email and the GitHub sign-in account. The
  buildathon rules ask that personal information stay out of public links, so
  consider redacting them to `[registered email]` / `[GitHub account]` before
  the final submission commit (the history will still contain them).
