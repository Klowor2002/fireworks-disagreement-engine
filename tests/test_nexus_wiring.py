"""Fireworks/Nexus wiring hardening: env handling, model ids, timeout/retry,
graceful mock fallback, and error UI contracts.

Run standalone:  python3 tests/test_nexus_wiring.py
Also collectable by pytest. Every HTTP interaction is a localhost stub or a
patched opener — no external network, no real key. A sentinel value stands in
for the key and every assertion that touches output checks the sentinel never
appears, so a leak fails the suite.
"""
import importlib.util, io, json, os, socket, subprocess, sys, tempfile, threading, time, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "app"))
_TMP_HISTORY = os.path.join(tempfile.mkdtemp(prefix="nexus-wiring-tests-"), "history.jsonl")
os.environ["ENGINE_HISTORY"] = _TMP_HISTORY
import engine

_SENTINEL = "sentinel-key-must-never-appear"
# The suite must never inherit real wiring from the ambient environment.
for _k in ("NEXUS_BASE_URL", "NEXUS_API_KEY", "NEXUS_MODELS", "NEXUS_ESCALATION_MODEL",
           "NEXUS_TIMEOUT_S", "NEXUS_MAX_ATTEMPTS", "NEXUS_FALLBACK", "ENGINE_MODE"):
    os.environ.pop(_k, None)

_OK_CONTENT = json.dumps({"verdict": "supported", "confidence": 0.8,
                          "evidence": "ok", "source_hint": "x"})


def _ok_body(model="routed-model", usage=True):
    doc = {"model": model, "choices": [{"message": {"content": _OK_CONTENT}}]}
    if usage:
        doc["usage"] = {"prompt_tokens": 11, "completion_tokens": 7}
    return doc


def _stub(code=200, body=None, retry_after=None, sleep_s=0.0, counts=None,
          raw_body=None, headers=None):
    """A localhost Nexus stub. Returns (server, port, hit_counter)."""
    hits = {"n": 0, "paths": [], "auth": [], "bodies": []}

    class Stub(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def do_POST(self):
            hits["n"] += 1
            hits["paths"].append(self.path)
            hits["auth"].append(self.headers.get("Authorization"))
            n = int(self.headers.get("Content-Length", 0) or 0)
            raw = self.rfile.read(n)
            try:
                hits["bodies"].append(json.loads(raw))
            except Exception:
                hits["bodies"].append(None)
            if sleep_s:
                time.sleep(sleep_s)
            payload = raw_body if raw_body is not None else json.dumps(
                body if body is not None else _ok_body()).encode()
            try:
                self.send_response(code)
                for k, v in (headers or {}).items():
                    self.send_header(k, v)
                if retry_after is not None:
                    self.send_header("Retry-After", str(retry_after))
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except (BrokenPipeError, ConnectionResetError):
                pass  # client gave up (timeout test) — expected

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1], hits


def _env(port, **over):
    env = {"ENGINE_HISTORY": _TMP_HISTORY, "ENGINE_MODE": "nexus",
           "NEXUS_BASE_URL": f"http://127.0.0.1:{port}/v1",
           "NEXUS_API_KEY": _SENTINEL, "NEXUS_TIMEOUT_S": "5",
           "NEXUS_MODELS": "m1,m2,m3", "NEXUS_ESCALATION_MODEL": "esc"}
    env.update(over)
    return env


def _assert_no_key(text):
    assert _SENTINEL not in text, "API key leaked into output"


# --------------------------------------------------------------------------
# env handling
# --------------------------------------------------------------------------

def test_env_quotes_whitespace_and_bearer_prefix_are_normalized():
    # A quoted key / a pasted "Bearer fw_..." / trailing whitespace are the
    # common wiring mistakes; all must work and all must never leak.
    for raw in (f'"{_SENTINEL}"', f"  {_SENTINEL}  ", f"Bearer {_SENTINEL}",
                f"'bearer {_SENTINEL}'"):
        with mock.patch.dict(os.environ, {"NEXUS_API_KEY": raw}, clear=True):
            assert engine._api_key() == _SENTINEL, raw
    for empty in ("  ", "Bearer ", "bearer", '"Bearer "', "  Bearer  "):
        with mock.patch.dict(os.environ, {"NEXUS_API_KEY": empty}, clear=True):
            assert engine._api_key() == "", empty


def test_env_key_with_header_illegal_char_is_a_config_error():
    # A newline/space inside the key cannot be sent in a header; it must fail
    # at preflight with a fixable message, not deep inside http.client.
    for bad in ("fw key", "fw\tkey", "fw\nkey"):
        with mock.patch.dict(os.environ, {"NEXUS_API_KEY": bad}, clear=True):
            problems = engine._nexus_problems()
            assert any("NEXUS_API_KEY" in p for p in problems), (bad, problems)
            assert "NEXUS_API_KEY" in engine._missing_nexus_vars()


