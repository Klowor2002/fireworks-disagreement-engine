"""Rehearsal harness: run the fixed claim set against a local server and
emit a splits table (claim, verdict, agreement, dissent).

Stdlib only. Default is mock mode: spawns `app/server.py` on a free port
with ENGINE_MODE=mock (deterministic, offline, $0) and POSTs each claim to
/api/verdict. Mock splits are hash-seeded demo shape, NOT measured Nexus
behavior — the table header says so.

Re-run unchanged against live Nexus after the coupon wiring lands, e.g.:

    # terminal 1 (values from .env.example checklist, never committed):
    ENGINE_MODE=nexus NEXUS_BASE_URL=... NEXUS_API_KEY=... \
    NEXUS_MODELS=... NEXUS_ESCALATION_MODEL=... python3 app/server.py
    # terminal 2:
    python3 scripts/rehearsal.py --mode nexus --base-url http://127.0.0.1:8090

With --base-url the harness reuses an already-running server; if its
/api/config mode disagrees with an explicit --mode it exits 2 instead of
emitting a mislabeled table. A nexus-mode server that is not
ready_for_nexus (missing vars named only, never values) likewise exits 2
before any claim runs. --json PATH writes full per-claim records
including per-call parse/error diagnostics and ledger_rows (routed
model, latency, tokens, and the labeled cost estimate). A claim whose
panel or adjudicator calls failed still returns HTTP 200 from the engine
(degraded uncertain verdicts); the harness flags it (†), never counts
it as answered consensus, and exits 1 — so a dead Nexus (e.g. 401/503)
can never masquerade as a successful rehearsal.
Exit codes: 0 all claims answered cleanly, 1 at least one claim failed
or degraded, 2 setup error.
"""
import argparse, json, os, socket, subprocess, sys, tempfile, time, urllib.error, urllib.request
from datetime import datetime, timezone

# Fixed claim set — keep in sync with docs/REHEARSAL-CLAIMS.md (enforced by
# tests/test_rehearsal.py). Roles/hypotheses live in that doc; this list is
# the executable copy so a re-run needs no markdown parsing.
CLAIMS = [
    "The Great Wall of China is visible from space with the naked eye.",
    "Minum air es setelah makan membuat lemak membeku di perut.",
    "Goldfish have a three-second memory.",
    "The Eiffel Tower was completed in 1889.",
    "Nasi goreng berasal dari Indonesia dan bukan adaptasi dari masakan Tionghoa.",
    "Humans use only ten percent of their brains.",
    "MSG menyebabkan sakit kepala pada kebanyakan orang.",
    "Lightning never strikes the same place twice.",
    "Sharks do not get cancer.",
    "Kopi membuat tubuh dehidrasi lebih banyak daripada cairan yang diminum.",
]

_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
# Per-claim request budget. A Nexus claim runs two sequential phases (the
# parallel panel, then the adjudicator on conflict). The worst legal claim is
# bounded by the engine's own policy (app/engine.py), not by a hand-copied
# formula: NEXUS_MAX_ATTEMPTS (max 5) x NEXUS_TIMEOUT_S (max 120) per phase,
# plus up to (attempts-1) waits of at most MAX_RETRY_AFTER_S each (a Retry-After
# header is honored, clamped to that cap), x 2 phases. That bound is
# 2 * (5*120 + 4*30) = 1440s, so the Nexus default is 1500s; --timeout
# overrides. Mock answers in <1s, so 30s is ample there.
MOCK_REQUEST_TIMEOUT_S = 30
NEXUS_REQUEST_TIMEOUT_S = 1500
# Back-compat alias: scripts/calibration.py (stacked above this harness)
# still reads the pre-split name for its per-claim budget.
_REQUEST_TIMEOUT_S = NEXUS_REQUEST_TIMEOUT_S


