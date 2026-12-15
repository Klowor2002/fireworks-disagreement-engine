"""Usage-proof instrumentation tests: per-call ledger export + Nexus smoke.

Run standalone:  python3 tests/test_usage_proof.py
Also collectable by pytest. No network beyond a localhost Nexus stub;
no real key is ever used or printed (sentinel values assert that).
"""
import contextlib, importlib.util, io, json, os, subprocess, sys, tempfile, threading
from unittest import mock

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "app"))
_TMP_HISTORY = os.path.join(tempfile.mkdtemp(prefix="usage-proof-tests-"), "history.jsonl")
os.environ["ENGINE_HISTORY"] = _TMP_HISTORY
import engine

_spec = importlib.util.spec_from_file_location(
    "rehearsal", os.path.join(ROOT, "scripts", "rehearsal.py"))
rehearsal = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rehearsal)

_SENTINEL = "sentinel-key-must-never-print"


def _run_smoke(env_extra):
    appdir = os.path.join(ROOT, "app")
    env = {k: v for k, v in os.environ.items()
           if k not in ("NEXUS_BASE_URL", "NEXUS_API_KEY", "NEXUS_MODELS",
                        "NEXUS_ESCALATION_MODEL", "NEXUS_TIMEOUT_S", "ENGINE_MODE")}
    env.update(env_extra)
    return subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts", "nexus_smoke.py"), "a claim"],
        cwd=appdir, env=env, capture_output=True, text=True, timeout=30)


def _run_smoke_against_stub(unparseable_model=None):
    """Run scripts/nexus_smoke.py (subprocess) against a localhost Nexus stub.

    Returns the CompletedProcess; the stub is shut down before returning.
    """
    import json as _json
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Stub(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            body = _json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0))
            model = body.get("model", "?")
            if model == unparseable_model:
                content = "this is not json"
            else:
                verdict = "refuted" if model == "m2" else "supported"
                content = _json.dumps({"verdict": verdict, "confidence": 0.8,
                                       "evidence": "ok", "source_hint": "x"})
            obj = {"model": f"routed-{model}",
                   "usage": {"prompt_tokens": 11, "completion_tokens": 7},
                   "choices": [{"message": {"content": content}}]}
            b = _json.dumps(obj).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        env = {k: v for k, v in os.environ.items()
               if k not in ("NEXUS_BASE_URL", "NEXUS_API_KEY", "NEXUS_MODELS",
                            "NEXUS_ESCALATION_MODEL", "NEXUS_TIMEOUT_S", "ENGINE_MODE")}
        env.update({"ENGINE_MODE": "nexus",
                    "NEXUS_BASE_URL": f"http://127.0.0.1:{port}/v1",
                    "NEXUS_API_KEY": _SENTINEL, "NEXUS_TIMEOUT_S": "5",
                    "NEXUS_MODELS": "m1,m2,m3", "NEXUS_ESCALATION_MODEL": "esc",
                    "ENGINE_HISTORY": os.path.join(tempfile.mkdtemp(), "h.jsonl")})
        return subprocess.run(
            [sys.executable, os.path.join(ROOT, "scripts", "nexus_smoke.py"), "a claim"],
            cwd=os.path.join(ROOT, "app"), env=env,
            capture_output=True, text=True, timeout=30)
    finally:
        srv.shutdown()
        srv.server_close()


def test_ledger_per_model_carries_routed_model():
    # Regression: per_model/history dropped routed_model (the model id from
    # the API response), so the exported ledger could not prove model usage.
    r = engine.run_panel("The Eiffel Tower was completed in 1889.", mode="mock")
    assert all(p["routed_model"] for p in r["ledger"]["per_model"])
    assert [p["routed_model"] for p in r["ledger"]["per_model"]] == \
        [p["routed_model"] for p in r["panel"]] + \
        ([r["escalation"]["routed_model"]] if r["escalation"] else [])
    hist = engine.read_history(5)
    assert hist and all(p["routed_model"] for p in hist[-1]["ledger"]["per_model"])


def test_ledger_rows_helper_labels_estimate():
    r = engine.run_panel("ledger rows probe", mode="mock")
    rows = engine.ledger_rows(r)
    assert len(rows) == r["ledger"]["calls"] >= 3
    for row in rows:
        assert row["cost_is_estimated"] is True
        assert row["routed_model"] and row["mode"] == "mock"
        assert row["latency_ms"] >= 0 and row["tokens_in"] is not None
        assert row["cost_usd_est"] is not None
    flat = engine.ledger_rows_from_history(engine.read_history(5))
    assert flat and all(row["cost_is_estimated"] is True for row in flat)
    # Pre-fix history rows (no routed_model captured) export not_returned,
    # never an invented model id.
    legacy = [{"ts": "t", "claim": "c", "mode": "mock", "final_verdict": "supported",
               "ledger": {"calls": 1, "per_model": [
                   {"model": "m", "latency_ms": 1, "tokens_in": 1,
                    "tokens_out": 1, "cost_usd_est": 0.1, "attempts": 1}]}}]
    out = engine.ledger_rows_from_history(legacy)
    assert out[0]["routed_model"] == "not_returned"


