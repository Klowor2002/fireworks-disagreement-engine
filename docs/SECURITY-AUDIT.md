# Security & reliability audit — 17 Dec 2026

Deep read of `app/engine.py`, `app/server.py`, `app/cli.py`,
`scripts/*.py` and the tests, with every finding reproduced by running the
code (localhost stubs only — no real key, no external network). All fixes
are in the stacked PRs `audit-nexus-client-hardening` →
`audit-server-robustness` → `audit-ledger-and-docs`. Mock mode output,
ledger semantics and the 16-claim calibration expectations are unchanged
(calibration mock gate still 16/16).

## Fixed

| # | Sev | Where | Defect (reproduced) | Fix |
|---|-----|-------|---------------------|-----|
| 1 | High | `engine._nexus_call` | urllib's stock redirect handler copies `Authorization` to any 30x target: a stub returning `302 Location: http://localhost:<other>` received `Bearer <key>` on the other host. A 301/302/303 was also replayed as a bodyless GET. | `_SameHostRedirectHandler`: only a same-scheme, same-host:port 307/308 is followed, re-sending the identical POST; anything else is a failed call. |
| 2 | High | `engine._nexus_call` | `ProxyHandler()` reads `http_proxy`/`https_proxy` from the environment, so a configured proxy received the bearer key (the call went to the proxy and failed). | `ProxyHandler({})` — proxies are off for Nexus calls. |
| 3 | High | `server.do_POST` | The panel slot was taken before the body was read: 8 connections that declared `Content-Length: 100` and sent nothing made a legitimate verdict answer `503 panel busy`. | Body is read first; `timeout = 10` on request line/headers/body; a stalled client holds a connection, never a slot, and is answered `408`. |
| 4 | High | `server.H` | Loopback-only server without auth: a page on another origin can point its own hostname at `127.0.0.1` (DNS rebinding) and read `/api/config`, `/api/history` and `/api/verdict` answers through the browser. | `Host` allowlist (loopback names, plus `ENGINE_ALLOWED_HOSTS`); anything else is `403`. |
| 5 | High | `server` page JS | `?claim=` auto-convened the panel on load: any crafted link spent Nexus calls and rendered an attacker-chosen claim as a verdict. | The link only pre-fills the box; convening stays an explicit click. |
| 6 | High | `server` page JS | A fully failed panel (e.g. expired key) rendered "NEXUS verdict: live call", "Agreement 100%", "No dissent — the panel spoke with one voice" (captured in a real browser). | "Degraded verdict — N of M model calls failed" banner with per-model reasons; agreement shown as "— (calls failed)"; mode banner reads "NEXUS call attempted — degraded". |
| 7 | Medium | `engine.run_panel` | The same failure is invisible to machine consumers: `agreement: 1.0`, `final_verdict: uncertain`, no flag. | `degraded` + `failed_calls` on every result and history row; `ledger_rows` marks each row `failed`; `ledger_rows_from_history` carries run-level `degraded` (`null` on pre-flag rows, never backfilled). |
| 8 | Medium | `engine._nexus_call` | `r.read()` buffered an unbounded body, and a slow-drip upstream kept the worker thread indefinitely under the per-attempt socket timeout. | `_read_capped`: 1 MiB cap plus a wall-clock budget across body reads. |
| 9 | Medium | `engine._extract_obj` | The salvage scan retried `raw_decode` at every `{`: 1.4 MB of brace soup cost 5.75 s of CPU per call (0.43 s at 350 KB). | Capped at 200k chars / 1000 candidates: 0.01 s; realistic noisy replies still parse. |
| 10 | Medium | `engine._call` | `str(e)[:200]` was stored verbatim; an upstream that quotes the key in an error reason put it in the result, ledger and `history.jsonl`. | `_redact()` replaces the configured key with `[redacted]` first. |
| 11 | Medium | `engine._base_url_problem` | `http://` to a remote host was accepted, sending the key in cleartext; a malformed URL (`http://[bad/v1`) raised `ValueError` out of `/health` and `/api/config`. | https required unless the host is a literal loopback name; malformed URLs are a reported config problem. |

## Reviewed, no change needed

- Claim validation (type, length, control characters, lone surrogates), mode
  validation, exactly-3-distinct-models rule, timeout range.
- JSON escaping of every model-supplied string in the page (`esc`), CSP-style
  headers (`nosniff`, `DENY`, `no-referrer`, `no-store`), URL stripping in
  `parse_verdict`, no `eval`/innerHTML of unescaped data.
- History: per-row append under a lock, corrupt-line tolerance, bounded tail
  read, logging failures never break a verdict.
- Ledger honesty: `null` tokens/cost on failed calls, `cost_is_estimated`
  always true, `routed_model: not_returned` when the API omits it.
- Smoke/rehearsal/calibration exit codes and their provider-failure handling.
- No secrets in the repo or its history (pattern scan clean; `.env` and
  `history.jsonl` ignored).

## Known, not changed

- `test_calibration.py`, `test_rehearsal.py` and `test_usage_proof.py` embed
  their own `ledger_rows` projections, so the new `failed`/`degraded` fields
  appear in the engine exports and in `rehearsal.py --json`, not in
  `calibration.py --json` (it already reports `failed_entries`).
- Docs PRs #8–#11 are open on a parallel docs-only stack; this stack is
  independent of them and only touches `README.md`, `.env.example` and the
  test-count paragraph of `docs/SUBMISSION-PACK.md`.
