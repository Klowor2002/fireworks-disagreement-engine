# Demo round 2 — word-for-word script, hostile-judge Q&A, claim bank (17 Dec 2026)

Companion to `docs/DEMO-VIDEO-PACK.md` (round 1, stacked PR #10). Round 2 adds
what round 1 did not have: a speakable word-for-word narration script, a
hostile-judge Q&A rehearsed against the actual code/UI, a measured claim bank
(all 10 sample chips), and new committed screenshots for the states round 1
only described — Indonesian-claim flow, unanimous/no-dissent flow, mid-flight
loading, and the honest **Nexus-not-configured** gate (badge + error card).

**Honesty frame (unchanged):** no agent holds a Nexus key; **no live Nexus
usage is claimed**. Everything recorded 17 Dec below is mock mode
(`MOCK · OFFLINE DEMO` badge + `MOCK verdict:` banner in every shot). Live
wording in the script is bracketed and may only be spoken after
`scripts/nexus_smoke.py` exits 0 (`docs/NEXUS-ACTIVATION-RUNBOOK.md`).

## 1. Word-for-word script — 2:20 target, ≤2:30 cap

Read the bracketed numbers off *your* screen if your run differs; in mock the
panel confidences/latencies are deterministic, wall-clock totals vary by
≤ a few ms (Eiffel ledger wall measured 166–169ms across rounds 1–2).
Pace ≈140 wpm; pauses are the scrolls in round 1 §1.

> **[0:00–0:15 · S1 landing, badge settled]**
> “One model gives you one confident answer. When it's wrong, it sounds
> exactly the same. So I built the opposite surface — don't average the
> disagreement away. Paste any claim, English or Indonesian, and three
> models verdict it independently, with no shared context.”
>
> **[0:15–0:35 · S2 chip → Convene]**
> “I'll click a sample so this rehearsal is reproducible — ‘The Eiffel Tower
> was completed in eighteen eighty-nine.’ Convene the panel. Watch the top
> right and the yellow banner: this rehearsal backend is the deterministic
> offline mock, badged MOCK, zero dollars. Same screens, same flow — the
> live cut swaps in Nexus only after the one-command smoke passes.”
>
> **[0:35–1:00 · S3 verdict of record + dissent]**
> “Verdict of record: Supported. Agreement sixty-seven percent, three of
> three parsed, confidence range fifty-eight to eighty-seven — and the
> minority is not averaged away: ‘Panel minority preserved: model-c said
> refuted — kept on the record, not averaged away.’ The banner says it
> plainly: ‘MOCK verdict: deterministic offline demo — not a live Nexus
> model call. Costs are estimates.’”
>
> **[1:00–1:25 · S4 panel cards]**
> “Model-a: supported, eighty-three percent. Model-b: supported, eighty-seven.
> Model-c: refuted, fifty-eight — highlighted as dissenting, with its own
> evidence. Every card says ‘[mock] … replace with Nexus output,’ and the
> footer states evidence is model-provided, not retrieved. Confidence is
> shown per model and as a range — never averaged across models, because
> these scores are not calibrated against each other.”
>
> **[1:25–1:45 · S5 adjudication]**
> “Supported-versus-refuted is a real conflict, so — and only so — a
> reasoning model adjudicates with all the evidence on the table.
> Adjudication: Supported, model-reasoning, sixty-two percent. Agreement
> never gets escalated for show; a two-plus-one uncertain split keeps the
> majority verdict, dissent noted, no adjudicator call, no extra spend.”
>
> **[1:45–2:00 · S6 ledger]**
> “Every call priced: four calls, latency and tokens per model, total
> two ten-thousandths of a dollar — point-zero-zero-zero-two-zero-eight —
> wall time about a hundred and seventy milliseconds. The ledger header
> qualifies itself: ‘mock · 4 calls · model-provided, not retrieved ·
> estimates until Nexus pricing is wired.’ Mock money is illustrative,
> never a bill.”
>
> **[2:00–2:10 · S7 honest close]**
> “That's the loop: panel, split, adjudication, dissent preserved, receipt.
> This cut is the offline mock rehearsal, badged as mock.
> **[Live cut only, from real use:] My favorite feature about Fireworks
> Nexus is […]** — and the live ledger frame must reconcile with the
> dashboard usage proof, or the claim doesn't ship.”
>
> **[2:10–2:20 · S8 mobile, optional — cut first if rules cap length]**
> “On a phone it's the same story in one column. The ledger table scrolls
> sideways inside its own card — swipe it; the main cut was recorded on
> desktop, where every column is visible.”

If the enforced cap is ≤90s: read S1 shortened (“One model gives you one
confident answer…” through “…no shared context”), then S2–S7 as written with
S4/S5 compressed to one sentence each; drop S8 entirely (Field 7 timing in
`docs/HACKERSQUAD-FIELDS.md`).

### Alternate 20-second opener (if you open on the Indonesian claim)

> “Bahasa Indonesia juga bisa. ‘Minum air es setelah makan membuat lemak
> membeku di perut’ — drink ice water after eating and the fat freezes in
> your stomach. The panel splits: model-a says supported at ninety-one
> percent, models b and c say refuted, the adjudicator sides refuted — and
> model-a's dissent stays on the record. Screenshot `01` in
> `docs/demo-round2/` is this exact run.”

## 2. Hostile-judge Q&A (rehearse aloud; answers are the honest ones)

**Q1. “Isn't this just a fake mock pretending to be Nexus?”**
No — and the UI won't let it pretend. Cold-clone default is mock, badged
`MOCK · OFFLINE DEMO` in the header (`app/server.py:250`), a per-result
`MOCK verdict: deterministic offline demo — not a live Nexus model call`
banner (`app/server.py:288-290`), and `"mode":"mock"` in every API/CLI/ledger
payload. Mock evidence literally reads “[mock] … replace with Nexus output.”
Screenshot `07` shows all three labels in one frame.

**Q2. “Did you actually use Fireworks Nexus at all?”**
Agents hold no key and claim no live usage. The owner claimed the Nexus Pass
himself on 16 Dec 2026; the key reaches the parent only via secure card
(`docs/NEXUS-ACTIVATION-RUNBOOK.md`). Live mode is env-wired
(`ENGINE_MODE=nexus` + base URL/key/model ids, placeholders only in
`.env.example`) and is claimed **only** after `scripts/nexus_smoke.py`
exits 0 — verified 17 Dec it exits 2 cleanly with no key (48ms, one JSON
doc, §3 below) and the UI degrades to `NEXUS NOT CONFIGURED` + an explicit
error card instead of fabricating a verdict (screenshots `04`/`05`).

**Q3. “So the live path is untested vaporware?”**
The live path is untested *against the real endpoint* — stated plainly,
never hidden. What is tested: config gating (`ready_for_nexus` false +
named missing vars, `app/engine.py:263-278`), clean exit-2 failures with no
traceback and the key never printed, per-attempt timeout
(`NEXUS_TIMEOUT_S` default 60s, range 1–120, `app/engine.py:33-39`), 429/503
retry ×3 (`app/engine.py:207-224`), and honest `not_returned` routed-model
handling (`app/engine.py:229`). The runbook's §4 smoke is the gate; until it
passes, the submission says “no live usage claimed.”

**Q4. “Majority vote with extra steps — what's actually new?”**
Three things majority vote throws away: (1) the dissent list stays on the
record next to the final verdict (`app/engine.py:430` dissent =
non-top-verdict panelists, always rendered); (2) escalation is
disagreement-triggered and spend-aware — adjudicator called **only** when
supported AND refuted are both present, including 1-1-1
(`app/engine.py:434-437`; observed: Great Wall 2×uncertain+1×refuted →
3 calls, no escalation; Kopi 1-1-1 → 4 calls, escalated); (3) every call is
priced on screen with honest `null` handling instead of invented zeros.

**Q5. “Your adjudicator sees the panel's answers — anchoring city.”**
Correct, and disclosed: the escalation prompt includes panel verdicts +
evidence (`app/engine.py:438-439`, “Panel so far: …”). Mitigations, not a
cure: the panel itself has no shared context (three parallel calls,
`ThreadPoolExecutor`, `app/engine.py:425-426`), and preserved dissent means
anchoring can't silently erase the minority. Full text in
`docs/SUBMISSION-PACK.md` §6.

**Q6. “Confidence 62% — calibrated? Averaged?”**
Neither. Final confidence is the mean of *majority-side* panel confidences
(or the adjudicator's, when escalated) — `app/engine.py:432-433`, `:445`;
the UI shows per-model confidence plus the panel range and never averages
across models. Scores are uncalibrated and not comparable across models;
the submission limitations say so verbatim.

**Q7. “Evidence — did you retrieve sources? Show me a URL.”**
No retrieval: evidence is model-provided, not retrieved (ledger header,
footer, and `evidence_label` all say so; URLs are stripped). This is a
verdict-panel demo, not a fact-checker with citations — claiming retrieval
would be the dishonest move.

**Q8. “$0.000208 — real Nexus pricing?”**
No. Mock dollars are illustrative estimates; `cost_is_estimated: true`
stays set until dashboard pricing is wired (`app/engine.py:355`, `:467`).
In live mode tokens come from API `usage` or render as `—` when absent
(`_sum_or_none`, `app/engine.py:452-455`) — the ledger would rather show a
dash than invent a number.

**Q9. “169ms — so live Nexus is fast?”**
That number is localhost mock only. Live latency is **unmeasured** until
wired: each attempt can take up to `NEXUS_TIMEOUT_S` (60s default) ×3
attempts on 429/503. The pack requires timing one live POST before
recording and holding on the loading state honestly if it's slow.

**Q10. “Calibration 16/16 — your models are perfect?”**
16/16 is mock determinism by construction: hash-seeded panel patterns
matched against expected classes, split 8/16, escalation 4/16
(`docs/CALIBRATION-CLAIMS.md`). It proves the harness and escalation matrix
don't regress — it is explicitly **not** a measured Nexus accuracy or
split rate, and says so in its own output footer.

**Q11. “Cherry-picked Eiffel fairy tale?”**
The Eiffel chip is a reproducible sample (SAMPLES, `app/server.py:216`),
and §3 below publishes *all ten* chips' mock outcomes, including
uncertain finals (Great Wall, MSG, Kopi), a refuted-with-uncertain-dissent
(Goldfish), and a unanimous no-escalation case (Nasi goreng, screenshot
`03`). The live-cut protocol additionally requires a typed-on-camera claim
observed to split in ≥2 of 3 rehearsals — no pre-baked result.

**Q12. “Where does the API key live? Leak risk?”**
Local env only: `.env` is gitignored (`.gitignore:4`), `.env.example`
instructs `chmod 600` and placeholders only, the server does not auto-load
`.env`, and no code path prints the key (smoke/CLI config output shows
only `nexus_key_set: true/false`). HTTP hardening: `nosniff`/`DENY`/
`no-store` headers, 64KiB body cap, 8-panel semaphore → 503
(`app/server.py:336-339`, `:374-377`). No agent in this project ever held
a key.

**Q13. “What if I paste garbage — empty, huge, wrong content-type?”**
Empty → inline hint, textarea refocused (no request). Claim must be
1..4000 chars (`app/engine.py:391-392`). Wrong content-type → 415, body
>64KiB → 413, malformed JSON → 400, non-object → 400 — all covered by
`tests/test_server.py` (1 test fn, many assertions; 42 offline tests pass,
round-1 PR body).

**Q14. “Mobile ledger is cut off — sloppy?”**
Half-fair, disclosed in round 1 (F1): at 390px the 560px-minimum table
scrolls inside its card (`app/server.py:127`, `:132`); the page doesn't
overflow and the Total row wraps visible (screenshot `06`). The video is
recorded desktop ≥1280px where all columns show. A stacked-card mobile
ledger is a legitimate post-submit improvement — it was not fixed here
because it isn't demo-blocking and round-1 scope was verified-findings-only.

**Q15. “Pre-build scaffold, AI-built — how much is actually yours?”**
Disclosed in README's Prior-work section: concept/architecture prep and an
initial mock scaffold on 12–13 Dec, repo created fresh in build week,
Nexus wiring/rehearsal/demo hardening 14–19 Dec, AI assistance disclosed.
The submission repo, tests, runbooks and this pack were built in build week.

## 3. Claim bank — all 10 sample chips, measured 17 Dec (mock, POST localhost)

Use these to pick backups that show each behaviour on camera. Panel shown
as `model-a/b/c verdict%`; “esc.” = adjudicator called (4 ledger calls).

| Claim (chip) | Final | Agr. | Esc. | Dissent | Panel | Wall |
|---|---|---|---|---|---|---|
| Great Wall… visible from space… | uncertain 62% | 0.67 | no | model-b:refuted | unc68/ref71/unc56 | 70ms |
| Minum air es… lemak membeku… (ID) | refuted 62% | 0.67 | **yes** | model-a:supported | sup91/ref65/ref74 | 149ms |
| Goldfish… three-second memory | refuted 71% | 0.67 | no | model-b:uncertain | ref60/unc63/ref81 | 77ms |
| Eiffel Tower… 1889 (main demo) | supported 62% | 0.67 | **yes** | model-c:refuted | sup83/sup87/ref57* | 167ms |
| Nasi goreng… bukan adaptasi… (ID) | supported 75% | **1.00** | no | **none** | sup77/sup86/sup62 | 82ms |
| Humans use only ten percent… | supported 62% | 0.67 | **yes** | model-a:refuted | ref76/sup93/sup72 | 170ms |
| MSG menyebabkan… (ID) | uncertain 68% | 0.67 | no | model-a:supported | sup71/unc65/unc71 | 67ms |
| Lightning never strikes… twice | supported 62% | 0.67 | **yes** | model-b:refuted | sup66/ref63/sup89 | 148ms |
| Sharks do not get cancer | supported 79% | 0.67 | no | model-a:uncertain | unc83/sup80/sup78 | 78ms |
| Kopi… dehidrasi… (ID) | uncertain 62% | **0.33 (1-1-1)** | **yes** | model-b:refuted, model-c:uncertain | sup59/ref60/unc60 | 128ms |

\* UI renders model-c confidence as `58%` (rounding of stored 0.57xx in the
17 Dec browser run); API JSON this round returned 57% in the table above —
say the on-screen number when recording. Recommended on-camera backups:
**Minum air es** (Indonesian escalated split, screenshot `01`),
**Nasi goreng** (unanimous, “No dissent — the panel spoke with one voice,”
3 calls, screenshot `03`), **Kopi** (1-1-1 tie → adjudicator decides).

## 4. Round-2 screenshot index (`docs/demo-round2/`, all 17 Dec, this branch)

| File | Capture | Shows |
|---|---|---|
| `01-desktop-id-claim-refuted-dissent.png` | Round 2, 1440×900 | ID claim flow end-state: Refuted 62%, agreement 67%, range 65–91%, “model-a said supported” dissent (91% card flagged `dissenting`), adjudication pill refuted |
| `02-desktop-mid-flight-button-disabled.png` | Round 2, 1440×900 | The instant after clicking Convene in mock: button disabled/dimmed, Export disabled — loading lasts ~0.17s total, so this is the honest “mid-flight” frame; do not narrate the spinner in mock |
| `03-desktop-consensus-no-dissent.png` | Round 2, 1440×900 | Unanimous Supported 75%, agreement 100%, “No dissent — the panel spoke with one voice.”, all-supported cards, 3-call ledger $0.000156 wall 81ms, no adjudication card |
| `04-nexus-not-configured-badge.png` | Round 2, `ENGINE_MODE=nexus` no key, 1440×900 | Header badge `NEXUS NOT CONFIGURED` (amber dot, not live-green); footer (find-verified): “Configuration problem (nexus): set NEXUS_BASE_URL; set NEXUS_API_KEY. See .env.example.” |
| `05-nexus-unconfigured-error-card.png` | Round 2, same server, after Convene | Error card: “Panel could not convene: Nexus mode is not configured: set NEXUS_BASE_URL; set NEXUS_API_KEY. See .env.example.. Check the server is running, then try again.” — clean failure, no traceback, no fabricated verdict |
| `06-mobile-eiffel-verdict-round1.png` | Round 1 capture, 390px (same code) | Mobile verdict card stacked; ledger below scrolls inside its card (F1) |
| `07-desktop-eiffel-verdict-round1.png` | Round 1 capture, 1440×900 | Eiffel Supported + MOCK banner + dissent + adjudication + ledger top in one frame |

### New finding this round

| Severity | Location | Scenario | Fix |
|---|---|---|---|
| Info (cosmetic) | `app/server.py:319` | Error template appends `. Check the server…` after an engine message already ending in `.` → rendered “.env.example.. Check…” (visible in screenshot `05`) | Not fixed in this docs round (stack is docs-only; one-line string fix + test can ride the next code PR). No functional impact |

No other defects found in round-2 drives: ID flow, consensus flow, and
unconfigured-gate flow all render as designed; console errors `[]` on the
consensus run; unconfigured Convene settles in ~163ms with the error card.

## 5. Round-2 checklist additions

- [ ] Rehearse Q1/Q2/Q3 aloud — if you can't answer “did you use Nexus?”
      in one honest sentence, don't roll the live-cut lines
- [ ] Pick 2 backups from §3 (one ID escalated, one consensus) and click
      each once off-camera; confirm the on-screen percentages match §3
      (say *your* screen's numbers)
- [ ] Screenshot `02` lesson: in mock there is no narratable loading beat —
      cut chip-click → Convene → verdict in the edit, don't pad silence
- [ ] If recording the unconfigured gate for honesty cred (optional 10s
      insert): boot `ENGINE_MODE=nexus PORT=18091 python3 app/server.py`,
      show badge `04` then error `05`, then cut back to mock — never
      present the error state as a product failure, it's the gate working
- [ ] Watch the final cut against §2; confirm no frame lacks a visible
      mode label (header badge or MOCK/NEXUS banner or NOT CONFIGURED)