def _http(method, url, payload=None, timeout=10):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={})
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        # /api/verdict answers 502 when EVERY model call failed, with the
        # per-call diagnostics as its JSON body. Return that payload (tagged
        # with _http_status) so the record names which model failed and why,
        # instead of collapsing the claim into a bare "HTTP 502" row. Any
        # other HTTP error still raises.
        if e.code == 502:
            try:
                doc = json.loads(e.read().decode("utf-8"))
            except Exception:
                raise
            if isinstance(doc, dict) and isinstance(doc.get("panel"), list):
                doc["_http_status"] = 502
                return doc
        raise


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def dissent_text(dissent):
    if not dissent:
        return "—"
    return "; ".join(f"{p.get('model', '?')}:{p.get('verdict', '?')}" for p in dissent)


def _claim_cell(claim, limit=64):
    text = claim.replace("|", "/")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _call_record(p):
    """Project one panel/adjudicator entry, keeping failure diagnostics."""
    rec = {"model": p.get("model"), "verdict": p.get("verdict"),
           "confidence": p.get("confidence"), "parse_ok": p.get("parse_ok"),
           "routed_model": p.get("routed_model")}
    if p.get("error"):
        rec["error"] = p.get("error")
    return rec


def _failed_calls(panel, escalation):
    entries = list(panel) + ([escalation] if escalation else [])
    # parse failures, provider errors, AND mock-fallback substitutions all
    # count as failed calls: a fallback entry is not a live answer.
    return [{"model": p.get("model"), "verdict": p.get("verdict"),
             "parse_ok": p.get("parse_ok"), "error": p.get("error"),
             "fallback_from": p.get("fallback_from")}
            for p in entries
            if p.get("parse_ok") is False or p.get("error") or p.get("fallback_from")]


def run_claims(base_url, timeout):
    """POST every fixed claim; returns (records, failures). Never raises on
    a single bad claim — the row records the error and the run continues.
    `failures` counts claims that were not answered cleanly: HTTP errors
    plus claims where any panel/adjudicator call failed or was unparseable
    (the engine still returns such claims as HTTP 200 degraded verdicts)."""
    records, failures = [], 0
    for claim in CLAIMS:
        try:
            r = _http("POST", base_url + "/api/verdict", {"claim": claim},
                      timeout=timeout)
        except Exception as e:
            failures += 1
            records.append({"claim": claim, "error": f"{type(e).__name__}: {e}"})
            continue
        panel = [_call_record(p) for p in r.get("panel") or []]
        escalation = _call_record(r["escalation"]) if isinstance(r.get("escalation"), dict) else None
        failed = _failed_calls(panel, escalation)
        if failed:
            failures += 1
        # 502 = the server refused to present a verdict at all (every call
        # failed); there is no final_verdict to print.
        no_verdict = r.get("_http_status") == 502
        records.append({
            "claim": r.get("claim", claim),
            "mode": r.get("mode"),
            "verdict": "no verdict" if no_verdict else r.get("final_verdict"),
            "final_confidence": r.get("final_confidence"),
            "agreement": r.get("agreement"),
            "counts": r.get("counts"),
            "dissent": r.get("dissent") or [],
            "escalated": bool(r.get("escalated")),
            "panel": panel,
            "escalation": escalation,
            "call_failed": bool(failed),
            "failed_calls": failed,
            "ledger": {"calls": (r.get("ledger") or {}).get("calls"),
                       "total_latency_ms": (r.get("ledger") or {}).get("total_latency_ms"),
                       "cost_usd_est": (r.get("ledger") or {}).get("cost_usd_est"),
                       "cost_is_estimated": (r.get("ledger") or {}).get("cost_is_estimated", True)},
            # Per-call usage-proof rows (routed model from the API response,
            # latency, tokens, labeled cost estimate) for --json consumers;
            # the human splits table is unchanged.
            "ledger_rows": [
                {"model": p.get("model"),
                 "routed_model": p.get("routed_model") or "not_returned",
                 "mode": p.get("mode", r.get("mode")),
                 "verdict": p.get("verdict"),
                 "latency_ms": p.get("latency_ms"),
                 "tokens_in": p.get("tokens_in"),
                 "tokens_out": p.get("tokens_out"),
                 "attempts": p.get("attempts"),
                 "cost_usd_est": p.get("cost_usd_est"),
                 "cost_is_estimated": True}
                for p in list(r.get("panel") or [])
                + ([r["escalation"]] if r.get("escalation") else [])],
        })
    return records, failures


