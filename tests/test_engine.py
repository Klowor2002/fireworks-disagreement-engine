import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
from engine import parse_verdict, run_panel

def test_parse():
    assert parse_verdict('x {"verdict":"refuted","confidence":0.9,"evidence":"e"} y')["verdict"] == "refuted"
    assert parse_verdict("garbage")["verdict"] == "uncertain"
    assert parse_verdict('{"verdict":"maybe","confidence":9}')["confidence"] == 1.0

def test_panel_mock():
    r = run_panel("The moon landing was filmed in a studio", mode="mock")
    assert len(r["panel"]) == 3
    assert r["final_verdict"] in ("supported", "refuted", "uncertain")
    assert r["ledger"]["calls"] == 3 + (1 if r["escalated"] else 0)
    assert r["ledger"]["cost_usd_est"] >= 0
    # dissent = exactly the panel members not matching the majority verdict
    assert all(p["verdict"] != max(r["counts"], key=r["counts"].get) for p in r["dissent"])

def test_bad_claim():
    for bad in ("", "x" * 4001):
        try:
            run_panel(bad, mode="mock"); assert False
        except ValueError:
            pass

def test_config_and_history():
    import tempfile
    from engine import config_status, read_history
    os.environ["ENGINE_HISTORY"] = os.path.join(tempfile.mkdtemp(), "h.jsonl")
    c = config_status()
    assert "nexus_key_set" in c and not any("key" in k and isinstance(v, str) and len(v) > 8
                                            for k, v in c.items())  # no secret values
    run_panel("Water boils at 100C at sea level", mode="mock")
    h = read_history()
    assert len(h) == 1 and h[0]["ledger"]["calls"] >= 3
    assert all("routed_model" in p for p in run_panel("x claim", mode="mock")["panel"])

if __name__ == "__main__":
    test_parse(); test_panel_mock(); test_bad_claim(); test_config_and_history(); print("ALL TESTS PASS")
