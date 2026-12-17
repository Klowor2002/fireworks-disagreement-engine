import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
_TMP_HISTORY = os.path.join(tempfile.mkdtemp(prefix="engine-tests-"), "history.jsonl")
os.environ["ENGINE_HISTORY"] = _TMP_HISTORY
import engine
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
    os.environ["ENGINE_HISTORY"] = os.path.join(tempfile.mkdtemp(), "h.jsonl")
    from engine import config_status, read_history
    c = config_status()
    assert "nexus_key_set" in c and not any("key" in k and isinstance(v, str) and len(v) > 8
                                            for k, v in c.items())  # no secret values
    run_panel("Water boils at 100C at sea level", mode="mock")
    h = read_history()
    assert len(h) == 1 and h[0]["ledger"]["calls"] >= 3
    assert all("routed_model" in p for p in run_panel("x claim", mode="mock")["panel"])

def test_hostile_claims():
    for bad in (123, 4.5, True, ["x"], {"x": 1}, None):
        try:
            run_panel(bad, mode="mock"); assert False, bad
        except ValueError as e:
            assert "claim must be a string" in str(e)
    for bad in ("a\x00b", "a\x1fb", "a\x7fb", "a\x0bb"):
        try:
            run_panel(bad, mode="mock"); assert False, repr(bad)
        except ValueError as e:
            assert "control character" in str(e)
    try:
        run_panel("bad \ud800 claim", mode="mock"); assert False
    except ValueError as e:
        assert "invalid Unicode" in str(e)
    # tab/newline inside a pasted claim stay valid
    r = run_panel("line one\nline two\tend", mode="mock")
    assert len(r["panel"]) == 3

def test_mode_and_config_validation():
    from unittest import mock
    for bad_mode in ("typo", 123):
        try:
            run_panel("a claim", mode=bad_mode); assert False, bad_mode
        except ValueError as e:
            assert "invalid mode" in str(e)
    assert run_panel("a claim", mode=" MOCK ")["mode"] == "mock"
    for bad_models in ("", "only-one", "a,b", "a,a,b", "a,b,c,d"):
        with mock.patch.dict(os.environ, {"ENGINE_HISTORY": _TMP_HISTORY,
                                          "NEXUS_MODELS": bad_models}, clear=True):
            try:
                run_panel("a claim", mode="mock"); assert False, bad_models
            except ValueError as e:
                assert "exactly 3 distinct" in str(e)
    # nexus requested but not wired: friendly names only, never the secret value
    with mock.patch.dict(os.environ, {"ENGINE_HISTORY": _TMP_HISTORY, "ENGINE_MODE": "nexus",
                                      "NEXUS_API_KEY": "super-secret-test-value"}, clear=True):
        try:
            run_panel("a claim", mode="nexus"); assert False
        except ValueError as e:
            assert "NEXUS_BASE_URL" in str(e) and "Nexus mode is not configured" in str(e)
            assert "super-secret-test-value" not in str(e)
        c = engine.config_status()
        assert c["mode"] == "nexus" and c["ready_for_nexus"] is False
        assert "NEXUS_BASE_URL" in c["missing_nexus_vars"] and c["config_problems"]
        import json as _json
        assert "super-secret-test-value" not in _json.dumps(c)
    with mock.patch.dict(os.environ, {"ENGINE_HISTORY": _TMP_HISTORY, "ENGINE_MODE": "NeXuS"}, clear=True):
        c = engine.config_status()
        assert c["mode"] == "nexus" and c["ready_for_nexus"] is False and c["config_problems"]
    with mock.patch.dict(os.environ, {"ENGINE_HISTORY": _TMP_HISTORY, "ENGINE_MODE": "typo"}, clear=True):
        c = engine.config_status()
        assert c["mode"] == "typo" and "ENGINE_MODE" in c["config_problems"][0]
    with mock.patch.dict(os.environ, {"ENGINE_HISTORY": _TMP_HISTORY, "ENGINE_MODE": "nexus",
                                      "NEXUS_BASE_URL": "not-a-url", "NEXUS_API_KEY": "dummy"}, clear=True):
        try:
            run_panel("a claim", mode="nexus"); assert False
        except ValueError as e:
            assert "NEXUS_BASE_URL must be an http(s) URL" in str(e)
    with mock.patch.dict(os.environ, {"ENGINE_HISTORY": _TMP_HISTORY, "ENGINE_MODE": "nexus",
                                      "NEXUS_BASE_URL": "https://example.invalid/v1",
                                      "NEXUS_API_KEY": "dummy", "NEXUS_TIMEOUT_S": "banana"}, clear=True):
        try:
            run_panel("a claim", mode="nexus"); assert False
        except ValueError as e:
            assert "NEXUS_TIMEOUT_S" in str(e)