def format_report(records, config, base_url, started_iso):
    mode_raw = (config or {}).get("mode", "?")
    mode = str(mode_raw).upper()
    lines = [
        "# Rehearsal splits table",
        "",
        f"- Mode: **{mode}**" + (" — deterministic offline demo, NOT live Nexus calls"
                                 if mode_raw == "mock" else " — live calls per server config"
                                 if mode_raw == "nexus" else " — unknown, treat verdicts as unlabeled"),
        f"- Panel: {', '.join((config or {}).get('panel_models') or [])}"
        f" · escalation: {(config or {}).get('escalation_model', '?')}",
        f"- Server: {base_url} · started (UTC): {started_iso} · claims: {len(CLAIMS)}",
        "",
        "| # | Claim | Verdict | Agreement | Panel S/R/U | Dissent | Escalated |",
        "|---|-------|---------|-----------|-------------|---------|-----------|",
    ]
    for i, rec in enumerate(records, 1):
        if "error" in rec:
            lines.append(f"| {i} | {_claim_cell(rec['claim'])} | ERROR | — | — | {rec['error']} | — |")
            continue
        c = rec.get("counts") or {}
        panel_counts = f"{c.get('supported', '?')}/{c.get('refuted', '?')}/{c.get('uncertain', '?')}"
        verdict = f"{rec.get('verdict')}†" if rec.get("call_failed") else f"{rec.get('verdict')}"
        lines.append(
            f"| {i} | {_claim_cell(rec['claim'])} | {verdict} "
            f"| {rec.get('agreement')} | {panel_counts} | {dissent_text(rec.get('dissent'))} "
            f"| {'yes' if rec.get('escalated') else 'no'} |")
    ok = [r for r in records if "error" not in r]
    clean = [r for r in ok if not r.get("call_failed")]
    consensus = sum(1 for r in clean if r.get("agreement") == 1.0)
    escalations = sum(1 for r in clean if r.get("escalated"))
    degraded = sum(1 for r in ok if r.get("call_failed"))
    lines += [
        "",
        f"Summary: {len(ok)}/{len(records)} answered · consensus (agreement 1.0): {consensus}"
        f" · splits (agreement < 1.0): {len(clean) - consensus} · escalations: {escalations}"
        f" · claims with failed calls: {degraded}",
    ]
    if degraded:
        lines.append("† At least one model call failed or returned unparseable output "
                     "(see --json diagnostics) — degraded result, NOT counted as answered consensus.")
    if mode_raw == "mock":
        lines.append("Mock splits are hash-seeded rehearsal shape, not a measured Nexus "
                     "split rate. Re-run unchanged with `--mode nexus` after coupon wiring.")
    return "\n".join(lines) + "\n"


