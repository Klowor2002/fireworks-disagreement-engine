"""One-command Nexus smoke proof (stdlib only).

    python3 scripts/nexus_smoke.py                 # default claim below
    python3 scripts/nexus_smoke.py "a real claim"  # claim on camera / in rehearsal

Preflight uses engine.config_status(): wiring booleans and missing-var
NAMES only — the API key value is never printed, logged, or included in
errors (output is also scrubbed for the key substring as defense in depth).

Exit codes:
  0  smoke passed: one nexus panel answered with every panel entry parsed
  1  smoke ran but failed: at least one panel call errored/unparsed
     (the per-call ledger rows are still printed on stdout)
  2  setup error: ENGINE_MODE is not nexus, Nexus vars are missing/invalid,
     or the claim is invalid — no network call is attempted

Stdout on a run is exactly ONE JSON document (parseable as-is when saved
to the evidence ``.json`` file the runbook describes): on exit 0/1 it
carries the preflight fields merged into the payload plus the per-call
ledger rows (routed model id from the API response, latency, tokens,
attempts, cost estimate labeled ``cost_is_estimated: true``); on exit 2
it carries the preflight JSON alone. Human status lines go to stderr.
Mock mode is never accepted here: this script exists to prove live Nexus
wiring, so it refuses mock instead of emitting a mislabeled "nexus" result.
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
    preflight = {
        "mode": cfg["mode"],
        "ready_for_nexus": cfg["ready_for_nexus"],
        "missing_nexus_vars": cfg["missing_nexus_vars"],
        "panel_models": cfg["panel_models"],
        "escalation_model": cfg["escalation_model"],
    }

    if cfg["mode"] != "nexus":
        print(_scrub(json.dumps(preflight, indent=2), key), flush=True)
        print(_scrub(
            f"error: ENGINE_MODE is {cfg['mode']!r}, not 'nexus'. "
            "Set ENGINE_MODE=nexus and the NEXUS_* vars from your local "
            ".env (never committed), then re-run. "
            "See docs/NEXUS-ACTIVATION-RUNBOOK.md.", key),
            file=sys.stderr)
        return 2
    if not cfg["ready_for_nexus"]:
        print(_scrub(json.dumps(preflight, indent=2), key), flush=True)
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
        print(_scrub(json.dumps(preflight, indent=2), key), flush=True)
        print(_scrub(f"error: {e}", key), file=sys.stderr)
        return 2

    payload = {
        **preflight,
        "mode": result["mode"],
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
    print(_scrub(json.dumps(payload, indent=2), key), flush=True)

    panel = result.get("panel") or []
    failed = [p for p in panel if not p.get("parse_ok") or "error" in p]
    if result.get("mode") != "nexus" or not panel or failed:
        print(_scrub(
            f"smoke FAILED: {len(failed)} of {len(panel)} panel calls "
            "errored or returned unparseable output (see ledger_rows).",
            key),
            file=sys.stderr)
        return 1
    print(_scrub(
        "smoke OK: nexus panel answered; capture this stdout plus the "
        "redacted dashboard frame as usage proof.", key), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
