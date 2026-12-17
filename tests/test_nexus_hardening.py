"""Nexus client hardening regressions for app/engine.py.

Run standalone:  python3 tests/test_nexus_hardening.py
Also collectable by pytest. Every upstream is a localhost stub; no real
key, no external network, and the sentinel key value must never appear in
a result, a history row or a ledger row.
"""
import json, os, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "app"))
os.environ["ENGINE_HISTORY"] = os.path.join(tempfile.mkdtemp(prefix="nexus-hardening-"), "history.jsonl")
import engine

_SENTINEL = "sentinel-key-must-never-leak"
_OK_CONTENT = json.dumps({"verdict": "supported", "confidence": 0.8,
                          "evidence": "ok", "source_hint": "x"})


def _serve(handler):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def _env(port, **over):
    env = {"ENGINE_HISTORY": os.environ["ENGINE_HISTORY"], "ENGINE_MODE": "nexus",
           "NEXUS_BASE_URL": f"http://127.0.0.1:{port}/v1",
           "NEXUS_API_KEY": _SENTINEL, "NEXUS_TIMEOUT_S": "5",
           "NEXUS_MODELS": "m1,m2,m3", "NEXUS_ESCALATION_MODEL": "esc"}
    env.update(over)
    return env


def test_cross_host_redirect_never_carries_the_key():
    # A 30x from the configured endpoint to another host: the bearer key must
    # not follow it, and the call must surface as a failed entry.
    seen = {}

    class Sink(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def _record(self):
            seen["auth"] = self.headers.get("Authorization")
            b = b'{"choices":[{"message":{"content":"{}"}}]}'
            self.send_response(200)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        do_GET = do_POST = _record

    class Redirector(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", 0) or 0))
            self.send_response(302)
            self.send_header("Location", f"http://localhost:{sink.server_address[1]}/v1/chat/completions")
            self.send_header("Content-Length", "0")
            self.end_headers()

    sink = _serve(Sink)
    redir = _serve(Redirector)
    try:
        with mock.patch.dict(os.environ, _env(redir.server_address[1]), clear=True):
            r = engine._call("m1", "a claim", "nexus")
    finally:
        redir.shutdown(); redir.server_close()
        sink.shutdown(); sink.server_close()
    assert seen == {}, f"the redirect target received a request: {seen}"
    assert r["parse_ok"] is False and "error" in r
    assert "cross-host redirect" in r["error"]
    assert r["tokens_in"] is None and r["cost_usd_est"] is None
    assert _SENTINEL not in json.dumps(r)


def test_same_host_method_preserving_redirect_is_followed():
    # The guard must not break a legitimate same-host 307/308 (e.g. a path
    # rewrite in front of the endpoint): the identical POST is re-sent.
    # A same-host 301/302/303, which urllib would replay as a bodyless GET,
    # is refused instead.
    seen = {}
    status = {"code": 307}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", 0) or 0))
            if self.path == "/v1/chat/completions":
                seen["ok_path"] = self.path
                seen["ok_auth"] = self.headers.get("Authorization")
                seen["ok_body"] = json.loads(body)
                b = json.dumps({"model": "routed-m1",
                                "choices": [{"message": {"content": _OK_CONTENT}}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
                return
            seen["redirected_from"] = self.path
            self.send_response(status["code"])
            self.send_header("Location", "/v1/chat/completions")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self):
            seen["get"] = self.path
            self.send_response(405)
            self.send_header("Content-Length", "0")
            self.end_headers()

    srv = _serve(Handler)
    try:
        # The endpoint path is configured with a stale segment so the
        # redirect must happen for the call to succeed at all.
        env = _env(srv.server_address[1],
                   NEXUS_BASE_URL=f"http://127.0.0.1:{srv.server_address[1]}/v1/old")
        with mock.patch.dict(os.environ, env, clear=True):
            r = engine._nexus_call("m1", "a claim")
            assert seen.get("redirected_from") == "/v1/old/chat/completions", seen
            assert seen.get("ok_path") == "/v1/chat/completions", seen
            assert seen["ok_auth"] == f"Bearer {_SENTINEL}"
            assert seen["ok_body"]["model"] == "m1" and "messages" in seen["ok_body"]
            assert r["parse_ok"] is True and r["verdict"] == "supported"
            for code in (301, 302, 303):
                status["code"] = code
                seen.clear()
                r = engine._call("m1", "a claim", "nexus")
                assert seen.get("redirected_from") == "/v1/old/chat/completions", seen
                assert "get" not in seen, f"HTTP {code} was replayed as GET: {seen}"
                assert r["parse_ok"] is False and "bodyless GET" in r["error"], r
    finally:
        srv.shutdown(); srv.server_close()


def test_oversized_response_body_is_refused():
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", 0) or 0))
            body = b'{"choices":[{"message":{"content":"' + b"x" * (engine.MAX_RESPONSE_BYTES + 4096) + b'"}}]}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    srv = _serve(Handler)
    try:
        with mock.patch.dict(os.environ, _env(srv.server_address[1]), clear=True):
            t0 = time.time()
            r = engine._call("m1", "a claim", "nexus")
            elapsed = time.time() - t0
    finally:
        srv.shutdown(); srv.server_close()
    assert r["parse_ok"] is False and "error" in r
    assert "exceeded" in r["error"] and "bytes" in r["error"], r["error"]
    assert elapsed < 5, elapsed


def test_slow_body_drip_is_bounded_by_the_attempt_budget():
    # One byte every 0.4s never trips the 1s socket timeout, but the body
    # deadline must end the attempt at about the budget instead of the drip.
    stop = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", 0) or 0))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", "200")
            self.end_headers()
            try:
                for _ in range(500):
                    if stop.is_set():
                        return
                    self.wfile.write(b"x")
                    self.wfile.flush()
                    time.sleep(0.4)
            except (BrokenPipeError, ConnectionResetError):
                pass

    srv = _serve(Handler)
    try:
        with mock.patch.dict(os.environ, _env(srv.server_address[1], NEXUS_TIMEOUT_S="1"), clear=True):
            t0 = time.time()
            r = engine._call("m1", "a claim", "nexus")
            elapsed = time.time() - t0
    finally:
        stop.set()
        srv.shutdown(); srv.server_close()
    assert r["parse_ok"] is False and "error" in r
    assert "time budget" in r["error"], r["error"]
    assert elapsed < 4, f"drip pinned the worker for {elapsed:.1f}s"


def test_key_echoed_by_upstream_is_redacted_everywhere():
    # An upstream that quotes the key back in an error reason must not get
    # it stored in the result, the ledger or history.jsonl.
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", 0) or 0))
            b = b'{"error":"bad key"}'
            self.send_response(401, f"invalid key {_SENTINEL}")
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

    srv = _serve(Handler)
    hist = os.path.join(tempfile.mkdtemp(), "h.jsonl")
    try:
        with mock.patch.dict(os.environ, _env(srv.server_address[1], ENGINE_HISTORY=hist), clear=True):
            r = engine.run_panel("a claim", mode="nexus")
    finally:
        srv.shutdown(); srv.server_close()
    blob = json.dumps(r) + json.dumps(engine.ledger_rows(r)) + open(hist).read()
    assert _SENTINEL not in blob, "key leaked into result/ledger/history"
    assert all(p["parse_ok"] is False for p in r["panel"])
    assert "[redacted]" in r["panel"][0]["error"]


def test_environment_proxy_is_not_used_for_nexus_calls():
    # A proxy in the environment must never be handed the bearer key.
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", 0) or 0))
            b = json.dumps({"model": "routed-m1",
                            "choices": [{"message": {"content": _OK_CONTENT}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

    srv = _serve(Handler)
    try:
        env = _env(srv.server_address[1], http_proxy="http://127.0.0.1:9",
                   HTTP_PROXY="http://127.0.0.1:9", https_proxy="http://127.0.0.1:9")
        with mock.patch.dict(os.environ, env, clear=True):
            r = engine._nexus_call("m1", "a claim")
    finally:
        srv.shutdown(); srv.server_close()
    assert r["parse_ok"] is True and r["routed_model"] == "routed-m1", r


def test_salvage_scan_is_bounded_but_keeps_realistic_replies():
    # Brace soup from a broken/hostile upstream used to cost seconds of CPU
    # per call (one raw_decode per '{'); it must now be capped.
    soup = '{"a":1,' * 200_000
    t0 = time.time()
    r = engine.parse_verdict(soup)
    elapsed = time.time() - t0
    assert r["parse_ok"] is False and r["verdict"] == "uncertain"
    assert elapsed < 0.5, f"salvage scan took {elapsed:.2f}s"
    # A realistic noisy reply (prose + fenced JSON after a few stray braces)
    # still parses.
    noisy = "Sure! " + "{ stray " * 300 + '```json\n{"verdict":"refuted","confidence":0.9,"evidence":"e"}\n```'
    assert engine.parse_verdict(noisy)["verdict"] == "refuted"
    # And a verdict at the very end of a long reply is still found.
    tail = "thinking " * 20_000 + '{"verdict":"supported","confidence":0.7,"evidence":"e"}'
    assert engine.parse_verdict(tail)["verdict"] == "supported"
    assert engine.parse_verdict('{"verdict":"supported","confidence":0.7,"evidence":"e"}')["verdict"] == "supported"


if __name__ == "__main__":
    test_cross_host_redirect_never_carries_the_key()
    test_same_host_method_preserving_redirect_is_followed()
    test_oversized_response_body_is_refused()
    test_slow_body_drip_is_bounded_by_the_attempt_budget()
    test_key_echoed_by_upstream_is_redacted_everywhere()
    test_environment_proxy_is_not_used_for_nexus_calls()
    test_salvage_scan_is_bounded_but_keeps_realistic_replies()
    print("ALL NEXUS HARDENING TESTS PASS")