def test_parse_hardening():
    assert parse_verdict('{"verdict":" SUPPORTED ","confidence":0.5,"evidence":"e"}')["verdict"] == "supported"
    r = parse_verdict('{"verdict":"supported","confidence":NaN,"evidence":null}')
    assert r["confidence"] == 0.0 and r["evidence"] == ""
    assert parse_verdict('{"verdict":"supported","confidence":true,"evidence":"e"}')["confidence"] == 0.0
    assert parse_verdict('{"verdict":"supported","confidence":Infinity,"evidence":"e"}')["confidence"] == 0.0
    assert parse_verdict('{"x":1} {"verdict":"refuted","confidence":0.9,"evidence":"e"}')["verdict"] == "refuted"
    assert parse_verdict([{"type": "text", "text": '{"verdict":"supported","confidence":0.9,"evidence":"e"}'}])["verdict"] == "supported"
    assert parse_verdict('{"verdict":"supported","confidence":0.9,"evidence":123}')["evidence"] == "123"

def test_ledger_invariants_mock():
    for i in range(10):
        r = run_panel(f"ledger probe {i}", mode="mock")
        assert sum(r["counts"].values()) == 3 and len(r["panel"]) == 3
        assert r["ledger"]["calls"] == 3 + (1 if r["escalated"] else 0)
        assert r["ledger"]["tokens_in"] == sum(p["tokens_in"] for p in r["ledger"]["per_model"])
        assert r["ledger"]["tokens_out"] == sum(p["tokens_out"] for p in r["ledger"]["per_model"])
        assert r["ledger"]["cost_usd_est"] == round(
            sum(p["cost_usd_est"] for p in r["ledger"]["per_model"]), 6)
        assert all(p["attempts"] == 1 and p["parse_ok"] and "routed_model" in p for p in r["panel"])

def test_tie_break_not_always_supported():
    # deterministic hash-seeded defaults: these claims are 1-1-1 splits whose
    # mock adjudicator hash verdicts differ (regression: tie used to always
    # resolve to 'supported' via dict-order max())
    finals = set()
    for claim in ("tie probe 4", "tie probe 8", "tie probe 13"):
        r = run_panel(claim, mode="mock")
        assert sorted(r["counts"].values()) == [1, 1, 1], claim
        finals.add(r["final_verdict"])
    assert finals == {"supported", "refuted", "uncertain"}

def test_error_entry_schema():
    from unittest import mock
    with mock.patch.dict(os.environ, {"ENGINE_HISTORY": _TMP_HISTORY, "ENGINE_MODE": "nexus",
                                      "NEXUS_BASE_URL": "https://example.invalid/v1",
                                      "NEXUS_API_KEY": "dummy"}, clear=True):
        with mock.patch.object(engine, "_nexus_call", side_effect=RuntimeError("boom")):
            r = run_panel("a claim", mode="nexus")
    assert len(r["panel"]) == 3
    for p in r["panel"]:
        assert p["verdict"] == "uncertain" and p["parse_ok"] is False
        assert p["routed_model"] == "not_returned" and p["attempts"] == 1
        assert p["latency_ms"] >= 0 and "boom" in p["error"]
        # Regression: a failed call returns no usable usage, so tokens/cost
        # must be null (shown "-"), never a fabricated 0 / $0.0 that totals
        # as free in the ledger (docs/NEXUS-INTEGRATION.md ledger contract).
        assert p["tokens_in"] is None and p["tokens_out"] is None
        assert p["cost_usd_est"] is None
    assert r["ledger"]["tokens_in"] is None and r["ledger"]["tokens_out"] is None
    assert r["ledger"]["cost_usd_est"] is None
    assert all(q["tokens_in"] is None and q["cost_usd_est"] is None
               for q in r["ledger"]["per_model"])

