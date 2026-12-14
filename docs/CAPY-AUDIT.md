# Capy audit — Disagreement Engine (thread jam_01M9ND18YNZ99CNB2RG6AVP6Z5, 2026-12-12)

## Verdict

The concept fits Indie well **only if Nexus is visibly the runtime**, not just how you coded it. Your design is stronger than most entries on that point — 3 independent verdicts + adjudication is real Nexus work — but right now one unverified API surface on 14 Dec can sink both the demo and eligibility. Rules confirm: Indie is judged on Nexus use (required), originality, ambition, works end-to-end; verified Nexus use gates prize eligibility while token/spend/savings earn **zero points**; and you must separately submit a redacted Nexus dashboard screenshot matching your registered account, models, and build-window usage ([rules](https://ultra-fast-buildathon.fireworks.ai/rules), [what to submit](https://ultra-fast-buildathon.fireworks.ai/what-to-submit)). Your in-app ledger does not replace that.

## 1) Top 5 risks

**1. The 14 Dec unknown is an eligibility risk, not just a coding risk.** Base URL, model IDs, `routed_model` field name/shape, `usage` object, JSON-mode support, coupon rate limits, and card-hold behaviour are all unverified — and your ledger, `/api/config`, and README all depend on those exact shapes. If you build the UI/parser against assumed OpenAI shapes first, you discover the divergence with ~5 days left and a UI built on sand. Worse: if Nexus Auto routing returns its own model names, your requested IDs in the ledger won't match the dashboard screenshot organizers require.

**2. The interesting demo path has the worst latency.** Consensus = 3 calls. Split = 3 + adjudicator, and that's exactly the moment judges watch closest. If the stdlib server is sequential (or `http.server` without threading), that's 4× single-call latency with a frozen page. Add one 429-with-backoff on the adjudicator and a 60s+ dead screen reads as "broken" in a video, even if it eventually returns. Live-flavour latency variability is your proof of real Nexus calls — but only if the UI shows progress; silent waiting looks like a hang.

**3. Uncalibrated confidence + anchored adjudication can produce a confidently wrong headline.** Averaging confidence across 3 different models is meaningless and judges *will* notice. The adjudicator sees the other verdicts, so it tends to ratify the majority — making "dissent preserved" theatrical rather than functional. And with no retrieval, "evidence" is model-asserted prose: one invented citation/URL/date in evidence JSON, spot-checked by a judge, destroys credibility for the whole run. A judge pasting one obscure/adversarial claim where all 3 hallucinate agreement is your worst case.

**4. Three different Nexus stories can contradict each other.** (a) Coding agent connected to Nexus, (b) runtime models via Nexus/OpenAI-compat endpoint, (c) private dashboard proof. The submission asks for coding agent + Nexus model option per builder *and* dashboard spend. If (a) used Nexus Auto closed models while (b) used open-weight hosted models, an unexplained mix looks incoherent. Pick one story on 14 Dec and document which usage belongs to which.

**5. Judge reproduction defaults the wrong way.** If default mode is mock, a judge's first run proves nothing about Nexus and looks fake. If default is nexus with no keys configured, the judge gets errors and marks it broken end-to-end. Either way `/api/config` showing hardcoded "connected: true" is worse than useless — it's fabrication-adjacent under rules §8, which disqualifies fabricated usage evidence.

## 2) Fixes, ranked by impact/effort (~4 effective days)

| # | Fix | Effort |
|---|---|---|
| 1 | **14 Dec, first 90 min: standalone probe before any UI work.** One call per model (3 verifiers + reasoning): log HTTP status, requested vs `routed_model` verbatim, usage keys, finish_reason, latency, raw error bodies. Freeze exact env-var names from *that*. If `routed_model` is absent, ledger shows `not_returned` — never copy the requested name into it. | ~1–2h, highest impact |
| 2 | **Parallelise + show progress.** `ThreadPoolExecutor(3)`, per-call timeout ~25s, frontend renders 3 pending cards instantly on submit. If time allows, job-id polling (`POST` → 202, poll status) so cards fill as each model lands; if not, an elapsed-time ticker so the page never looks frozen. | 2–3h |
| 3 | **Explicit fallback ladder, never silent.** Live Nexus → labelled replay of a recorded real run (timestamp + original `routed_model`s shown) → labelled LITE mock. A 429 shows an error card on that model while the other two still render. Silent mock fallback is the single most disqualifying-looking behaviour available to you. | ~1h |
| 4 | **Parser hardening.** Strip fences, `json.loads`, validate enum/confidence∈[0,1], one repair-retry max (and ledger it). `parse_failed` is a distinct state from `uncertain` — never silently drop a model; agreement score must say "2 of 3 parsed." Store truncated raw response in the JSONL. | ~2h |
| 5 | **Publish your agreement/adjudicator matrix in the UI.** E.g. 3×same → consensus, no adjudicator spend; supported+refuted both present → adjudicate; 2 supported + 1 uncertain → majority, dissent noted, no escalation. Show confidence as a range, never an average. Adjudicator prompt: evaluate each side's evidence *before* committing to a label, and quote the dissent it overrules. | ~30m |
| 6 | **Evidence honesty.** Prompt forbids URLs/citations ("no invented sources"); label all evidence "model-provided, not retrieved"; strip any URL a model returns anyway. | ~30m |
| 7 | **Ledger integrity.** `mode` field per run (`nexus`/`mock`/`replay`) in JSONL — filterable, never mixed silently. Tokens from `usage` only, `null` not `0` when absent. Cost only if pricing verified that day; otherwise "— pricing unverified (14 Dec)". | ~1h |
| 8 | **Judge-proof README + defaults.** `python server.py` defaults to a clearly badged mock needing zero keys; `.env.example` with variable names only; curl example with the real 14 Dec probe output shape. | ~1h |
| 9 | **Rehearsal bank, 15 Dec.** Run ~12 claims via CLI, record split rate/latency/errors, pick demo claims by *observed* behaviour (see §3), repeat top picks twice to check stability. | ~1h |
| 10 | **Submission packet on 19 Dec, not 20th:** public repo, dashboard screenshot (dates + models + spend visible, key/billing redacted), video with uncut real input, coding-agent disclosure, and the required "My favorite feature about Fireworks Nexus is…" line. | half day incl. video |

## 3) Rehearsal claims

1. **Clear-supported:** *"The Eiffel Tower was completed in 1889 and served as the entrance arch to the 1889 World's Fair in Paris."* Expected: 3× supported, high confidence, no adjudicator. Why: instantly verifiable by any judge, proves the fast consensus path and the cheap 3-call ledger, and calibrates the demo in the first 15 seconds. Trivial is a feature here — it's your opener, not your thesis.
2. **Clear-refuted:** *"The Great Wall of China is visible to the naked eye from the Moon, unaided."* Expected: 3× refuted. Why: the classic myth every model knows cold; running supported→refuted back-to-back proves the engine isn't a yes-machine and demonstrates label polarity cleanly, still with no adjudicator call.
3. **Likely model-split:** *"Nasi goreng was originally invented in Indonesia."* (*"Nasi goreng pertama kali diciptakan di Indonesia."*) Expected pattern: some supported (national-dish identity), some uncertain/refuted (fried-rice technique/precursors trace to China). Why it demos well: the dissent is genuine historiography, not model error — technique origin vs. the modern Indonesian form (kecap manis, named variants). The adjudicator earns its fee by making exactly that distinction, and preserved dissent on screen looks substantive.

Caveat: these are predicted patterns, not guarantees. Verify on 15 Dec; if #3 comes back unanimous, your backup split candidate is *"Eating spicy food is a main cause of stomach ulcers"* (old conventional wisdom vs. H. pylori/NSAID evidence) — but only promote whichever one **actually splits in rehearsal**, twice.

## 4) What makes the usage proof unconvincing

- **Ledger ≠ proof.** Organizers require the private dashboard screenshot matched to your registered account; a self-reported JSONL, however pretty, is not verification and earns no points for spend/tokens.
- **Indistinguishable modes.** Mock, replay, and live runs mixed in one history file — or a video cut between submit and result — reads as staged. Rules explicitly require a real run on screen with real input.
- **Fabricated-looking fields:** `routed_model` copied from the request when the API didn't return it; costs computed from guessed pre-14-Dec pricing; token counts of 0 or where prompt+completion ≠ total; identical latencies/confidences across models (mock fingerprints).
- **`/api/config` as assertion.** Hardcoded connected/model status that wasn't derived from a probe that day.
- **Hidden retries.** Backoff/repair retries that don't appear in the ledger understate tokens and overstate reliability.
- **Conflated Nexus stories** (§1.4): dashboard models that match neither your ledger nor your declared model option, with no note explaining requested-vs-routed.

**Bottom line:** spend 14 Dec morning on the probe (fix #1) and freeze everything else around what it actually returns; parallelise + progress UI (#2) and the labelled fallback ladder (#3) are your demo insurance; the agreement matrix and evidence honesty (#5–6) are what separate "three chatbots voted" from a judgement tool. Everything else is polish you can trade away.
