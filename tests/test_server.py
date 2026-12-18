"""HTTP-level hostile-input regression tests for app/server.py.

Run standalone:  python3 tests/test_server.py
Also collectable by pytest (single test function spins up a real server
on an ephemeral localhost port; no external network).
"""
import http.client, json, os, socket, subprocess, sys, tempfile, threading, time

APP_DIR = os.path.join(os.path.dirname(__file__), "..", "app")

def _free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p

def test_server_http():
    port = _free_port()
    hist = os.path.join(tempfile.mkdtemp(), "history.jsonl")
    env = dict(os.environ, PORT=str(port), ENGINE_MODE="mock", ENGINE_HISTORY=hist,
               NEXUS_API_KEY="fake-secret-for-leak-test")
    env.pop("NEXUS_BASE_URL", None)
    proc = subprocess.Popen([sys.executable, "server.py"], cwd=APP_DIR, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    def req(method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            c.request(method, path, body=body, headers=headers or {})
            r = c.getresponse(); b = r.read()
            return r.status, {k.lower(): v for k, v in r.getheaders()}, b
        finally:
            c.close()
    j = lambda obj: json.dumps(obj).encode()
    try:
        for _ in range(50):
            if proc.poll() is not None:
                raise AssertionError("server exited during startup")
            try:
                if req("GET", "/health")[0] == 200:
                    break
            except OSError:
                pass
            time.sleep(0.1)
        else:
            raise AssertionError("server did not become healthy")

        # Page shell: no mode claimed before JS resolves /api/config (a static
        # MOCK badge flashed on a Nexus-mode server until the fetch landed);
        # the JS config mapping still labels mock once the mode is known.
        s, h, b = req("GET", "/")
        page = b.decode()
        assert s == 200 and "maxlength=4000" in page, page[:200]
        assert 'id=mode>MODE · LOADING<' in page and "MOCK · OFFLINE DEMO" in page
        assert "checking mode" not in page
        assert "<noscript>" in page
        assert "MOCK verdict" in page  # per-result mock banner in JS template
        # Audit regression (17 Dec): a broken JS string escape inside PAGE
        # (a Python `\\'` emitted as `\'` into a JS single-quoted string)
        # killed the whole page script while every substring assertion still
        # passed. Parse the extracted script so that can never recur.
        script = page.split("<script>", 1)[1].split("</script>", 1)[0]
        try:
            import shutil
            node = shutil.which("node") or shutil.which("nodejs")
        except Exception:
            node = None
        if node:
            chk = subprocess.run(
                [node, "--input-type=module", "-e",
                 "let s='';process.stdin.on('data',d=>s+=d).on('end',()=>{"
                 "new Function(s);console.log('JS_OK')})"],
                input=script, capture_output=True, text=True, timeout=20)
            assert chk.returncode == 0 and "JS_OK" in chk.stdout, \
                f"page JavaScript does not parse: {chk.stderr[:400]}"
        else:
            # node-free fallback: no backslash-quote escape, and the template
            # literals must be balanced.
            import re as _re
            assert not _re.search(r"(?<!\\)\\'|(?<!\\)\\\"", script), \
                "invalid backslash-quote escape in page JavaScript"
            assert script.count("`") % 2 == 0, "unbalanced template literal in page JS"
        # Audit fix: the result card must say what the verdict number is and
        # must not badge a model that AGREES with the verdict of record as a
        # dissenter (dissent is computed from dissent_from_final).
        assert "mean of the majority-side panel confidences" in page
        assert "adjudicator confidence" in page
        assert "Panel minority preserved" in page  # kept: scripted drives wait on it
        assert "Verdict of record overrules the panel majority" in page
        assert "No panel majority (1-1-1 tie)" in page
        assert "dissent_from_final" in page
        assert "nothing is routed" in page  # mock Routed-column disclosure
        assert "never averaged" not in page
        assert 'rel=icon href="data:,"' in page  # no favicon 404 in judge devtools
        assert h.get("x-content-type-options") == "nosniff"

        # Config endpoint (incl. query string): no secret value, ever
        s, h, b = req("GET", "/api/config?x=1")
        assert s == 200, (s, b)
        assert b"fake-secret-for-leak-test" not in b
        assert json.loads(b)["mode"] == "mock"
        assert req("GET", "/health?x=1")[0] == 200

        # Valid verdicts (incl. unicode/emoji claim, charset param)
        claim = "Klaim \U0001F600: nasi goreng berasal dari Indonesia"
        s, h, b = req("POST", "/api/verdict",
                      json.dumps({"claim": claim}, ensure_ascii=False).encode(),
                      {"Content-Type": "application/json; charset=utf-8"})
        assert s == 200, (s, b)
        d = json.loads(b)
        assert d["mode"] == "mock" and d["claim"] == claim and len(d["panel"]) == 3

        # Wrong / missing Content-Type
        assert req("POST", "/api/verdict", j({"claim": "x"}), {"Content-Type": "text/plain"})[0] == 415
        assert req("POST", "/api/verdict", j({"claim": "x"}), {})[0] == 415

        # Malformed / non-object / hostile bodies
        s, h, b = req("POST", "/api/verdict", b"{nope", {"Content-Type": "application/json"})
        assert s == 400 and b"malformed JSON" in b, (s, b)
        s, h, b = req("POST", "/api/verdict", b"[1,2]", {"Content-Type": "application/json"})
        assert s == 400 and b"must be an object" in b, (s, b)
        s, h, b = req("POST", "/api/verdict", b'{"claim":123}', {"Content-Type": "application/json"})
        assert s == 400 and b"claim must be a string" in b, (s, b)
        s, h, b = req("POST", "/api/verdict", b'{"claim":"bad \\ud800x"}', {"Content-Type": "application/json"})
        assert s == 400 and b"invalid Unicode" in b, (s, b)
        s, h, b = req("POST", "/api/verdict", j({"claim": "a\x00b"}), {"Content-Type": "application/json"})
        assert s == 400 and b"control character" in b, (s, b)
        s, h, b = req("POST", "/api/verdict", b"", {"Content-Type": "application/json"})
        assert s == 400 and b"claim must be 1..4000" in b, (s, b)

        # Oversized / invalid Content-Length must be rejected without reading a body
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.putrequest("POST", "/api/verdict"); c.putheader("Content-Type", "application/json")
        c.putheader("Content-Length", "70000"); c.endheaders()
        r = c.getresponse(); assert r.status == 413, r.status; r.read(); c.close()
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.putrequest("POST", "/api/verdict"); c.putheader("Content-Type", "application/json")
        c.putheader("Content-Length", "abc"); c.endheaders()
        r = c.getresponse(); assert r.status == 400, r.status; r.read(); c.close()

        # Negative Content-Length used to hang the handler thread (regression)
        sk = socket.create_connection(("127.0.0.1", port), timeout=5); sk.settimeout(5)
        sk.sendall(b"POST /api/verdict HTTP/1.0\r\nHost: x\r\nContent-Type: application/json\r\n"
                   b"Content-Length: -1\r\n\r\n")
        data = sk.recv(4096); sk.close()
        assert data.startswith(b"HTTP/") and b" 400 " in data.split(b"\r\n")[0], data[:120]

        # Methods / routes
        assert req("PUT", "/api/verdict", j({"claim": "x"}), {"Content-Type": "application/json"})[0] == 404
        assert req("GET", "/nope")[0] == 404

        # Concurrent verdicts: correct per-request results, intact history lines
        results = {}
        def work(n):
            s, h, b = req("POST", "/api/verdict", j({"claim": f"concurrent claim {n}"}),
                          {"Content-Type": "application/json"})
            results[n] = (s, json.loads(b)["claim"] if s == 200 else b)
        threads = [threading.Thread(target=work, args=(i,)) for i in range(6)]
        for t in threads: t.start()
        for t in threads: t.join()
        assert all(results[i] == (200, f"concurrent claim {i}") for i in range(6)), results
        s, h, b = req("GET", "/api/history")
        assert s == 200 and len(json.loads(b)["runs"]) >= 6
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill(); proc.wait(timeout=5)

if __name__ == "__main__":
    test_server_http()
    print("ALL SERVER TESTS PASS")