def test_env_base_url_rejects_plaintext_http_for_remote_hosts():
    # The bearer token must never cross the network in cleartext.
    for bad in ("http://api.fireworks.ai/inference/v1", "http://example.invalid/v1"):
        with mock.patch.dict(os.environ, {"NEXUS_BASE_URL": bad}, clear=True):
            problem = engine._base_url_problem()
            assert problem and "https" in problem, (bad, problem)
    for good in ("https://api.fireworks.ai/inference/v1",
                 "http://127.0.0.1:8090/v1", "http://localhost:8090/v1"):
        with mock.patch.dict(os.environ, {"NEXUS_BASE_URL": good}, clear=True):
            assert engine._base_url_problem() is None, good


def test_env_config_status_never_exposes_key_or_url():
    with mock.patch.dict(os.environ, _env(9), clear=True):
        cfg = engine.config_status()
    blob = json.dumps(cfg)
    _assert_no_key(blob)
    assert "127.0.0.1:9" not in blob  # base URL is a boolean, not a value
    assert cfg["nexus_key_set"] is True and cfg["nexus_base_url_set"] is True
    assert cfg["ready_for_nexus"] is True and cfg["config_problems"] == []


def test_env_timeout_and_attempts_bounds():
    for bad in ("0", "121", "-1", "nan", "inf", "banana", ""):
        with mock.patch.dict(os.environ, {"NEXUS_TIMEOUT_S": bad}, clear=True):
            if bad == "":
                assert engine._timeout_s() == 60.0  # empty means default
            else:
                try:
                    engine._timeout_s(); assert False, bad
                except ValueError as e:
                    assert "NEXUS_TIMEOUT_S" in str(e)
    for bad in ("0", "6", "-1", "x"):
        with mock.patch.dict(os.environ, {"NEXUS_MAX_ATTEMPTS": bad}, clear=True):
            try:
                engine._max_attempts(); assert False, bad
            except ValueError as e:
                assert "NEXUS_MAX_ATTEMPTS" in str(e)
    with mock.patch.dict(os.environ, {"NEXUS_MAX_ATTEMPTS": "5"}, clear=True):
        assert engine._max_attempts() == 5


def test_env_fallback_value_is_validated():
    assert engine._fallback_mode() == "off"
    for good in ("mock", " MOCK ", "off"):
        with mock.patch.dict(os.environ, {"NEXUS_FALLBACK": good}, clear=True):
            assert engine._fallback_mode() == good.strip().lower()
    for bad in ("yes", "true", "1", "nexus"):
        with mock.patch.dict(os.environ, {"NEXUS_FALLBACK": bad}, clear=True):
            assert engine._fallback_mode() == "invalid"
            assert any("NEXUS_FALLBACK" in p for p in engine._nexus_problems())
            assert "NEXUS_FALLBACK" in engine._missing_nexus_vars()


def test_env_model_id_validation():
    # Control characters and over-long ids must be rejected with a fixable
    # message. (A NUL cannot be put in os.environ at all, so the control-char
    # case goes through the validator directly.)
    for bad in ("m\x1fm", "m\x7fm", "x" * 201):
        try:
            engine._validate_model_id(bad, "NEXUS_MODELS")
            assert False, repr(bad)
        except ValueError as e:
            assert "NEXUS_MODELS" in str(e), (bad, e)
    try:
        engine._validate_model_id("m\x001", "NEXUS_MODELS")
        assert False
    except ValueError as e:
        assert "control character" in str(e), e
    for bad in ("m\x1fm,b,c", "x" * 201 + ",b,c"):
        with mock.patch.dict(os.environ, {"NEXUS_MODELS": bad}, clear=True):
            problems = engine._nexus_problems()
            assert any("NEXUS_MODELS" in p for p in problems), bad


# --------------------------------------------------------------------------
# model names
# --------------------------------------------------------------------------

def test_nexus_defaults_are_real_documented_model_ids():
    # Mock keeps the hash-seeded placeholders (calibration expectations depend
    # on them); nexus defaults must be real, publicly documented Fireworks ids,
    # not placeholders that 404 on the first live call.
    with mock.patch.dict(os.environ, {"ENGINE_MODE": "nexus"}, clear=True):
        cfg = engine.config_status()
    assert cfg["panel_models"] == ["glm-latest", "deepseek-flash-latest", "minimax-latest"]
    assert cfg["escalation_model"] == "kimi-latest"
    assert cfg["panel_models_source"] == "default-nexus"
    assert "glm-latest" in cfg["panel_models"]  # the requested model name
    assert len(set(cfg["panel_models"])) == 3
    assert cfg["escalation_model"] not in cfg["panel_models"]
    assert not any(m.startswith("model-") for m in cfg["panel_models"])


def test_mock_defaults_are_unchanged_placeholders():
    with mock.patch.dict(os.environ, {"ENGINE_MODE": "mock"}, clear=True):
        cfg = engine.config_status()
    assert cfg["panel_models"] == ["model-a", "model-b", "model-c"]
    assert cfg["escalation_model"] == "model-reasoning"
    assert cfg["panel_models_source"] == "default-mock"
    assert cfg["config_problems"] == []


