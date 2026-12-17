# Demo plan — Disagreement Engine (target record 19 Dec, submit 21 Dec 14:59 WIB)

Rules shape: problem → walkthrough incl. Nexus use → working demo with real
input → "My favorite feature about Fireworks Nexus is…". Length/presenter/
language/captions still pending in rules — re-check 14 Dec, default ≤2 min,
screen + voiceover, English with captions burned in.

## Script (90 seconds)
1. **0:00 Problem (10s)** — "One model gives you one confident answer. When
   it's wrong, it sounds exactly the same."
2. **0:10 Real input (15s)** — paste a live viral claim (pick same-day,
   verifiable, splits models in rehearsal; keep 2 backups). English or
   Indonesian claim both fine — Indonesian claim = locale novelty beat.
3. **0:25 Panel splits (25s)** — three verdict cards appear together on
   screen (backend calls run independently/in parallel; the UI renders
   panel + escalation + ledger in one response — see timing proof below);
   narrate the split card by card. Show routing/model names.
4. **0:50 Escalation + dissent (20s)** — reasoning model adjudicates;
   final verdict; dissent still visible — "we don't average away the
   disagreement, we show it."
5. **1:10 Ledger (10s)** — per-model latency/cost, total cents. This frame
   must match the private Nexus usage-proof screenshot (models + usage in
   build window + savings note).
6. **1:20 Close (10s)** — "My favorite feature about Fireworks Nexus is…"
   (routing 3 open models + escalation in one surface — finish from real
   build-week experience, not scripted hype).

## Variant A timing proof (measured 15 Dec 2026, mock, localhost)

Measured on CPython 3.12.3 on a Linux x86_64 machine against the actual
commands/UI (server timings are localhost; re-run the commands to reproduce
on the recording machine). Mock verdicts are deterministic; latencies vary
by machine load but the orders of magnitude below are the claim.
Re-verified 16 Dec 2026 (same machine class, mock): startup-to-health
56ms; warm `GET /` 0–1ms ×3 (22,737 bytes — page size at that date; it is
24,884 bytes after the 17 Dec audit fixes, see `docs/DEMO-VIDEO-PACK.md`);
`POST /api/verdict` Eiffel
168ms ×3 (panel 78/82/53ms, escalation 84ms, cost $0.000208); CLI
0.21–0.24s ×3; browser (Playwright-core + system Chromium) cold first
load 3.80s, chip→textarea 90ms, click→render 232ms, mock badge/banner/
dissent all present.

| Beat (budget) | Actual command / event | Measured | Verdict vs budget |
|---|---|---|---|
| 0:00 Landing (10s) | `python3 app/server.py` → first healthy `/health`; warm `GET /` | startup-to-health **58ms**; warm `GET /` median **1ms** (3 runs: 2/1/0ms, 22,737 bytes at that date); cold browser launch + first load **3.62s** (one-time, pre-record) | Fits. Open the browser before recording; on-camera landing is then instant |
| 0:10 Paste claim (15s) | Click Eiffel sample chip (or type), then "Convene the panel" | chip → textarea filled automated **<50ms**; verified claim text exact in browser run | Fits — the 15s is presenter typing/narration, system adds ~0s |
| 0:25 Panel splits (25s) | `POST /api/verdict` (Eiffel): 3 panel calls in parallel, then UI renders | HTTP median **168ms** (3 runs: 169/168/168ms); panel latencies 78/82/53ms; browser click→panel+escalation+ledger rendered **251ms** | Fits with ~24.7s headroom. **Honest nuance:** cards do not stream in one-by-one — one response renders verdict, panel, escalation and ledger together (`app/server.py` `run()`), so narrate section-by-section over the single render |
| 0:50 Escalation (20s) | Escalation call inside the same POST (sequential after panel) | **84ms** of the 168ms wall (ledger row `model-reasoning`); adjudication section visible in the same browser render | Fits with ~19.8s headroom (narrate/scroll to the adjudication card) |
| 1:10 Ledger (10s) | Same response's ledger (0 extra calls); cross-check `python3 app/cli.py --ledger` | on-screen ledger **0ms** extra; CLI export cold process **0.05s** elapsed; Eiffel run = 4 calls, $0.000208, `cost_is_estimated: true` | Fits |
| 1:20 Close (10s) | Narration only | **0s** system | Fits |

**Total on-camera system latency ≈ 0.25s** (click → everything rendered)
against the 90s script: the remaining ~89.7s is presenter pacing, so the
Variant A cut fits its beats with wide headroom. Context bulk timings:
CLI Eiffel run 0.22–0.24s (×3); rehearsal harness 10 claims **1.44s** total;
calibration harness 16 claims **1.60s** in-report elapsed (1.9s wall incl.
server spawn). Browser evidence (Playwright-core/Chromium drive of the real
UI): badge `MOCK · OFFLINE DEMO`, MOCK-verdict banner, `model-c said refuted`
dissent, adjudication card and 4-call ledger all present; final verdict
`supported`.

**Variant B caveat:** these are mock numbers. Live Nexus latency is *not*
proven here — each call attempt can take up to `NEXUS_TIMEOUT_S` (default
60s, range 1–120) plus 429/503 retries, which could overrun a beat if the
provider is slow. Time the live smoke + live rehearsal before recording
Variant B (runbook §4/§6); if a live POST threatens the beats, hold on the
loading state honestly or pick another claim — never fake live timing.

## Rehearsal gates
- [x] Nexus Pass claimed by the owner himself on 16 Dec 2026 (owner
      card/auto-renew step only — agents take NO card step and hold no
      key; PAY RULE + `docs/NEXUS-ACTIVATION-RUNBOOK.md` §0). Until the
      parent wires the key (via secure card) and smoke passes: Variant A
      mock-only contingency with honest no-Nexus-usage disclosure
      (submission-pack §5) — claimed is not yet proven usage
- [ ] Real model ids + pricing wired; ledger cost = dashboard-consistent
- [ ] 3 rehearsal claims: one clear-supported, one clear-refuted, one split
- [ ] Calibration gate: `python3 scripts/calibration.py` mock 16/16 with
      split 8/16 (0.50) / escalation 4/16 (0.25) vs expected
      (`docs/CALIBRATION-CLAIMS.md`); Variant A timing proof above re-checked
      on the recording machine
- [ ] Record at ≥1280×720, measure file (resolution/bitrate/duration),
      watch whole cut before calling it ready
- [ ] Public GitHub repo (fresh, build week) + HackerSquad draft by 19 Dec
- [ ] Usage-proof screenshot redacted, models/spend visible, note linking
      activity to project