def test_result_flags_degraded_panels():
    from unittest import mock
    # Clean mock run: never degraded.
    r = run_panel("a clean mock claim", mode="mock")
    assert r["degraded"] is False and r["failed_calls"] == 0
    # All calls failing: agreement still reads 1.0 over uncertain fallbacks,
    # so the explicit flag is what consumers must check.
    with mock.patch.dict(os.environ, {"ENGINE_HISTORY": _TMP_HISTORY, "ENGINE_MODE": "nexus",
                                      "NEXUS_BASE_URL": "https://example.invalid/v1",
                                      "NEXUS_API_KEY": "dummy"}, clear=True):
        with mock.patch.object(engine, "_nexus_call", side_effect=RuntimeError("boom")):
            r = run_panel("a claim", mode="nexus")
    assert r["degraded"] is True and r["failed_calls"] == 3
    assert r["agreement"] == 1.0 and r["final_verdict"] == "uncertain"
    # One failed call in three: partial, still flagged with the exact count.
    calls = {"n": 0}
    def flaky(model, claim, extra=""):
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("boom")
        return engine._mock_call(model, claim)
    with mock.patch.dict(os.environ, {"ENGINE_HISTORY": _TMP_HISTORY, "ENGINE_MODE": "nexus",
                                      "NEXUS_BASE_URL": "https://example.invalid/v1",
                                      "NEXUS_API_KEY": "dummy"}, clear=True):
        with mock.patch.object(engine, "_nexus_call", side_effect=flaky):
            r = run_panel("a claim", mode="nexus")
    assert r["degraded"] is True and r["failed_calls"] == 1
    # The flag is carried into the history row (the ledger of record).
    hist = os.path.join(tempfile.mkdtemp(), "degraded.jsonl")
    with mock.patch.dict(os.environ, {"ENGINE_HISTORY": hist, "ENGINE_MODE": "nexus",
                                      "NEXUS_BASE_URL": "https://example.invalid/v1",
                                      "NEXUS_API_KEY": "dummy"}, clear=True):
        with mock.patch.object(engine, "_nexus_call", side_effect=RuntimeError("boom")):
            run_panel("history probe", mode="nexus")
        rows = engine.read_history(5)
    assert len(rows) == 1 and rows[0]["claim"] == "history probe"
    assert rows[0]["degraded"] is True and rows[0]["failed_calls"] == 3
    # Ledger exports carry the same truth: per-call `failed` on a live
    # result, run-level `degraded` from history (null on pre-flag rows,
    # never backfilled as a clean run).
    partial = engine.ledger_rows(r)
    assert len(partial) == 3 and sum(row["failed"] for row in partial) == 1
    assert not any(row["failed"] for row in engine.ledger_rows(
        run_panel("clean ledger probe", mode="mock")))
    assert all(row["degraded"] is True for row in engine.ledger_rows_from_history(rows))
    legacy = [{"claim": "c", "ledger": {"per_model": [{"model": "m", "latency_ms": 1}]}}]
    assert engine.ledger_rows_from_history(legacy)[0]["degraded"] is None