def test_explicit_models_always_win_and_empty_stays_invalid():
    with mock.patch.dict(os.environ, {"ENGINE_MODE": "nexus",
                                      "NEXUS_MODELS": "a,b,c",
                                      "NEXUS_ESCALATION_MODEL": "z"}, clear=True):
        cfg = engine.config_status()
    assert cfg["panel_models"] == ["a", "b", "c"] and cfg["panel_models_source"] == "env"
    # An explicitly empty value is a half-filled .env, never a silent default.
    with mock.patch.dict(os.environ, {"ENGINE_MODE": "nexus", "NEXUS_MODELS": ""}, clear=True):
        cfg = engine.config_status()
    assert cfg["config_problems"] and "NEXUS_MODELS" in cfg["missing_nexus_vars"]
    assert cfg["panel_models_source"] == "env"


def test_glm_latest_requested_name_reaches_the_wire():
    # The requested id must be what the API receives; the routed id is what
    # the ledger records. Never copy the requested name into routed_model.
    srv, port, hits = _stub(body=_ok_body(model="accounts/fireworks/models/glm-5p3"))
    try:
        env = {"ENGINE_HISTORY": _TMP_HISTORY, "ENGINE_MODE": "nexus",
               "NEXUS_BASE_URL": f"http://127.0.0.1:{port}/v1",
               "NEXUS_API_KEY": _SENTINEL, "NEXUS_TIMEOUT_S": "5"}
        with mock.patch.dict(os.environ, env, clear=True):
            r = engine.run_panel("a claim", mode="nexus")
    finally:
        srv.shutdown(); srv.server_close()
    requested = [b["model"] for b in hits["bodies"]]
    # The panel runs on 3 threads, so arrival order is not deterministic;
    # what must hold is the requested SET on the wire and that routed_model
    # is the id the API returned, never a copy of the requested name.
    assert sorted(requested) == ["deepseek-flash-latest", "glm-latest", "minimax-latest"], requested
    assert [p["model"] for p in r["panel"]] == ["glm-latest", "deepseek-flash-latest", "minimax-latest"]
    assert all(p["routed_model"] == "accounts/fireworks/models/glm-5p3" for p in r["panel"])
    assert all(p["routed_model"] != p["model"] for p in r["panel"])
    _assert_no_key(json.dumps(r))
    assert all(h == f"Bearer {_SENTINEL}" for h in hits["auth"])
    assert all(p_ == "/v1/chat/completions" for p_ in hits["paths"])


# --------------------------------------------------------------------------
# mocked HTTP: success
# --------------------------------------------------------------------------

def test_http_success_parses_verdict_usage_and_ledger():
    srv, port, hits = _stub()
    try:
        with mock.patch.dict(os.environ, _env(port), clear=True):
            r = engine.run_panel("a claim", mode="nexus")
    finally:
        srv.shutdown(); srv.server_close()
    assert r["mode"] == "nexus" and hits["n"] == 3
    assert all(p["parse_ok"] and p["verdict"] == "supported" for p in r["panel"])
    assert all(p["tokens_in"] == 11 and p["tokens_out"] == 7 for p in r["panel"])
    assert all(p["attempts"] == 1 and p["routed_model"] == "routed-model" for p in r["panel"])
    assert all(p["cost_usd_est"] == engine.estimate_cost(p["model"], 11, 7) for p in r["panel"])
    assert r["health"] == {"calls": 3, "failed": 0, "ok": 3, "all_failed": False,
                           "any_failed": False, "error_kinds": [], "error_statuses": []}
    assert r["ledger"]["tokens_in"] == 33 and r["ledger"]["tokens_out"] == 21
    rows = engine.ledger_rows(r)
    assert len(rows) == 3 and all(row["cost_is_estimated"] is True for row in rows)
    _assert_no_key(json.dumps(r) + json.dumps(rows))


def test_http_success_without_usage_keeps_nulls_never_zero():
    srv, port, _ = _stub(body=_ok_body(usage=False))
    try:
        with mock.patch.dict(os.environ, _env(port), clear=True):
            r = engine.run_panel("a claim", mode="nexus")
    finally:
        srv.shutdown(); srv.server_close()
    for p in r["panel"]:
        assert p["tokens_in"] is None and p["tokens_out"] is None
        assert p["cost_usd_est"] is None and p["routed_model"] == "routed-model"
    assert r["ledger"]["tokens_in"] is None and r["ledger"]["cost_usd_est"] is None


def test_http_success_with_non_json_body_is_a_protocol_error():
    srv, port, _ = _stub(raw_body=b"<html>gateway error</html>")
    try:
        with mock.patch.dict(os.environ, _env(port), clear=True):
            r = engine.run_panel("a claim", mode="nexus")
    finally:
        srv.shutdown(); srv.server_close()
    for p in r["panel"]:
        assert p["error_kind"] == "protocol" and p["parse_ok"] is False
        assert p["tokens_in"] is None and p["cost_usd_est"] is None
    assert r["health"]["all_failed"] is True