def test_cli_ledger_export():
    run_hist = os.path.join(tempfile.mkdtemp(), "h.jsonl")
    with mock.patch.dict(os.environ, {"ENGINE_HISTORY": run_hist}, clear=False):
        engine.run_panel("cli ledger probe", mode="mock")
    env = dict(os.environ, ENGINE_HISTORY=run_hist)
    p = subprocess.run([sys.executable, "cli.py", "--ledger"],
                       cwd=os.path.join(ROOT, "app"), env=env,
                       capture_output=True, text=True, timeout=20)
    assert p.returncode == 0, p.stderr
    doc = json.loads(p.stdout)
    assert doc["cost_is_estimated"] is True and len(doc["rows"]) >= 3
    assert all(row["routed_model"] and row["cost_is_estimated"] is True
               for row in doc["rows"])


def test_nexus_stub_ledger_rows_routed_from_response():
    import json as _json
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Stub(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            body = _json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0))
            model = body.get("model", "?")
            verdict = "refuted" if model == "m2" else "supported"
            obj = {"model": f"routed-{model}",
                   "usage": {"prompt_tokens": 11, "completion_tokens": 7},
                   "choices": [{"message": {"content": _json.dumps(
                       {"verdict": verdict, "confidence": 0.8,
                        "evidence": "ok", "source_hint": "x"})}}]}
            b = _json.dumps(obj).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    hist = os.path.join(tempfile.mkdtemp(), "h.jsonl")
    try:
        env = {"ENGINE_HISTORY": hist, "ENGINE_MODE": "nexus",
               "NEXUS_BASE_URL": f"http://127.0.0.1:{port}/v1",
               "NEXUS_API_KEY": _SENTINEL, "NEXUS_TIMEOUT_S": "5",
               "NEXUS_MODELS": "m1,m2,m3", "NEXUS_ESCALATION_MODEL": "esc"}
        with mock.patch.dict(os.environ, env, clear=True):
            r = engine.run_panel("stub claim", mode="nexus")
            assert r["escalated"] is True  # m2 refuted vs m1/m3 supported
            rows = engine.ledger_rows(r)
            assert [row["routed_model"] for row in rows] == \
                ["routed-m1", "routed-m2", "routed-m3", "routed-esc"]
            assert all(row["mode"] == "nexus" and row["tokens_in"] == 11
                       and row["cost_is_estimated"] is True for row in rows)
            assert [p["routed_model"] for p in r["ledger"]["per_model"]] == \
                ["routed-m1", "routed-m2", "routed-m3", "routed-esc"]
            assert _SENTINEL not in _json.dumps(rows)
            flat = engine.ledger_rows_from_history(engine.read_history(5))
            assert flat[-1]["routed_model"] == "routed-esc"
    finally:
        srv.shutdown()
        srv.server_close()


def test_smoke_no_key_fails_cleanly():
    # Key present but base URL missing: exit 2, names only, sentinel absent.
    p = _run_smoke({"ENGINE_MODE": "nexus", "NEXUS_API_KEY": _SENTINEL})
    assert p.returncode == 2, (p.returncode, p.stdout, p.stderr)
    assert "NEXUS_BASE_URL" in p.stderr and "not ready" in p.stderr
    assert "Traceback" not in p.stderr and "Traceback" not in p.stdout
    assert _SENTINEL not in p.stdout and _SENTINEL not in p.stderr
    # Exit-2 stdout is still exactly one parseable JSON document (preflight).
    doc = json.loads(p.stdout)
    assert doc["mode"] == "nexus" and doc["ready_for_nexus"] is False
    assert "NEXUS_BASE_URL" in doc["missing_nexus_vars"]
    # No key at all: same clean failure.
    p = _run_smoke({"ENGINE_MODE": "nexus"})
    assert p.returncode == 2 and "NEXUS_API_KEY" in p.stderr
    assert "Traceback" not in p.stderr


