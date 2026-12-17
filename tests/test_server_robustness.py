"""HTTP-level robustness + honesty regressions for app/server.py.

Run standalone:  python3 tests/test_server_robustness.py
Also collectable by pytest. One real server per test on an ephemeral
localhost port; no external network, no real key.
"""
import http.client, json, os, socket, subprocess, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.join(os.path.dirname(__file__), "..")
APP_DIR = os.path.join(ROOT, "app")


def _free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def _start(env_extra=None, port=None):
    port = port or _free_port()
    env = dict(os.environ, PORT=str(port), ENGINE_MODE="mock",
               ENGINE_HISTORY=os.path.join(tempfile.mkdtemp(), "history.jsonl"))
    for k in ("NEXUS_BASE_URL", "NEXUS_API_KEY", "NEXUS_MODELS",
              "NEXUS_ESCALATION_MODEL", "ENGINE_ALLOWED_HOSTS"):
        env.pop(k, None)
    env.update(env_extra or {})
    proc = subprocess.Popen([sys.executable, "server.py"], cwd=APP_DIR, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(50):
        if proc.poll() is not None:
            raise AssertionError("server exited during startup")
        try:
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
            c.request("GET", "/health"); r = c.getresponse(); r.read(); c.close()
            return proc, port
        except OSError:
            time.sleep(0.1)
    proc.kill()
    raise AssertionError("server did not become healthy")


def _stop(proc):
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill(); proc.wait(timeout=5)


def _raw(port, raw_bytes, timeout=15):
    s = socket.create_connection(("127.0.0.1", port), timeout=timeout)
    s.settimeout(timeout)
    try:
        s.sendall(raw_bytes)
        return s.recv(4096)
    finally:
        s.close()


def _req(port, method, path, body=None, headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse()
        return r.status, r.read()
    finally:
        c.close()


def test_slow_clients_cannot_starve_the_panel():
    # Regression: the panel slot was taken before the request body was read,
    # so 8 connections that declared a body and never sent it made every
    # legitimate verdict answer 503 "panel busy".
    proc, port = _start()
    socks = []
    try:
        for _ in range(8):
            s = socket.create_connection(("127.0.0.1", port), timeout=15)
            s.sendall(b"POST /api/verdict HTTP/1.0\r\nHost: 127.0.0.1\r\n"
                      b"Content-Type: application/json\r\nContent-Length: 100\r\n\r\n")
            socks.append(s)
        time.sleep(0.5)
        s, b = _req(port, "POST", "/api/verdict", json.dumps({"claim": "legit claim"}),
                    {"Content-Type": "application/json"})
        assert s == 200, (s, b)
        assert json.loads(b)["claim"] == "legit claim"
        # A client that declares a body and sends too little is answered
        # (408 after the request timeout), not left hanging.
        slow = socket.create_connection(("127.0.0.1", port), timeout=20)
        slow.sendall(b"POST /api/verdict HTTP/1.0\r\nHost: 127.0.0.1\r\n"
                     b"Content-Type: application/json\r\nContent-Length: 20\r\n\r\n{\"claim\":")
        slow.settimeout(20)
        t0 = time.time()
        head = slow.recv(64).split(b"\r\n")[0]
        slow.close()
        assert b" 408 " in head, head
        assert 5 <= time.time() - t0 < 19, time.time() - t0
    finally:
        for s in socks:
            s.close()
        _stop(proc)


def test_host_header_gate_blocks_dns_rebinding():
    # The server is loopback-only and unauthenticated: a page on another
    # origin can point its own hostname at 127.0.0.1 and reach /api/verdict
    # (and read the answer) through the browser unless Host is checked.
    proc, port = _start()
    try:
        for host in ("evil.example.com", "localhost.evil.example", "127.0.0.1.evil.example",
                     "127.0.0.1@evil.example", "192.168.1.5"):
            for method, path, body in (("GET", "/api/config", None),
                                       ("GET", "/api/history", None),
                                       ("POST", "/api/verdict",
                                        json.dumps({"claim": "rebound"}))):
                s, b = _req(port, method, path, body,
                            {"Host": host, "Content-Type": "application/json"})
                assert s == 403, (host, method, path, s, b)
        for host in (f"127.0.0.1:{port}", f"localhost:{port}", "LOCALHOST", f"[::1]:{port}"):
            s, b = _req(port, "GET", "/api/config", None, {"Host": host})
            assert s == 200, (host, s, b)
        # An HTTP/1.0 client without Host is still served.
        head = _raw(port, b"GET /api/config HTTP/1.0\r\n\r\n")
        assert b" 200 " in head.split(b"\r\n")[0], head[:80]
    finally:
        _stop(proc)


def test_host_allowlist_override():
    proc, port = _start({"ENGINE_ALLOWED_HOSTS": "tunnel.example, other.example"})
    try:
        assert _req(port, "GET", "/api/config", None, {"Host": "tunnel.example"})[0] == 200
        assert _req(port, "GET", "/api/config", None, {"Host": "evil.example"})[0] == 403
    finally:
        _stop(proc)


def test_truncated_body_is_rejected_not_hung():
    proc, port = _start()
    try:
        # Declared 100 bytes, connection closed after 10: must not run a panel.
        s = socket.create_connection(("127.0.0.1", port), timeout=10)
        s.sendall(b"POST /api/verdict HTTP/1.0\r\nHost: 127.0.0.1\r\n"
                  b"Content-Type: application/json\r\nContent-Length: 100\r\n\r\n{\"claim\":\"x")
        s.shutdown(socket.SHUT_WR)
        data = s.recv(4096); s.close()
        assert b" 400 " in data.split(b"\r\n")[0], data[:120]
    finally:
        _stop(proc)


def test_deep_link_prefills_without_auto_running():
    # A crafted ?claim= link used to convene the panel on page load: that
    # spends Nexus calls and renders an attacker-chosen claim as a verdict.
    proc, port = _start()
    try:
        s, page = _req(port, "GET", "/?claim=auto")
        assert s == 200
        assert "if(deep){claimEl.value=deep;syncCount();}" in page.decode()
        assert "run();}" not in page.decode().split("const deep=")[-1]
        hist = _req(port, "GET", "/api/history")[1]
        assert json.loads(hist)["runs"] == [], "deep link convened a panel"
    finally:
        _stop(proc)


def _rejecting_nexus():
    class Stub(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", 0) or 0))
            b = b'{"error":"unauthorized"}'
            self.send_response(401)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_page_labels_a_degraded_nexus_verdict():
    # Regression: every model call failing (e.g. an expired key) returns
    # HTTP 200 with three uncertain/0% entries, which the page rendered as
    # "NEXUS verdict: live call", "Agreement 100%", "No dissent — the panel
    # spoke with one voice".
    stub = _rejecting_nexus()
    proc, port = _start({
        "ENGINE_MODE": "nexus",
        "NEXUS_BASE_URL": f"http://127.0.0.1:{stub.server_address[1]}/v1",
        "NEXUS_API_KEY": "dummy-not-a-real-key", "NEXUS_MODELS": "m1,m2,m3",
        "NEXUS_ESCALATION_MODEL": "esc", "NEXUS_TIMEOUT_S": "5"})
    try:
        s, b = _req(port, "POST", "/api/verdict", json.dumps({"claim": "a claim"}),
                    {"Content-Type": "application/json"})
        assert s == 200 and json.loads(b)["mode"] == "nexus"
        page = _req(port, "GET", "/")[1].decode()
        # The template ships the degraded branch...
        for needle in ("Degraded verdict — ${failed.length} of ${entries.length} model calls failed",
                       "Agreement <b>— (calls failed)</b>",
                       "No usable dissent — the failed calls left nothing to compare.",
                       "NEXUS call attempted — degraded, see above"):
            assert needle in page, needle
        # ...and the old unconditional claims are gone from the result path.
        result_js = page.split("async function run(){", 1)[1]
        assert "NEXUS verdict: live call — evidence is model-provided, not retrieved.</b></div>`:''" not in result_js
        assert "<b>NEXUS verdict:</b> live call" not in result_js
        assert "Agreement <b>${pct(d.agreement)}</b> ·" not in result_js
    finally:
        _stop(proc)
        stub.shutdown(); stub.server_close()


if __name__ == "__main__":
    test_slow_clients_cannot_starve_the_panel()
    test_host_header_gate_blocks_dns_rebinding()
    test_host_allowlist_override()
    test_truncated_body_is_rejected_not_hung()
    test_deep_link_prefills_without_auto_running()
    test_page_labels_a_degraded_nexus_verdict()
    print("ALL SERVER ROBUSTNESS TESTS PASS")