def test_http_oversized_response_is_refused():
    big = json.dumps(_ok_body(content="x" * (engine.MAX_RESPONSE_BYTES + 64))).encode() \
        if False else json.dumps({"model": "r", "choices": [{"message": {
            "content": "x" * (engine.MAX_RESPONSE_BYTES + 64)}}]}).encode()
    srv, port, _ = _stub(raw_body=big)
    try:
        with mock.patch.dict(os.environ, _env(port), clear=True):
            r = engine.run_panel("a claim", mode="nexus")
    finally:
        srv.shutdown(); srv.server_close()
    assert all(p["error_kind"] == "protocol" for p in r["panel"])


# --------------------------------------------------------------------------
# mocked HTTP: 401
# --------------------------------------------------------------------------

def test_http_401_is_terminal_and_never_retried():
    # Retrying a rejected key only burns the attempt budget and the user's
    # quota; 401 must fail fast with an actionable message.
    srv, port, hits = _stub(code=401, body={"error": {"message": "invalid API key"}})
    try:
        with mock.patch.dict(os.environ, _env(port), clear=True):
            r = engine.run_panel("a claim", mode="nexus")
    finally:
        srv.shutdown(); srv.server_close()
    assert hits["n"] == 3, hits["n"]  # one attempt per panel model, no retries
    for p in r["panel"]:
        assert p["error_kind"] == "auth" and p["error_status"] == 401
        assert p["attempts"] == 1 and p["error_retryable"] is False
        assert p["verdict"] == "uncertain" and p["parse_ok"] is False
        assert p["tokens_in"] is None and p["cost_usd_est"] is None
        assert "invalid API key" in p["error_detail"]
    assert r["health"]["all_failed"] is True and r["health"]["error_kinds"] == ["auth"]
    _assert_no_key(json.dumps(r))


def test_http_403_and_404_are_terminal():
    for code, kind in ((403, "auth"), (404, "not_found"), (402, "payment"), (400, "http")):
        srv, port, hits = _stub(code=code, body={"error": {"message": "nope"}})
        try:
            with mock.patch.dict(os.environ, _env(port), clear=True):
                r = engine.run_panel("a claim", mode="nexus")
        finally:
            srv.shutdown(); srv.server_close()
        assert hits["n"] == 3, (code, hits["n"])
        assert all(p["error_kind"] == kind and p["error_status"] == code for p in r["panel"]), code


def test_http_401_body_never_echoes_the_key():
    # A hostile/error body that echoes the token must still be scrubbed.
    srv, port, _ = _stub(code=401, body={"error": {"message": f"bad key {_SENTINEL}"}})
    try:
        with mock.patch.dict(os.environ, _env(port), clear=True):
            r = engine.run_panel("a claim", mode="nexus")
    finally:
        srv.shutdown(); srv.server_close()
    _assert_no_key(json.dumps(r))


# --------------------------------------------------------------------------
# mocked HTTP: 429
# --------------------------------------------------------------------------

def test_http_429_retries_then_surfaces_rate_limited():
    srv, port, hits = _stub(code=429, body={"error": {"message": "rate limit reached"}})
    try:
        with mock.patch.dict(os.environ, _env(port, NEXUS_MAX_ATTEMPTS="3"), clear=True):
            t0 = time.time()
            r = engine.run_panel("a claim", mode="nexus")
            elapsed = time.time() - t0
    finally:
        srv.shutdown(); srv.server_close()
    assert hits["n"] == 9, hits["n"]  # 3 models x 3 attempts
    for p in r["panel"]:
        assert p["error_kind"] == "rate_limited" and p["error_status"] == 429
        assert p["attempts"] == 3 and p["error_retryable"] is True
        assert "rate limit reached" in p["error_detail"]
    assert r["health"]["all_failed"] is True
    assert elapsed < 20, f"backoff too slow: {elapsed:.1f}s"


def test_http_429_honors_retry_after_header():
    # Fireworks: "honor Retry-After; if absent, use exponential backoff".
    srv, port, hits = _stub(code=429, retry_after=0.2)
    try:
        with mock.patch.dict(os.environ, _env(port), clear=True):
            t0 = time.time()
            r = engine.run_panel("a claim", mode="nexus")
            elapsed = time.time() - t0
    finally:
        srv.shutdown(); srv.server_close()
    assert hits["n"] == 9
    assert elapsed < 8, f"Retry-After not honored (took {elapsed:.1f}s)"
    assert all(p["error_retry_after_s"] == 0.2 for p in r["panel"])


