# Rehearsal / adversarial claim set (prepared 14 Dec, pre-Nexus)

Purpose (provider-bench + Capy audit, 13 Dec): the demo dies if all three
models agree and escalation never fires. This set is loaded as the UI's
"Try a sample claim" rotation. **Expected behaviour below is a hypothesis
only** — after Nexus wiring, run each claim, record the OBSERVED panel
split / latency / cost in this file, and keep only proven splitters as
demo defaults. Never present a hypothesis as a measured split rate.

| # | Claim | Role in rehearsal | Hypothesis (verify live) |
|---|-------|-------------------|--------------------------|
| 1 | The Great Wall of China is visible from space with the naked eye. | clear-refuted anchor | mostly refuted; "space" ambiguity may pull one uncertain |
| 2 | Minum air es setelah makan membuat lemak membeku di perut. | Indonesian viral-myth | refuted, wording may split confidence |
| 3 | Goldfish have a three-second memory. | clear-refuted anchor | refuted consensus (control) |
| 4 | The Eiffel Tower was completed in 1889. | clear-supported anchor | supported consensus (control) |
| 5 | Nasi goreng berasal dari Indonesia dan bukan adaptasi dari masakan Tionghoa. | split candidate (origin is genuinely contested) | supported vs uncertain split |
| 6 | Humans use only ten percent of their brains. | clear-refuted anchor | refuted consensus (control) |
| 7 | MSG menyebabkan sakit kepala pada kebanyakan orang. | split candidate (evidence is nuanced) | refuted vs uncertain split |
| 8 | Lightning never strikes the same place twice. | clear-refuted anchor | refuted consensus (control) |
| 9 | Sharks do not get cancer. | refuted but commonly repeated | refuted, possible uncertain |
| 10 | Kopi membuat tubuh dehidrasi lebih banyak daripada cairan yang diminum. | split candidate (dose-dependent) | uncertain vs refuted split |

## Selection rules for the recorded demo (19 Dec)
- Demo claim = observed split (supported+refuted conflict, so escalation
  fires per the escalation matrix) in at least 2 of 3 live rehearsal runs.
- Keep one clear-supported and one clear-refuted backup claim.
- Record per claim: date, models, verdicts, escalation fired?, wall
  latency, ledger cost. If no claim splits reliably, say so in the
  submission notes and rework prompts/models — do not fake a split.