def test_smoke_refuses_mock():
    p = _run_smoke({"ENGINE_MODE": "mock", "NEXUS_API_KEY": _SENTINEL})
    assert p.returncode == 2, (p.returncode, p.stdout, p.stderr)
    assert "not 'nexus'" in p.stderr
    assert _SENTINEL not in p.stdout and _SENTINEL not in p.stderr


def test_smoke_success_stdout_single_json():
    # Regression: smoke used to print the preflight JSON, then the payload
    # JSON, then a plain "smoke OK" line — all on stdout — so the evidence
    # file the runbook tells judges to save (.json) was unparseable
    # (json.JSONDecodeError: Extra data). Stdout must be ONE JSON document;
    # preflight fields are merged into the payload, human lines go to stderr.
    p = _run_smoke_against_stub()
    assert p.returncode == 0, (p.returncode, p.stdout, p.stderr)
    doc = json.loads(p.stdout)
    assert doc["mode"] == "nexus" and doc["ready_for_nexus"] is True
    assert doc["missing_nexus_vars"] == []
    assert doc["panel_models"] == ["m1", "m2", "m3"]
    assert doc["escalation_model"] == "esc"
    assert [r["routed_model"] for r in doc["ledger_rows"]] == \
        ["routed-m1", "routed-m2", "routed-m3", "routed-esc"]
    assert all(r["cost_is_estimated"] is True for r in doc["ledger_rows"])
    assert "smoke OK" in p.stderr
    assert _SENTINEL not in p.stdout and _SENTINEL not in p.stderr


def test_smoke_failure_stdout_single_json():
    # Exit-1 path (one panel reply unparseable): stdout still ONE JSON
    # document carrying ledger_rows; the failure line is on stderr.
    p = _run_smoke_against_stub(unparseable_model="m2")
    assert p.returncode == 1, (p.returncode, p.stdout, p.stderr)
    doc = json.loads(p.stdout)
    assert doc["mode"] == "nexus" and doc["ledger_rows"]
    assert "smoke FAILED" in p.stderr
    assert _SENTINEL not in p.stdout and _SENTINEL not in p.stderr


def test_rehearsal_json_ledger_rows():
    with tempfile.TemporaryDirectory() as td:
        json_out = os.path.join(td, "records.json")
        rc = rehearsal.main(["--mode", "mock", "--json", json_out])
        assert rc == 0, rc
        with open(json_out, encoding="utf-8") as f:
            records = json.load(f)
    for rec in records:
        assert rec["ledger_rows"] and rec["ledger"]["cost_is_estimated"] is True
        for row in rec["ledger_rows"]:
            assert row["routed_model"] and row["tokens_in"] is not None
            assert row["latency_ms"] >= 0 and row["cost_is_estimated"] is True


def test_rehearsal_nexus_not_ready_exits_2():
    # Regression: --mode nexus spawn with no wiring used to label the table
    # "NEXUS — live calls" and emit 10 ERROR rows (exit 1). Setup errors
    # must exit 2 before any claim runs, emitting no table.
    clean = {k: v for k, v in os.environ.items()
             if not k.startswith("NEXUS_") and k != "ENGINE_MODE"}
    clean["ENGINE_HISTORY"] = os.path.join(tempfile.mkdtemp(), "h.jsonl")
    buf = io.StringIO()
    with mock.patch.dict(os.environ, clean, clear=True):
        with contextlib.redirect_stderr(buf), \
                contextlib.redirect_stdout(io.StringIO()):
            rc = rehearsal.main(["--mode", "nexus"])
    assert rc == 2, rc
    assert "not configured" in buf.getvalue()
    assert "Rehearsal splits table" not in buf.getvalue()


def test_runbook_present_and_gated():
    path = os.path.join(ROOT, "docs", "NEXUS-ACTIVATION-RUNBOOK.md")
    with open(path, encoding="utf-8") as f:
        doc = f.read()
    for needle in ("Decision gate", "card + auto-renew", "nexus_smoke.py",
                   "--ledger", "Variant A", "Variant B",
                   "cost_is_estimated", "never"):
        assert needle in doc, needle


if __name__ == "__main__":
    test_ledger_per_model_carries_routed_model()
    test_ledger_rows_helper_labels_estimate()
    test_cli_ledger_export()
    test_nexus_stub_ledger_rows_routed_from_response()
    test_smoke_no_key_fails_cleanly()
    test_smoke_refuses_mock()
    test_smoke_success_stdout_single_json()
    test_smoke_failure_stdout_single_json()
    test_rehearsal_json_ledger_rows()
    test_rehearsal_nexus_not_ready_exits_2()
    test_runbook_present_and_gated()
    print("ALL USAGE-PROOF TESTS PASS")