def test_http_429_retry_after_is_clamped_not_silently_dropped():
    # Spot answers Retry-After: 60 when capacity is 0. Sleeping that in a UI
    # request freezes the panel, so it is clamped and the clamp is visible.
    srv, port, _ = _stub(code=429, retry_after=60)
    try:
        with mock.patch.dict(os.environ, _env(port, NEXUS_MAX_ATTEMPTS="2"), clear=True):
            t0 = time.time()
            r = engine.run_panel("a claim", mode="nexus")
            elapsed = time.time() - t0
    finally:
        srv.shutdown(); srv.server_close()
    assert elapsed < 2 * engine.MAX_RETRY_AFTER_S + 5, elapsed
    for p in r["panel"]:
        assert p["error_retry_after_s"] == 60
        assert p["error_retry_after_clamped"] is True
        assert "cap" in p["error_detail"], p["error_detail"]


def test_http_429_retry_after_http_date_form():
    from email.utils import format_datetime
    from datetime import datetime, timedelta, timezone
    when = format_datetime(datetime.now(timezone.utc) + timedelta(seconds=1))
    srv, port, hits = _stub(code=429, retry_after=when)
    try:
        with mock.patch.dict(os.environ, _env(port, NEXUS_MAX_ATTEMPTS="2"), clear=True):
            r = engine.run_panel("a claim", mode="nexus")
    finally:
        srv.shutdown(); srv.server_close()
    assert hits["n"] == 6
    for p in r["panel"]:
        assert p["error_retry_after_s"] is not None and p["error_retry_after_s"] >= 0


def test_http_429_then_success_reports_attempts():
    state = {"n": 0}

    class Flaky(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def do_POST(self):
            state["n"] += 1
            self.rfile.read(int(self.headers.get("Content-Length", 0) or 0))
            if state["n"] <= 3:
                payload = json.dumps({"error": {"message": "rate limited"}}).encode()
                self.send_response(429)
                self.send_header("Retry-After", "0.05")
            else:
                payload = json.dumps(_ok_body()).encode()
                self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Flaky)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    try:
        with mock.patch.dict(os.environ, _env(port, NEXUS_MODELS="m1,model-b,model-c"),
                             clear=True):
            r = engine.run_panel("a claim", mode="nexus")
    finally:
        srv.shutdown(); srv.server_close()
    by_model = {p["model"]: p for p in r["panel"]}
    assert by_model["m1"]["parse_ok"] is True and by_model["m1"]["attempts"] == 2
    assert by_model["m1"]["tokens_in"] == 11  # usage from the successful attempt only
    assert r["health"]["failed"] == 0 and r["health"]["any_failed"] is False


def test_http_5xx_retries_and_503_is_retryable():
    for code in (500, 502, 503, 504):
        srv, port, hits = _stub(code=code, body={"error": {"message": "upstream"}})
        try:
            with mock.patch.dict(os.environ, _env(port), clear=True):
                r = engine.run_panel("a claim", mode="nexus")
        finally:
            srv.shutdown(); srv.server_close()
        assert hits["n"] == 9, (code, hits["n"])
        assert all(p["attempts"] == 3 and p["error_retryable"] is True for p in r["panel"]), code
        assert r["health"]["error_statuses"] == [code]


def test_http_max_attempts_one_disables_retry():
    srv, port, hits = _stub(code=429, retry_after=0.01)
    try:
        with mock.patch.dict(os.environ, _env(port, NEXUS_MAX_ATTEMPTS="1"), clear=True):
            r = engine.run_panel("a claim", mode="nexus")
    finally:
        srv.shutdown(); srv.server_close()
    assert hits["n"] == 3 and all(p["attempts"] == 1 for p in r["panel"])


# --------------------------------------------------------------------------
# mocked HTTP: timeout
# --------------------------------------------------------------------------

def test_http_timeout_retries_then_surfaces_timeout_kind():
    # A model that never answers must surface as a timeout error entry, never
    # as an "uncertain" verdict that looks like a model opinion.
    srv, port, hits = _stub(sleep_s=2.5)
    try:
        with mock.patch.dict(os.environ, _env(port, NEXUS_TIMEOUT_S="1",
                                              NEXUS_MAX_ATTEMPTS="2"), clear=True):
            r = engine.run_panel("a claim", mode="nexus")
    finally:
        srv.shutdown(); srv.server_close()
    assert hits["n"] == 6, hits["n"]  # 3 models x 2 attempts
    for p in r["panel"]:
        assert p["error_kind"] == "timeout" and p["error_status"] is None
        assert p["attempts"] == 2 and p["verdict"] == "uncertain" and p["parse_ok"] is False
        assert p["tokens_in"] is None and p["cost_usd_est"] is None
        assert "timed out" in p["error"]
    assert r["health"]["all_failed"] is True and r["health"]["error_kinds"] == ["timeout"]
    _assert_no_key(json.dumps(r))


