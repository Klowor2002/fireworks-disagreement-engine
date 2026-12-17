"""Regression tests for scripts/rehearsal.py (stdlib harness).

Run standalone:  python3 tests/test_rehearsal.py
Also collectable by pytest. The end-to-end test spawns a real local mock
server on an ephemeral port; no external network.
"""
import importlib.util, json, os, tempfile

ROOT = os.path.join(os.path.dirname(__file__), "..")
_spec = importlib.util.spec_from_file_location(
    "rehearsal", os.path.join(ROOT, "scripts", "rehearsal.py"))
rehearsal = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rehearsal)


def test_claims_match_rehearsal_doc():
    with open(os.path.join(ROOT, "docs", "REHEARSAL-CLAIMS.md"), encoding="utf-8") as f:
        doc = f.read()
    assert len(rehearsal.CLAIMS) == 10
    for claim in rehearsal.CLAIMS:
        assert claim in doc, f"harness claim drifted from docs/REHEARSAL-CLAIMS.md: {claim!r}"


def test_format_report_mock_labels_and_rows():
    records = [
        {"claim": rehearsal.CLAIMS[3], "verdict": "supported", "agreement": 0.67,
         "counts": {"supported": 2, "refuted": 1, "uncertain": 0},
         "dissent": [{"model": "model-c", "verdict": "refuted"}], "escalated": True},
        {"claim": rehearsal.CLAIMS[2], "verdict": "refuted", "agreement": 1.0,
         "counts": {"supported": 0, "refuted": 3, "uncertain": 0},
         "dissent": [], "escalated": False},
        {"claim": rehearsal.CLAIMS[0], "error": "URLError: refused"},
    ]
    config = {"mode": "mock", "panel_models": ["model-a", "model-b", "model-c"],
              "escalation_model": "model-reasoning"}
    out = rehearsal.format_report(records, config, "http://127.0.0.1:9", "2026-12-14T00:00:00+00:00")
    assert "MOCK" in out and "NOT live Nexus calls" in out
    assert "supported | 0.67 | 2/1/0 | model-c:refuted | yes" in out
    assert "refuted | 1.0 | 0/3/0 | — | no" in out
    assert "ERROR" in out
    assert "2/3 answered" in out and "consensus (agreement 1.0): 1" in out
    assert "claims with failed calls: 0" in out
    assert "not a measured Nexus split rate" in out
    assert rehearsal.dissent_text([]) == "—"


def _canned_payload(**over):
    panel = [{"model": f"model-{c}", "routed_model": "not_returned",
              "verdict": "uncertain", "confidence": 0.0, "parse_ok": False,
              "error": "HTTPError: 401", "tokens_in": None, "tokens_out": None,
              "cost_usd_est": None, "attempts": 1, "mode": "nexus"}
             for c in "abc"]
    payload = {"claim": rehearsal.CLAIMS[0], "mode": "nexus", "panel": panel,
               "agreement": 1.0, "counts": {"supported": 0, "refuted": 0, "uncertain": 3},
               "dissent": [], "escalated": False, "escalation": None,
               "final_verdict": "uncertain", "final_confidence": 0.0,
               "ledger": {"calls": 3, "total_latency_ms": 1, "cost_usd_est": None}}
    payload.update(over)
    return payload


def test_failed_calls_are_not_answered_consensus():
    # Regression (PR #2 review M1): a dead Nexus returns HTTP 200 with
    # all-uncertain agreement 1.0; that must never read as 10/10 consensus.
    orig = rehearsal._http
    rehearsal._http = lambda *a, **kw: _canned_payload()
    try:
        records, failures = rehearsal.run_claims("http://127.0.0.1:9", timeout=5)
    finally:
        rehearsal._http = orig
    assert failures == len(rehearsal.CLAIMS) == 10
    for rec in records:
        assert rec["call_failed"] and len(rec["failed_calls"]) == 3
        assert rec["panel"][0]["parse_ok"] is False  # diagnostics preserved
        assert "401" in rec["panel"][0]["error"]
    config = {"mode": "nexus", "panel_models": ["model-a", "model-b", "model-c"],
              "escalation_model": "model-reasoning"}
    out = rehearsal.format_report(records[:1], config, "http://127.0.0.1:9",
                                  "2026-12-16T00:00:00+00:00")
    assert "uncertain†" in out
    assert "consensus (agreement 1.0): 0" in out
    assert "claims with failed calls: 1" in out
    assert "NOT counted as answered consensus" in out