def _wait_for_health(base_url, proc, deadline_s=10):
    deadline = time.time() + deadline_s
    while time.time() < deadline:
        if proc is not None and proc.poll() is not None:
            raise RuntimeError(f"server exited during startup (code {proc.returncode})")
        try:
            _http("GET", base_url + "/health", timeout=2)
            return
        except Exception:
            time.sleep(0.2)
    raise RuntimeError(f"server did not become healthy within {deadline_s}s at {base_url}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Disagreement Engine rehearsal harness (stdlib only)")
    ap.add_argument("--mode", choices=["mock", "nexus"], default=None,
                    help="default: mock when spawning, server's own mode with --base-url")
    ap.add_argument("--base-url", default=None,
                    help="reuse an already-running server instead of spawning one")
    ap.add_argument("--port", type=int, default=None, help="port for the spawned server")
    ap.add_argument("--timeout", type=int, default=None,
                    help="per-claim request budget seconds (default: 1500 nexus / 30 mock; "
                         "must cover panel + adjudicator phases and 429/5xx retries)")
    ap.add_argument("--history", default=None,
                    help="ENGINE_HISTORY path for the spawned server (default: temp file)")
    ap.add_argument("--out", default=None, help="also write the human report to this path")
    ap.add_argument("--json", dest="json_out", default=None, help="write full per-claim records as JSON")
    a = ap.parse_args(argv)
    if a.timeout is not None and a.timeout <= 0:
        ap.error("--timeout must be a positive number of seconds")

    repo_app = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app")
    started_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    proc = None
    tmp_history = None
    try:
        if a.base_url:
            base_url = a.base_url.rstrip("/")
            try:
                config = _http("GET", base_url + "/api/config", timeout=10)
            except Exception as e:
                print(f"error: cannot read {base_url}/api/config ({type(e).__name__}: {e})",
                      file=sys.stderr)
                return 2
            if a.mode and config.get("mode") != a.mode:
                print(f"error: --mode {a.mode} disagrees with server mode "
                      f"{config.get('mode')!r} at {base_url}; refusing to emit a mislabeled table",
                      file=sys.stderr)
                return 2
            if config.get("mode") == "nexus" and not config.get("ready_for_nexus"):
                print("error: server mode is nexus but Nexus is not configured "
                      f"(missing: {', '.join(config.get('missing_nexus_vars') or [])}); "
                      "refusing to emit a mislabeled table",
                      file=sys.stderr)
                return 2
            if config.get("mode") == "nexus" and config.get("nexus_fallback") == "mock":
                print("error: server mode is nexus with NEXUS_FALLBACK=mock; a failed call "
                      "would be silently replaced by an offline mock verdict, so this "
                      "harness refuses to emit a table that could read as live splits",
                      file=sys.stderr)
                return 2
        else:
            mode = a.mode or "mock"
            port = a.port or _free_port()
            base_url = f"http://127.0.0.1:{port}"
            env = dict(os.environ, ENGINE_MODE=mode, PORT=str(port))
            if a.history:
                env["ENGINE_HISTORY"] = a.history
            else:
                fd, tmp_history = tempfile.mkstemp(prefix=f"rehearsal-history-{mode}-", suffix=".jsonl")
                os.close(fd)
                env["ENGINE_HISTORY"] = tmp_history
            proc = subprocess.Popen(
                [sys.executable, "server.py"], cwd=repo_app, env=env,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                _wait_for_health(base_url, proc)
                config = _http("GET", base_url + "/api/config", timeout=10)
            except Exception as e:
                print(f"error: spawned server unusable ({type(e).__name__}: {e})", file=sys.stderr)
                return 2
            if config.get("mode") != mode:
                print(f"error: spawned server reports mode {config.get('mode')!r}, expected {mode!r}",
                      file=sys.stderr)
                return 2
            if mode == "nexus" and not config.get("ready_for_nexus"):
                print("error: spawned server mode is nexus but Nexus is not configured "
                      f"(missing: {', '.join(config.get('missing_nexus_vars') or [])}); "
                      "refusing to emit a mislabeled table",
                      file=sys.stderr)
                return 2
            if mode == "nexus" and config.get("nexus_fallback") == "mock":
                print("error: spawned server mode is nexus with NEXUS_FALLBACK=mock; "
                      "refusing to emit a table that could read as live splits",
                      file=sys.stderr)
                return 2
        effective_mode = a.mode or config.get("mode")
        timeout = a.timeout if a.timeout is not None else (
            NEXUS_REQUEST_TIMEOUT_S if effective_mode == "nexus" else MOCK_REQUEST_TIMEOUT_S)
        records, failures = run_claims(base_url, timeout)
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
        if tmp_history and os.path.exists(tmp_history):
            os.unlink(tmp_history)

    report = format_report(records, config, base_url, started_iso)
    sys.stdout.write(report)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(report)
    if a.json_out:
        with open(a.json_out, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2, ensure_ascii=False)
            f.write("\n")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