def test_http_timeout_is_not_counted_as_a_unanimous_uncertain_panel():
    srv, port, _ = _stub(sleep_s=2.0)
    try:
        with mock.patch.dict(os.environ, _env(port, NEXUS_TIMEOUT_S="1",
                                              NEXUS_MAX_ATTEMPTS="1"), clear=True):
            r = engine.run_panel("a claim", mode="nexus")
    finally:
        srv.shutdown(); srv.server_close()
    # agreement 1.0 of three uncertain "votes" is exactly the shape that used
    # to read as a real consensus; health.all_failed is the discriminator.
    assert r["agreement"] == 1.0 and r["counts"]["uncertain"] == 3
    assert r["health"]["all_failed"] is True
    assert r["parsed"] == "0 of 3 parsed"


def test_http_connection_refused_is_a_network_error():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    with mock.patch.dict(os.environ, _env(port, NEXUS_MAX_ATTEMPTS="1"), clear=True):
        r = engine.run_panel("a claim", mode="nexus")
    assert all(p["error_kind"] == "network" for p in r["panel"]), r["panel"]
    assert r["health"]["all_failed"] is True
    _assert_no_key(json.dumps(r))


# --------------------------------------------------------------------------
# graceful mock fallback (explicit, labeled, never silent)
# --------------------------------------------------------------------------

def test_no_fallback_by_default_a_dead_nexus_stays_an_error():
    srv, port, _ = _stub(code=401)
    try:
        with mock.patch.dict(os.environ, _env(port), clear=True):
            r = engine.run_panel("a claim", mode="nexus")
    finally:
        srv.shutdown(); srv.server_close()
    assert "fallback_mode" not in r
    assert all(p["mode"] == "nexus" and "fallback_from" not in p for p in r["panel"])
    assert r["health"]["all_failed"] is True


def test_opt_in_mock_fallback_is_loud_and_keeps_the_original_errors():
    srv, port, _ = _stub(code=401, body={"error": {"message": "invalid API key"}})
    try:
        with mock.patch.dict(os.environ, _env(port, NEXUS_FALLBACK="mock"), clear=True):
            r = engine.run_panel("a claim", mode="nexus")
    finally:
        srv.shutdown(); srv.server_close()
    # requested mode is preserved; the fallback is a separate, loud label
    assert r["mode"] == "nexus" and r["fallback_mode"] == "mock"
    assert r["fallback_reason"] and "auth" in r["fallback_reason"]
    assert len(r["fallback_errors"]) == 3
    for f in r["fallback_errors"]:
        assert f["error_kind"] == "auth" and f["error_status"] == 401
    for p in r["panel"]:
        assert p["mode"] == "mock" and p["fallback_from"] == "nexus"
        assert "MOCK FALLBACK" in p["evidence"]
        assert p["parse_ok"] is True  # a usable mock verdict, labeled as such
    # the substituted run is internally consistent (counts/ledger agree)
    assert sum(r["counts"].values()) == 3
    assert r["ledger"]["calls"] == 3 + (1 if r["escalated"] else 0)
    assert all(row.get("fallback_from") == "nexus" for row in engine.ledger_rows(r))
    assert r["health"]["nexus_failed"] == 3
    _assert_no_key(json.dumps(r))


def test_fallback_history_row_records_the_fallback():
    hist = os.path.join(tempfile.mkdtemp(), "h.jsonl")
    srv, port, _ = _stub(code=401)
    try:
        with mock.patch.dict(os.environ, _env(port, NEXUS_FALLBACK="mock",
                                              ENGINE_HISTORY=hist), clear=True):
            engine.run_panel("fallback history probe", mode="nexus")
            rows = engine.read_history(5)
    finally:
        srv.shutdown(); srv.server_close()
    assert rows, "no history row written"
    assert rows[-1]["mode"] == "nexus" and rows[-1]["fallback_mode"] == "mock"


def test_partial_failure_keeps_live_verdicts_and_labels_only_the_failed_one():
    state = {"m2": 0}

    class Partial(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0) or 0)))
            if body.get("model") == "m2":
                payload = json.dumps({"error": {"message": "rate limited"}}).encode()
                self.send_response(429)
                self.send_header("Retry-After", "0.01")
            else:
                payload = json.dumps(_ok_body(model=f"routed-{body.get('model')}")).encode()
                self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Partial)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    try:
        with mock.patch.dict(os.environ, _env(port, NEXUS_MAX_ATTEMPTS="1"), clear=True):
            r = engine.run_panel("a claim", mode="nexus")
    finally:
        srv.shutdown(); srv.server_close()
    by_model = {p["model"]: p for p in r["panel"]}
    assert by_model["m2"]["error_kind"] == "rate_limited" and by_model["m2"]["parse_ok"] is False
    assert by_model["m1"]["parse_ok"] is True and by_model["m1"]["mode"] == "nexus"
    assert by_model["m3"]["parse_ok"] is True
    # No silent fallback: the two live verdicts stand, the failed one is marked.
    assert "fallback_mode" not in r
    assert r["health"] == {"calls": 3, "failed": 1, "ok": 2, "all_failed": False,
                           "any_failed": True, "error_kinds": ["rate_limited"],
                           "error_statuses": [429]}