def test_base_url_scheme_and_malformed_url():
    from unittest import mock
    base = {"ENGINE_HISTORY": _TMP_HISTORY, "ENGINE_MODE": "nexus", "NEXUS_API_KEY": "dummy"}
    with mock.patch.dict(os.environ, {**base, "NEXUS_BASE_URL": "https://example.invalid/v1"}, clear=True):
        assert engine._base_url_problem() is None
        assert engine.config_status()["ready_for_nexus"] is True
    # http stays allowed for loopback stubs (the whole offline test suite).
    for loopback in ("http://127.0.0.1:9/v1", "http://localhost:9/v1",
                     "http://[::1]:9/v1", "http://127.5.5.5/v1"):
        with mock.patch.dict(os.environ, {**base, "NEXUS_BASE_URL": loopback}, clear=True):
            assert engine._base_url_problem() is None, loopback
    # http to anything else would put the bearer key on the wire in cleartext.
    for remote in ("http://example.invalid/v1", "http://localhost.evil.example/v1",
                   "http://127.0.0.1.evil.example/v1", "http://10.0.0.5/v1"):
        with mock.patch.dict(os.environ, {**base, "NEXUS_BASE_URL": remote}, clear=True):
            problem = engine._base_url_problem()
            assert problem and "https" in problem, remote
            c = engine.config_status()
            assert c["ready_for_nexus"] is False and "NEXUS_BASE_URL" in c["missing_nexus_vars"]
            try:
                run_panel("a claim", mode="nexus"); assert False, remote
            except ValueError as e:
                assert "https" in str(e) and "dummy" not in str(e)
    # A malformed URL is a reported problem, not an exception out of /health.
    for bad in ("http://[bad/v1", "https://[::1/v1", "http://", "not-a-url"):
        with mock.patch.dict(os.environ, {**base, "NEXUS_BASE_URL": bad}, clear=True):
            assert engine._base_url_problem(), bad
            assert engine.config_status()["ready_for_nexus"] is False, bad

def test_nexus_stub_retry_and_usage():
    import json as _json, threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from unittest import mock
    counts = {}
    ok = lambda **kw: {"choices": [{"message": {"content":
        '{"verdict":"supported","confidence":0.8,"evidence":"ok","source_hint":"x"}'}}], **kw}
    class Stub(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_POST(self):
            body = _json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0))
            model = body.get("model", "?")
            counts[model] = counts.get(model, 0) + 1
            def send(code, obj):
                b = _json.dumps(obj).encode()
                self.send_response(code); self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
            if model == "flaky" and counts[model] <= 2:
                return send(503, {"error": "shed"})
            if model == "flaky":
                return send(200, ok(model="routed-flaky", usage={"prompt_tokens": 11, "completion_tokens": 7}))
            if model == "nousage":
                return send(200, ok())
            if model == "badusage":
                return send(200, ok(model="routed-x", usage={"prompt_tokens": "x", "completion_tokens": None}))
            if model == "listcontent":
                return send(200, {"model": "routed-x", "usage": {"prompt_tokens": 11, "completion_tokens": 7},
                    "choices": [{"message": {"content": [{"type": "text", "text":
                        '{"verdict":"refuted","confidence":0.9,"evidence":"e","source_hint":"s"}'}]}}]})
            return send(200, ok(model="routed-good", usage={"prompt_tokens": 11, "completion_tokens": 7}))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        env = {"ENGINE_HISTORY": _TMP_HISTORY, "ENGINE_MODE": "nexus",
               "NEXUS_BASE_URL": f"http://127.0.0.1:{port}/v1",
               "NEXUS_API_KEY": "dummy", "NEXUS_TIMEOUT_S": "5"}
        with mock.patch.dict(os.environ, env, clear=True):
            r = engine._nexus_call("flaky", "a claim")
            assert r["attempts"] == 3 and counts["flaky"] == 3, r
            assert r["routed_model"] == "routed-flaky" and r["tokens_in"] == 11 and r["tokens_out"] == 7
            assert r["cost_usd_est"] == engine.estimate_cost("flaky", 11, 7)
            r = engine._nexus_call("nousage", "a claim")
            assert r["verdict"] == "supported" and r["tokens_in"] is None and r["tokens_out"] is None
            assert r["cost_usd_est"] is None and r["routed_model"] == "not_returned"
            r = engine._nexus_call("badusage", "a claim")
            assert r["verdict"] == "supported" and r["tokens_in"] is None and r["cost_usd_est"] is None
            r = engine._nexus_call("listcontent", "a claim")
            assert r["verdict"] == "refuted" and r["parse_ok"] is True
    finally:
        srv.shutdown(); srv.server_close()

