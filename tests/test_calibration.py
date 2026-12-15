"""Tests for scripts/calibration.py (calibration claim set + report).

Run standalone:  python3 tests/test_calibration.py
Also collectable by pytest. The end-to-end tests spawn a real local mock
server on an ephemeral port; no external network, no real key.
"""
import contextlib, importlib.util, io, json, os, subprocess, sys, tempfile
from unittest import mock

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
_spec = importlib.util.spec_from_file_location(
    "calibration", os.path.join(ROOT, "scripts", "calibration.py"))
calibration = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(calibration)


def test_set_shape_consistency_and_doc_sync():
    per_class = calibration.validate_specs()
    assert len(calibration.CALIBRATION_CLAIMS) >= 12
    assert per_class == {"supported": 4, "refuted": 4, "split": 4, "escalated": 4}
    claims = [s[0] for s in calibration.CALIBRATION_CLAIMS]
    assert len(set(claims)) == len(claims)
    for spec in calibration.CALIBRATION_CLAIMS:
        exp = calibration.spec_expected(spec)
        assert exp["expected_escalated"] == (
            exp["expected_counts"]["supported"] > 0 and exp["expected_counts"]["refuted"] > 0)
        assert sum(exp["expected_counts"].values()) == 3
    rates = calibration.expected_rates()
    assert rates["split"] == (8, 0.5)
    assert rates["escalation"] == (4, 0.25)
    assert rates["consensus"] == (8, 0.5)
    with open(os.path.join(ROOT, "docs", "CALIBRATION-CLAIMS.md"), encoding="utf-8") as f:
        doc = f.read()
    for claim in claims:
        assert claim in doc, f"calibration claim drifted from docs/CALIBRATION-CLAIMS.md: {claim!r}"
    for needle in ("supported", "refuted", "split", "escalated", "hash-seeded",
                   "not ground-truth", "0.50", "0.25", "scripts/calibration.py"):
        assert needle in doc, needle


def test_classify_counts_classes():
    c = calibration.classify_counts
    assert c({"supported": 3, "refuted": 0, "uncertain": 0}, False) == "supported"
    assert c({"supported": 0, "refuted": 3, "uncertain": 0}, False) == "refuted"
    assert c({"supported": 0, "refuted": 0, "uncertain": 3}, False) == "uncertain"
    assert c({"supported": 2, "refuted": 0, "uncertain": 1}, False) == "split"
    assert c({"supported": 0, "refuted": 2, "uncertain": 1}, False) == "split"
    assert c({"supported": 2, "refuted": 1, "uncertain": 0}, True) == "escalated"
    assert c({"supported": 1, "refuted": 1, "uncertain": 1}, True) == "escalated"


def _fake_response(verdicts, final, escalated):
    panel = [{"model": f"model-{x}", "verdict": v, "confidence": 0.8,
              "routed_model": f"model-{x}", "mode": "mock", "latency_ms": 1,
              "tokens_in": 1, "tokens_out": 1, "attempts": 1, "cost_usd_est": 0.0}
             for x, v in zip("abc", verdicts)]
    escalation = {"model": "model-reasoning", "verdict": final, "confidence": 0.62,
                  "routed_model": "model-reasoning", "mode": "mock", "latency_ms": 1,
                  "tokens_in": 1, "tokens_out": 1, "attempts": 1,
                  "cost_usd_est": 0.0} if escalated else None
    return {"claim": "x", "mode": "mock", "final_verdict": final, "agreement": 0.67,
            "escalated": escalated,
            "counts": {v: verdicts.count(v) for v in calibration.VERDICTS},
            "panel": panel,
            "escalation": escalation}