# --------------------------------------------------------------------------
# server error UI / HTTP contract
# --------------------------------------------------------------------------

def _free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def _start_server(env_extra):
    import http.client
    port = _free_port()
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("NEXUS_") and k not in ("ENGINE_MODE", "PORT", "ENGINE_HISTORY")}
    env.update({"PORT": str(port), "ENGINE_HISTORY": os.path.join(tempfile.mkdtemp(), "h.jsonl")})
    env.update(env_extra)
    proc = subprocess.Popen([sys.executable, "server.py"], cwd=os.path.join(ROOT, "app"),
                            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def req(method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
        try:
            c.request(method, path, body=body, headers=headers or {})
            r = c.getresponse()
            return r.status, r.read()
        finally:
            c.close()

    for _ in range(60):
        if proc.poll() is not None:
            raise AssertionError("server exited during startup")
        try:
            if req("GET", "/health")[0] == 200:
                return proc, port, req
        except OSError:
            pass
        time.sleep(0.1)
    proc.kill()
    raise AssertionError("server did not become healthy")


def test_server_all_failed_panel_returns_502_with_diagnostics():
    # Regression: an all-failed nexus panel used to return HTTP 200 with three
    # uncertain entries at agreement 1.0, which reads as a real unanimous
    # verdict to any client, ledger export or judge.
    srv, sport, _ = _stub(code=401, body={"error": {"message": "invalid API key"}})
    proc, port, req = _start_server({
        "ENGINE_MODE": "nexus", "NEXUS_BASE_URL": f"http://127.0.0.1:{sport}/v1",
        "NEXUS_API_KEY": _SENTINEL, "NEXUS_MODELS": "m1,m2,m3",
        "NEXUS_ESCALATION_MODEL": "esc", "NEXUS_TIMEOUT_S": "5"})
    try:
        s, b = req("POST", "/api/verdict", json.dumps({"claim": "a claim"}).encode(),
                   {"Content-Type": "application/json"})
        assert s == 502, (s, b)
        d = json.loads(b)
        assert d["health"]["all_failed"] is True
        assert d["error"] and "no live verdict" in d["error"]
        assert len(d["panel"]) == 3 and all(p["error_kind"] == "auth" for p in d["panel"])
        assert all(p["tokens_in"] is None and p["cost_usd_est"] is None for p in d["panel"])
        _assert_no_key(b.decode())
        # the config endpoint still answers and never leaks
        s2, b2 = req("GET", "/api/config")
        assert s2 == 200 and json.loads(b2)["ready_for_nexus"] is True
        _assert_no_key(b2.decode())
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill(); proc.wait(timeout=5)
        srv.shutdown(); srv.server_close()


def test_server_partial_failure_still_returns_200_with_health():
    class Partial(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0) or 0)))
            if body.get("model") == "m2":
                payload = json.dumps({"error": {"message": "rate limited"}}).encode()
                self.send_response(429)
            else:
                payload = json.dumps(_ok_body(model=f"routed-{body.get('model')}")).encode()
                self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Partial)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    sport = srv.server_address[1]
    proc, port, req = _start_server({
        "ENGINE_MODE": "nexus", "NEXUS_BASE_URL": f"http://127.0.0.1:{sport}/v1",
        "NEXUS_API_KEY": _SENTINEL, "NEXUS_MODELS": "m1,m2,m3",
        "NEXUS_ESCALATION_MODEL": "esc", "NEXUS_TIMEOUT_S": "5",
        "NEXUS_MAX_ATTEMPTS": "1"})
    try:
        s, b = req("POST", "/api/verdict", json.dumps({"claim": "a claim"}).encode(),
                   {"Content-Type": "application/json"})
        assert s == 200, (s, b)
        d = json.loads(b)
        assert d["health"]["failed"] == 1 and d["health"]["all_failed"] is False
        assert d["health"]["error_kinds"] == ["rate_limited"]
        _assert_no_key(b.decode())
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill(); proc.wait(timeout=5)
        srv.shutdown(); srv.server_close()


def test_ui_never_labels_a_fallback_or_a_failed_call_as_live_or_a_vote():
    # Proven in the browser (17 Dec): the fallback page still carried the
    # "NEXUS verdict: live call" banner, failed cards were tagged
    # "dissenting", and the ledger head read plain "nexus".
    with open(os.path.join(ROOT, "app", "server.py"), encoding="utf-8") as f:
        page = f.read()
    # fallback run gets its own banner, checked before the mode banners
    assert "d.fallback_mode==='mock'\n   ?`<div class=dissent" in page
    assert "MOCK FALLBACK verdict:" in page
    assert "d.fallback_mode==='mock'?' · MOCK FALLBACK (not live)':''" in page
    # a failed card is never "dissenting"
    assert "${dissent&&!failed?'<span class=uncertain>dissenting</span>':''}" in page
    # the dissent line counts real votes only
    assert "const realDissent=(d.dissent||[]).filter(p=>!isFailed(p));" in page
    assert "an error is not a vote" in page
    assert "failed call${failedCount>1?'s':''} excluded" in page