def test_history_corruption_and_concurrency():
    import json as _json, threading
    from unittest import mock
    path = os.path.join(tempfile.mkdtemp(), "h.jsonl")
    with open(path, "w") as f:
        f.write('{"i": 1}\nnot-json\n{"i": 2}\n')
    with mock.patch.dict(os.environ, {"ENGINE_HISTORY": path}, clear=False):
        rows = engine.read_history(20)
        assert [r["i"] for r in rows] == [1, 2], rows  # one corrupt line must not nuke history
    path2 = os.path.join(tempfile.mkdtemp(), "h.jsonl")
    def row(i):
        return {"claim": f"c{i}", "mode": "mock", "final_verdict": "uncertain",
                "final_confidence": 0.0, "agreement": 1.0, "escalated": False, "ledger": {"calls": 3}}
    with mock.patch.dict(os.environ, {"ENGINE_HISTORY": path2}, clear=False):
        threads = [threading.Thread(target=engine.append_history, args=(row(i),)) for i in range(20)]
        for t in threads: t.start()
        for t in threads: t.join()
        rows = engine.read_history(100)
        assert len(rows) == 20 and {r["claim"] for r in rows} == {f"c{i}" for i in range(20)}
    path3 = os.path.join(tempfile.mkdtemp(), "h.jsonl")
    with open(path3, "w") as f:
        for i in range(150):
            f.write(_json.dumps({"i": i}) + "\n")
    with mock.patch.dict(os.environ, {"ENGINE_HISTORY": path3}, clear=False):
        assert [r["i"] for r in engine.read_history(5)] == [145, 146, 147, 148, 149]

def test_cli_errors():
    import subprocess
    appdir = os.path.join(os.path.dirname(__file__), "..", "app")
    env = dict(os.environ, ENGINE_HISTORY=_TMP_HISTORY)
    for k in ("NEXUS_BASE_URL", "NEXUS_API_KEY", "ENGINE_MODE"):
        env.pop(k, None)
    p = subprocess.run([sys.executable, "cli.py", "   "], cwd=appdir, env=env,
                       capture_output=True, text=True, timeout=20)
    assert p.returncode == 2 and "error: claim must be 1..4000 chars" in p.stderr, p.stderr
    assert "Traceback" not in p.stderr
    env2 = dict(env, ENGINE_MODE="nexus")
    p = subprocess.run([sys.executable, "cli.py", "a claim"], cwd=appdir, env=env2,
                       capture_output=True, text=True, timeout=20)
    assert p.returncode == 2 and "Nexus mode is not configured" in p.stderr, p.stderr
    assert "Traceback" not in p.stderr
    p = subprocess.run([sys.executable, "cli.py", "--config"], cwd=appdir, env=env,
                       capture_output=True, text=True, timeout=20)
    assert p.returncode == 0 and '"mode": "mock"' in p.stdout

if __name__ == "__main__":
    test_parse(); test_panel_mock(); test_bad_claim(); test_config_and_history()
    test_hostile_claims(); test_mode_and_config_validation(); test_parse_hardening()
    test_ledger_invariants_mock(); test_tie_break_not_always_supported()
    test_error_entry_schema(); test_result_flags_degraded_panels()
    test_base_url_scheme_and_malformed_url()
    test_nexus_stub_retry_and_usage()
    test_history_corruption_and_concurrency(); test_cli_errors()
    print("ALL TESTS PASS")
