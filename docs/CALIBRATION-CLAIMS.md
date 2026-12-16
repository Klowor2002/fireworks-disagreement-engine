# Calibration claim set — expected vs observed panel patterns (16 Dec 2026 prep)

Purpose: judges should see **measured** disagreement quality, not a cherry-picked
anecdote. `scripts/calibration.py` runs this fixed 16-claim set and reports the
split / escalation / consensus rates **observed vs expected**, per claim and in
aggregate. The executable copy is `CALIBRATION_CLAIMS` in
`scripts/calibration.py`; this table is the human-synced copy (sync enforced by
`tests/test_calibration.py`).

## Class definitions (panel pattern — NOT ground truth)

| Expected class | Panel pattern (S/R/U) | Agreement | Escalated |
|----------------|------------------------|-----------|-----------|
| `supported` | 3/0/0 | 1.0 | no |
| `refuted` | 0/3/0 | 1.0 | no |
| `split` | 2+1 with an uncertain dissent (agreement < 1.0, no supported+refuted conflict) | 0.67 | no |
| `escalated` | supported AND refuted both present (2-1 or the 1-1-1 tie, row 16) | 0.67 / 0.33 | yes |

Expected aggregate rates over the full set (by construction, 4 claims per class):
**split rate 8/16 = 0.50 · escalation rate 4/16 = 0.25 · consensus rate 8/16 = 0.50**.

> **Honesty label:** expectations are deterministic **mock** panel patterns —
> the mock panel is hash-seeded by `(claim|model)`, so these exact patterns
> reproduce on every mock run on any machine. They are **not ground-truth
> labels** (a `supported`-class row is a claim the mock panel unanimously
> calls supported, nothing more) and **not a measured Nexus split rate**.
> In nexus mode the same table is the mock-derived baseline: live deviations
> are the measurement, reported as deviations, and fail the run only under
> `--strict`. Never quote the 0.50 / 0.25 mock rates as Nexus behavior.

## The set

| # | Claim | Expected class | Expected final | Panel S/R/U | Escalated | Agreement (mock) |
|---|-------|----------------|----------------|-------------|-----------|------------------|
| 1 | The Sahara is a large desert in Africa. | supported | supported | 3/0/0 | no | 1.0 |
| 2 | The periodic table organizes chemical elements. | supported | supported | 3/0/0 | no | 1.0 |
| 3 | Bangkok adalah ibu kota Thailand. | supported | supported | 3/0/0 | no | 1.0 |
| 4 | Santiago adalah ibu kota Chile. | supported | supported | 3/0/0 | no | 1.0 |
| 5 | Brazilia is the capital of Australia. | refuted | refuted | 0/3/0 | no | 1.0 |
| 6 | Buenos Aires is the capital of the Czech Republic. | refuted | refuted | 0/3/0 | no | 1.0 |
| 7 | Ankara adalah ibu kota Peru. | refuted | refuted | 0/3/0 | no | 1.0 |
| 8 | Manusia hanya menggunakan sepuluh persen otaknya. | refuted | refuted | 0/3/0 | no | 1.0 |
| 9 | Humans have 206 bones in the adult skeleton. | split | supported | 2/0/1 | no | 0.67 |
| 10 | Goldfish have a three-second memory. | split | refuted | 0/2/1 | no | 0.67 |
| 11 | Bali adalah sebuah pulau di Indonesia. | split | supported | 2/0/1 | no | 0.67 |
| 12 | Multitasking membuat manusia lebih produktif dalam semua tugas. | split | refuted | 0/2/1 | no | 0.67 |
| 13 | The Eiffel Tower was completed in 1889. | escalated | supported | 2/1/0 | yes | 0.67 |
| 14 | Water boils at 100 degrees Celsius at sea level. | escalated | supported | 2/1/0 | yes | 0.67 |
| 15 | Minum air es setelah makan membuat lemak membeku di perut. | escalated | refuted | 1/2/0 | yes | 0.67 |
| 16 | Kopi membuat tubuh dehidrasi lebih banyak daripada cairan yang diminum. | escalated | uncertain | 1/1/1 | yes | 0.33 |

("Expected final" is the mock final verdict, including the mock adjudicator's
hash verdict on the 1-1-1 tie in row 16 — deterministic in mock, a measurement
to re-record live.)

## Run it

```bash
python3 scripts/calibration.py                     # spawn mock server; hard gate in mock
python3 scripts/calibration.py --mode mock --json calibration.json
python3 tests/test_calibration.py                  # set sync + end-to-end mock gate
# live (after runbook §0–§3 wiring; deviations are measurements unless --strict):
python3 scripts/calibration.py --mode nexus --base-url http://127.0.0.1:8090
```

Exit codes: `0` all answered and (mock, or `--strict`) every claim matches;
`1` a claim errored — HTTP error, or any panel/adjudicator entry with
error/unparsed output (e.g. an expired key: every call fails into an
uncertain fallback yet the server returns 200; those claims are errors,
excluded from observed rates, exit 1 in every mode, never measurements) —
or a strict mismatch; `2` setup error (mode mismatch or nexus-not-ready —
no report emitted, same guard as `scripts/rehearsal.py`).

Verified mock result (15 Dec 2026, CPython 3.12.3):
`Matches: 16/16 · split 8/16 (0.50) · escalation 4/16 (0.25) · consensus 8/16 (0.50)`,
per-class 4/4 · 4/4 · 4/4 · 4/4, exit 0. Re-run the command above to reproduce;
re-record this line with date/models from the live run after Nexus wiring —
do not edit the expected table to make a live run "pass".