def test_error_ui_assets_are_present_in_the_page():
    # The failure UI must be shipped in the page, not just in the API: a
    # failed card has to be visually distinct from a verdict.
    with open(os.path.join(ROOT, "app", "server.py"), encoding="utf-8") as f:
        page = f.read()
    for needle in ("call-error", "errline", "errtable", "runBanner", "KIND_LABEL",
                   "KIND_FIX", "MOCK FALLBACK", "call failed",
                   "No live verdict", "role=alert", "mock fallback (not live)"):
        assert needle in page, needle
    # a failed card must not render the verdict pill as a verdict
    assert "failed?'call failed':esc(p.verdict)" in page


def test_smoke_refuses_mock_fallback():
    # A fallback run cannot prove live wiring; the smoke must refuse rather
    # than exit 0/"OK" on an all-mock panel.
    appdir = os.path.join(ROOT, "app")
    env = {k: v for k, v in os.environ.items() if not k.startswith("NEXUS_")}
    env.update({"ENGINE_MODE": "nexus", "NEXUS_BASE_URL": "https://example.invalid/v1",
                "NEXUS_API_KEY": _SENTINEL, "NEXUS_MODELS": "m1,m2,m3",
                "NEXUS_ESCALATION_MODEL": "esc", "NEXUS_FALLBACK": "mock",
                "ENGINE_HISTORY": os.path.join(tempfile.mkdtemp(), "h.jsonl")})
    p = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "nexus_smoke.py"), "a claim"],
                       cwd=appdir, env=env, capture_output=True, text=True, timeout=30)
    assert p.returncode == 2, (p.returncode, p.stdout, p.stderr)
    assert "NEXUS_FALLBACK" in p.stderr
    assert "Traceback" not in p.stderr and "Traceback" not in p.stdout
    _assert_no_key(p.stdout + p.stderr)


def test_rehearsal_and_calibration_refuse_mock_fallback():
    _spec = importlib.util.spec_from_file_location(
        "rehearsal", os.path.join(ROOT, "scripts", "rehearsal.py"))
    rehearsal = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(rehearsal)
    _cspec = importlib.util.spec_from_file_location(
        "calibration", os.path.join(ROOT, "scripts", "calibration.py"))
    calibration = importlib.util.module_from_spec(_cspec); _cspec.loader.exec_module(calibration)
    srv, sport, _ = _stub(code=401)
    proc, port, req = _start_server({
        "ENGINE_MODE": "nexus", "NEXUS_BASE_URL": f"http://127.0.0.1:{sport}/v1",
        "NEXUS_API_KEY": _SENTINEL, "NEXUS_MODELS": "m1,m2,m3",
        "NEXUS_ESCALATION_MODEL": "esc", "NEXUS_TIMEOUT_S": "5",
        "NEXUS_FALLBACK": "mock"})
    base = f"http://127.0.0.1:{port}"
    import contextlib
    try:
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            rc = rehearsal.main(["--base-url", base])
        assert rc == 2, (rc, err.getvalue())
        assert "NEXUS_FALLBACK=mock" in err.getvalue()
        err2 = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err2):
            rc2 = calibration.main(["--base-url", base])
        assert rc2 == 2, (rc2, err2.getvalue())
        assert "NEXUS_FALLBACK=mock" in err2.getvalue()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill(); proc.wait(timeout=5)
        srv.shutdown(); srv.server_close()


def test_harness_budget_covers_the_engine_retry_policy():
    # The per-claim budget must be derived from the engine's real worst case
    # (2 phases x (max_attempts x max_timeout + (max_attempts-1) x max_retry_after)).
    _spec = importlib.util.spec_from_file_location(
        "rehearsal", os.path.join(ROOT, "scripts", "rehearsal.py"))
    rehearsal = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(rehearsal)
    worst = 2 * (5 * 120 + 4 * engine.MAX_RETRY_AFTER_S)
    assert rehearsal.NEXUS_REQUEST_TIMEOUT_S >= worst, (rehearsal.NEXUS_REQUEST_TIMEOUT_S, worst)
    assert rehearsal._REQUEST_TIMEOUT_S == rehearsal.NEXUS_REQUEST_TIMEOUT_S


if __name__ == "__main__":
    failures = []
    for name, fn in sorted(globals().items()):
        if not name.startswith("test_") or not callable(fn):
            continue
        t0 = time.time()
        try:
            fn()
            print(f"PASS {name} ({time.time() - t0:.2f}s)", flush=True)
        except Exception as e:
            import traceback
            failures.append(name)
            print(f"FAIL {name}: {type(e).__name__}: {e}", flush=True)
            traceback.print_exc()
    if failures:
        print(f"\n{len(failures)} FAILED: {', '.join(failures)}")
        raise SystemExit(1)
    print("ALL NEXUS-WIRING TESTS PASS")
