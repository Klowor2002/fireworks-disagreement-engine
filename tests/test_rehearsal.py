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
    assert "not a measured Nexus split rate" in out
    assert rehearsal.dissent_text([]) == "—"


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
        assert rec["mode"] == "mock"
        assert rec["verdict"] in ("supported", "refuted", "uncertain")
        assert rec["agreement"] in (0.33, 0.67, 1.0)
        assert sum(rec["counts"].values()) == 3
        assert len(rec["panel"]) == 3
        # dissent preserved exactly: panel members off the majority verdict
        top = max(rec["counts"], key=rec["counts"].get)
        assert all(d["verdict"] != top for d in rec["dissent"])


if __name__ == "__main__":
    test_claims_match_rehearsal_doc()
    test_format_report_mock_labels_and_rows()
    test_harness_mock_end_to_end()
    print("ALL REHEARSAL TESTS PASS")
