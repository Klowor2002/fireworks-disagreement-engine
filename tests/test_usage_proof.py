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


def test_nexus_base_url_full_endpoint_not_doubled():
    # Regression: a dashboard URL pasted as the full endpoint
    # (.../v1/chat/completions) was suffixed again, POSTing to
    # .../chat/completions/chat/completions (404 on every panel call).
    # The base form (.../v1) and trailing-slash forms must keep working.
    import json as _json
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    seen_paths = []

    class Stub(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            seen_paths.append(self.path)
            _json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0))
            if self.path != "/v1/chat/completions":
                b = _json.dumps({"error": "not found"}).encode()
                self.send_response(404)
            else:
                b = _json.dumps({"model": "routed-m1",
                                   "usage": {"prompt_tokens": 11, "completion_tokens": 7},
                                   "choices": [{"message": {"content": _json.dumps(
                                       {"verdict": "supported", "confidence": 0.8,
                                        "evidence": "ok", "source_hint": "x"})}}]}).encode()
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
        for suffix in ("/v1", "/v1/", "/v1/chat/completions", "/v1/chat/completions/"):
            seen_paths.clear()
            env = {"ENGINE_HISTORY": hist, "ENGINE_MODE": "nexus",
                   "NEXUS_BASE_URL": f"http://127.0.0.1:{port}{suffix}",
                   "NEXUS_API_KEY": _SENTINEL, "NEXUS_TIMEOUT_S": "5",
                   "NEXUS_MODELS": "m1,m2,m3", "NEXUS_ESCALATION_MODEL": "esc"}
            with mock.patch.dict(os.environ, env, clear=True):
                r = engine.run_panel("base url probe", mode="nexus")
            assert seen_paths and all(p == "/v1/chat/completions" for p in seen_paths), \
                (suffix, seen_paths)
            assert all(p["parse_ok"] for p in r["panel"]), (suffix, r["panel"])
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
    # Exit-2 stdout is also exactly one parseable JSON document (preflight).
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


def _stub_handler(verdict_for_model, esc_code=200):
    import json as _json
    from http.server import BaseHTTPRequestHandler

    class Stub(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            body = _json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0))
            model = body.get("model", "?")
            if model == "esc" and esc_code != 200:
                b = _json.dumps({"error": "escalation unavailable"}).encode()
                self.send_response(esc_code)
            else:
                obj = {"model": f"routed-{model}",
                       "usage": {"prompt_tokens": 11, "completion_tokens": 7},
                       "choices": [{"message": {"content": _json.dumps(
                           {"verdict": verdict_for_model(model), "confidence": 0.8,
                            "evidence": "ok", "source_hint": "x"})}}]}
                b = _json.dumps(obj).encode()
                self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

    return Stub


def _run_smoke_against_stub(verdict_for_model, esc_code=200):
    from http.server import ThreadingHTTPServer
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _stub_handler(verdict_for_model, esc_code))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        return _run_smoke({
            "ENGINE_MODE": "nexus",
            "NEXUS_BASE_URL": f"http://127.0.0.1:{port}/v1",
            "NEXUS_API_KEY": _SENTINEL,
            "NEXUS_MODELS": "m1,m2,m3",
            "NEXUS_ESCALATION_MODEL": "esc",
            "NEXUS_TIMEOUT_S": "5",
            "ENGINE_HISTORY": os.path.join(tempfile.mkdtemp(), "smoke-h.jsonl"),
        })
    finally:
        srv.shutdown()
        srv.server_close()


def test_smoke_stub_success_single_json():
    # Stdout must be exactly one JSON document (the captured evidence
    # artifact), with the verdict in-band — not readiness JSON + payload
    # JSON + a plain-text line concatenated.
    p = _run_smoke_against_stub(lambda model: "supported")
    assert p.returncode == 0, (p.returncode, p.stdout, p.stderr)
    doc = json.loads(p.stdout)
    assert doc["smoke"] == "OK" and doc["mode"] == "nexus"
    assert [r["routed_model"] for r in doc["ledger_rows"]] == \
        ["routed-m1", "routed-m2", "routed-m3"]
    assert _SENTINEL not in p.stdout and _SENTINEL not in p.stderr


def test_smoke_stub_escalation_failure_exits_1():
    # Regression: smoke checked only panel entries, so a failed
    # adjudicator (parse_ok=false error entry) still exited 0/"OK" and
    # passed the live-activation gate with broken escalation.
    p = _run_smoke_against_stub(
        lambda model: "refuted" if model == "m2" else "supported", esc_code=500)
    assert p.returncode == 1, (p.returncode, p.stdout, p.stderr)
    doc = json.loads(p.stdout)
    assert doc["smoke"] == "FAILED" and doc["escalated"] is True
    assert doc["ledger_rows"][-1]["routed_model"] == "not_returned"
    assert "FAILED" in p.stderr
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
    # Regression (16 Dec): the owner claimed the pass himself on 16 Dec;
    # the runbook must not regress to the stale pre-claim state that
    # told the parent the card decision was still pending / no claim
    # existed, which contradicts the owner's own claim step.
    assert "claimed by the owner himself on 16 Dec 2026" in doc
    assert "secure card" in doc
    for stale in ("Decision: `[PENDING — do not claim until filled]`",
                  "**No claim, card, or key exists** yet"):
        assert stale not in doc, stale
    # Audit fix (17 Dec): the verdict card shows the mean of the majority-side
    # panel confidences on non-escalated runs, so the submission copy must not
    # claim confidence is "never averaged across models".
    fields = open(os.path.join(ROOT, "docs", "HACKERSQUAD-FIELDS.md"), encoding="utf-8").read()
    pack = open(os.path.join(ROOT, "docs", "SUBMISSION-PACK.md"), encoding="utf-8").read()
    for name, text in (("HACKERSQUAD-FIELDS.md", fields), ("SUBMISSION-PACK.md", pack)):
        for stale in ("never averaged across models", "never a cross-model average",
                      "never averaged into a fake accuracy"):
            assert stale not in text, (name, stale)
    assert "majority-side panel confidences" in fields and "majority-side panel confidences" in pack


if __name__ == "__main__":
    test_ledger_per_model_carries_routed_model()
    test_ledger_rows_helper_labels_estimate()
    test_cli_ledger_export()
    test_nexus_stub_ledger_rows_routed_from_response()
    test_nexus_base_url_full_endpoint_not_doubled()
    test_smoke_no_key_fails_cleanly()
    test_smoke_refuses_mock()
    test_smoke_stub_success_single_json()
    test_smoke_stub_escalation_failure_exits_1()
    test_rehearsal_json_ledger_rows()
    test_rehearsal_nexus_not_ready_exits_2()
    test_runbook_present_and_gated()
    print("ALL USAGE-PROOF TESTS PASS")