def test_build_record_and_report_rates():
    # One exact match (escalated spec) + one fabricated deviation (split spec
    # observed as escalated): report must show observed-vs-expected rates.
    esc_spec = next(s for s in calibration.CALIBRATION_CLAIMS if s[1] == "escalated")
    split_spec = next(s for s in calibration.CALIBRATION_CLAIMS if s[1] == "split")
    rec_ok = calibration.build_record(esc_spec, _fake_response(
        ["supported", "supported", "refuted"], "supported", True))
    assert rec_ok["match"] is True and rec_ok["observed_class"] == "escalated"
    assert len(rec_ok["ledger_rows"]) == 4  # panel + escalation, cost labeled
    assert all(r["cost_is_estimated"] is True for r in rec_ok["ledger_rows"])
    rec_bad = calibration.build_record(split_spec, _fake_response(
        ["supported", "refuted", "supported"], "supported", True))
    assert rec_bad["match"] is False and rec_bad["observed_class"] == "escalated"
    out = calibration.format_report(
        [rec_ok, rec_bad],
        {"mode": "mock", "panel_models": ["model-a", "model-b", "model-c"],
         "escalation_model": "model-reasoning"},
        "http://127.0.0.1:9", "2026-12-15T00:00:00+00:00")
    assert "MOCK" in out and "hash-seeded" in out and "not ground-truth" in out
    assert "Matches: 1/2" in out
    assert "Split rate (agreement < 1.0) | 2/2 (1.00) | 8/16 (0.50)" in out
    assert "Escalation rate | 2/2 (1.00) | 4/16 (0.25)" in out
    assert "escalated 1/1" in out and "split 0/1" in out


def test_end_to_end_mock_matches_all_expectations():
    with tempfile.TemporaryDirectory() as td:
        json_out = os.path.join(td, "calibration.json")
        rc = calibration.main(["--mode", "mock", "--json", json_out])
        assert rc == 0, rc
        with open(json_out, encoding="utf-8") as f:
            records = json.load(f)
    assert len(records) == len(calibration.CALIBRATION_CLAIMS) == 16
    for rec in records:
        assert "error" not in rec, rec
        assert rec["mode"] == "mock", rec
        assert rec["match"] is True, rec
        assert rec["ledger_rows"] and all(
            r["routed_model"] and r["cost_is_estimated"] is True
            for r in rec["ledger_rows"])
    rates = calibration.compute_rates(records)
    assert rates["matches"] == 16 and rates["answered"] == 16
    assert rates["split_observed"] == rates["split_expected"] == (8, 0.5)
    assert rates["escalation_observed"] == rates["escalation_expected"] == (4, 0.25)
    assert rates["consensus_observed"] == rates["consensus_expected"] == (8, 0.5)
    assert rates["per_class"] == {c: (4, 4) for c in calibration.CLASSES}


def test_nexus_not_ready_exits_2():
    # Same guard as rehearsal: --mode nexus with no wiring must exit 2 before
    # any claim runs, emitting no report (never a mislabeled table).
    clean = {k: v for k, v in os.environ.items()
             if not k.startswith("NEXUS_") and k != "ENGINE_MODE"}
    clean["ENGINE_HISTORY"] = os.path.join(tempfile.mkdtemp(), "h.jsonl")
    out_buf, err_buf = io.StringIO(), io.StringIO()
    with mock.patch.dict(os.environ, clean, clear=True):
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            rc = calibration.main(["--mode", "nexus"])
    assert rc == 2, rc
    assert "not configured" in err_buf.getvalue()
    assert "Calibration report" not in out_buf.getvalue()


def test_base_url_mode_mismatch_exits_2():
    # A mock server addressed with --mode nexus must be refused (exit 2),
    # never reported as a live calibration measurement.
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import rehearsal
    port = rehearsal._free_port()
    env = dict(os.environ, ENGINE_MODE="mock", PORT=str(port),
               ENGINE_HISTORY=os.path.join(tempfile.mkdtemp(), "h.jsonl"))
    proc = subprocess.Popen([sys.executable, "server.py"],
                            cwd=os.path.join(ROOT, "app"), env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        rehearsal._wait_for_health(f"http://127.0.0.1:{port}", proc)
        err_buf = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err_buf):
            rc = calibration.main(["--mode", "nexus",
                                   "--base-url", f"http://127.0.0.1:{port}"])
        assert rc == 2, rc
        assert "disagrees with server mode" in err_buf.getvalue()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)


if __name__ == "__main__":
    test_set_shape_consistency_and_doc_sync()
    test_classify_counts_classes()
    test_build_record_and_report_rates()
    test_end_to_end_mock_matches_all_expectations()
    test_nexus_not_ready_exits_2()
    test_base_url_mode_mismatch_exits_2()
    print("ALL CALIBRATION TESTS PASS")
