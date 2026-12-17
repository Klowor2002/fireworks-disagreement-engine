"""One-command Nexus smoke proof (stdlib only).

    python3 scripts/nexus_smoke.py                 # default claim below
    python3 scripts/nexus_smoke.py "a real claim"  # claim on camera / in rehearsal

Preflight uses engine.config_status(): wiring booleans and missing-var
NAMES only — the API key value is never printed, logged, or included in
errors (output is also scrubbed for the key substring as defense in depth).

Exit codes:
  0  smoke passed: one nexus panel answered with every panel entry parsed
     AND the adjudicator entry parsed too, when escalation fired
  1  smoke ran but failed: at least one call (panel or escalation)
     errored/unparsed (per-call ledger rows are still emitted)
  2  setup error: ENGINE_MODE is not nexus, Nexus vars are missing/invalid,
     or the claim is invalid — no network call is attempted

Stdout is exactly one JSON document on every path (``smoke`` is
``"OK"``/``"FAILED"`` on run paths; diagnostics go to stderr), so the
captured stdout can be parsed directly as the evidence artifact.
Stdout on a run carries the per-call ledger rows (routed model id from the
API response, latency, tokens, attempts, cost estimate labeled
``cost_is_estimated: true``) — the usage-proof artifact to capture (see
docs/NEXUS-ACTIVATION-RUNBOOK.md). Mock mode is never accepted here: this
script exists to prove live Nexus wiring, so it refuses mock instead of
emitting a mislabeled "nexus" result.
"""
import argparse, json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))

DEFAULT_CLAIM = "The Eiffel Tower was completed in 1889."


def _scrub(text, key):
    if key:
        return text.replace(key, "[redacted]")
    return text


def main(argv=None):
    ap = argparse.ArgumentParser(description="Nexus smoke proof: one live panel claim")
    ap.add_argument("claim", nargs="?", default=DEFAULT_CLAIM, help="claim to verdict live")
    a = ap.parse_args(argv)

    from engine import config_status, ledger_rows, run_panel

    key = os.environ.get("NEXUS_API_KEY", "").strip()
    cfg = config_status()
    ready = {
        "mode": cfg["mode"],
        "ready_for_nexus": cfg["ready_for_nexus"],
        "missing_nexus_vars": cfg["missing_nexus_vars"],
        "panel_models": cfg["panel_models"],
        "panel_models_source": cfg.get("panel_models_source"),
        "escalation_model": cfg["escalation_model"],
        "nexus_fallback": cfg.get("nexus_fallback", "off"),
    }

    def _emit(doc):
        print(_scrub(json.dumps(doc, indent=2), key), flush=True)

    if cfg["mode"] != "nexus":
        _emit(ready)
        print(_scrub(
            f"error: ENGINE_MODE is {cfg['mode']!r}, not 'nexus'. "
            "Set ENGINE_MODE=nexus and the NEXUS_* vars from your local "
            ".env (never committed), then re-run. "
            "See docs/NEXUS-ACTIVATION-RUNBOOK.md.", key),
            file=sys.stderr)
        return 2
    if cfg.get("nexus_fallback") == "mock":
        # This script exists to prove LIVE wiring. With NEXUS_FALLBACK=mock a
        # dead endpoint silently yields mock verdicts that would otherwise
        # exit 0/"OK" as if they were live usage proof. Refuse instead.
        _emit(ready)
        print(_scrub(
            "error: NEXUS_FALLBACK=mock is set. The smoke proves live Nexus "
            "wiring, so it refuses to run while mock fallback could mask a "
            "failed call. Unset NEXUS_FALLBACK (or set it to 'off') and re-run.",
            key),
            file=sys.stderr)
        return 2
    if not cfg["ready_for_nexus"]:
        _emit(ready)
        print(_scrub(
            "error: Nexus not ready (missing: "
            + ", ".join(cfg["missing_nexus_vars"]) + "). "
            "Fill the values from the Nexus dashboard into your local .env, "
            "source it (set -a; . ./.env; set +a), then re-run. "
            "See docs/NEXUS-ACTIVATION-RUNBOOK.md.", key),
            file=sys.stderr)
        return 2

    try:
        result = run_panel(a.claim, mode="nexus")
    except ValueError as e:
        _emit(ready)
        print(_scrub(f"error: {e}", key), file=sys.stderr)
        return 2

    panel = result.get("panel") or []
    entries = list(panel) + ([result["escalation"]] if result.get("escalation") else [])
    # A failed call, an unparsed reply, OR a mock-fallback entry (which is a
    # live failure by definition) fails the smoke.
    failed = [p for p in entries
              if not p.get("parse_ok") or "error" in p or p.get("fallback_from")]
    smoke_failed = (result.get("mode") != "nexus" or not panel or bool(failed)
                    or bool(result.get("fallback_mode")))
    payload = {
        **ready,
        "smoke": "FAILED" if smoke_failed else "OK",
        "mode": result["mode"],
        "health": result.get("health"),
        "claim": result["claim"],
        "final_verdict": result["final_verdict"],
        "final_confidence": result["final_confidence"],
        "agreement": result["agreement"],
        "escalated": result["escalated"],
        "ledger": {
            "calls": result["ledger"]["calls"],
            "total_latency_ms": result["ledger"]["total_latency_ms"],
            "tokens_in": result["ledger"]["tokens_in"],
            "tokens_out": result["ledger"]["tokens_out"],
            "cost_usd_est": result["ledger"]["cost_usd_est"],
            "cost_is_estimated": True,
        },
        "ledger_rows": ledger_rows(result),
    }
    _emit(payload)

    if smoke_failed:
        print(_scrub(
            f"smoke FAILED: {len(failed)} of {len(entries)} calls "
            "(panel + escalation when fired) errored or returned "
            "unparseable output (see ledger_rows).",
            key),
            file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