def test_failed_escalation_flags_claim():
    esc = {"model": "model-reasoning", "routed_model": "not_returned",
           "verdict": "uncertain", "confidence": 0.0, "parse_ok": False,
           "error": "HTTPError: 503", "mode": "nexus"}
    panel = [{"model": "model-a", "verdict": "supported", "confidence": 0.8,
              "parse_ok": True, "routed_model": "model-a"},
             {"model": "model-b", "verdict": "refuted", "confidence": 0.7,
              "parse_ok": True, "routed_model": "model-b"},
             {"model": "model-c", "verdict": "supported", "confidence": 0.9,
              "parse_ok": True, "routed_model": "model-c"}]
    orig = rehearsal._http
    rehearsal._http = lambda *a, **kw: _canned_payload(
        panel=panel, escalation=esc, escalated=True, agreement=0.67,
        counts={"supported": 2, "refuted": 1, "uncertain": 0})
    try:
        records, failures = rehearsal.run_claims("http://127.0.0.1:9", timeout=5)
    finally:
        rehearsal._http = orig
    assert failures == 10 and records[0]["call_failed"]
    assert records[0]["escalation"]["error"] == "HTTPError: 503"
    assert records[0]["failed_calls"][0]["model"] == "model-reasoning"


def test_timeout_budget_covers_both_phases_and_retries():
    # Regression (PR #2 review M2): worst legal Nexus claim is two
    # sequential phases x (3 attempts x 120s + 1.5s + 3s backoff) ~= 729s.
    assert rehearsal.NEXUS_REQUEST_TIMEOUT_S >= 2 * (3 * 120 + 1.5 + 3)
    seen = {}
    orig = rehearsal._http
    def fake(method, url, payload=None, timeout=None):
        seen["timeout"] = timeout
        return _canned_payload()
    rehearsal._http = fake
    try:
        rehearsal.run_claims("http://127.0.0.1:9", rehearsal.NEXUS_REQUEST_TIMEOUT_S)
        assert seen["timeout"] == rehearsal.NEXUS_REQUEST_TIMEOUT_S
        rehearsal.run_claims("http://127.0.0.1:9", 42)
        assert seen["timeout"] == 42
    finally:
        rehearsal._http = orig


def test_harness_mock_end_to_end():
    with tempfile.TemporaryDirectory() as td:
        json_out = os.path.join(td, "records.json")
        rc = rehearsal.main(["--mode", "mock", "--json", json_out])
        assert rc == 0, rc
        with open(json_out, encoding="utf-8") as f:
            records = json.load(f)
    assert len(records) == len(rehearsal.CLAIMS) == 10
    for rec in records:
        assert "error" not in rec, rec
        assert rec["call_failed"] is False and rec["failed_calls"] == []
        assert rec["mode"] == "mock"
        assert rec["verdict"] in ("supported", "refuted", "uncertain")
        assert rec["agreement"] in (0.33, 0.67, 1.0)
        assert sum(rec["counts"].values()) == 3
        assert len(rec["panel"]) == 3
        # dissent preserved exactly: panel members off the majority verdict
        top = max(rec["counts"], key=rec["counts"].get)
        assert all(d["verdict"] != top for d in rec["dissent"])


def test_request_timeout_alias_for_calibration():
    # Regression (full-stack merge): scripts/calibration.py reads
    # rehearsal._REQUEST_TIMEOUT_S; the per-mode timeout split renamed it
    # and calibration's expired-key e2e failed on the merged tree. The
    # alias must exist and carry the nexus budget.
    assert rehearsal._REQUEST_TIMEOUT_S == rehearsal.NEXUS_REQUEST_TIMEOUT_S


if __name__ == "__main__":
    test_claims_match_rehearsal_doc()
    test_format_report_mock_labels_and_rows()
    test_failed_calls_are_not_answered_consensus()
    test_failed_escalation_flags_claim()
    test_timeout_budget_covers_both_phases_and_retries()
    test_request_timeout_alias_for_calibration()
    test_harness_mock_end_to_end()
    print("ALL REHEARSAL TESTS PASS")
