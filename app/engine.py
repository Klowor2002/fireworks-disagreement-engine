"""Disagreement Engine core.

Three independent open-weight models verdict a claim via Fireworks Nexus
(OpenAI-compatible endpoint). If they split, a deeper reasoning model
adjudicates. The dissent is preserved, never averaged away, and every call
lands in a cost/latency ledger.

Modes:
  mock   - deterministic offline verdicts (demo/dev, no key, no spend)
  nexus  - real calls; requires NEXUS_API_KEY + NEXUS_BASE_URL + model ids
           in env (see .env.example). Verify exact Nexus surface at kickoff
           (14 Dec) before trusting model ids / pricing.
"""
import concurrent.futures, hashlib, ipaddress, json, math, os, re, threading, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone

VERDICTS = ("supported", "refuted", "uncertain")

# USD per 1M tokens (input, output) — PLACEHOLDER estimates for the ledger UI.
# Replace with Nexus dashboard pricing at kickoff; ledger marks cost estimated.
PRICES = {"default": (0.20, 0.80)}

# Defensive bounds for one Nexus call (a verdict reply is a few hundred bytes).
MAX_RESPONSE_BYTES = 1_048_576  # most upstream body we will buffer
MAX_PARSE_CHARS = 200_000       # most model text the JSON salvage scan will walk
MAX_PARSE_CANDIDATES = 1000     # most '{' offsets the salvage scan will try

_HISTORY_LOCK = threading.Lock()

def _models():
    raw = os.environ.get("NEXUS_MODELS", "model-a,model-b,model-c")
    return [m.strip() for m in raw.split(",") if m.strip()]

def _escalation_model():
    return os.environ.get("NEXUS_ESCALATION_MODEL", "model-reasoning").strip()

def _timeout_s():
    raw = os.environ.get("NEXUS_TIMEOUT_S", "60")
    try:
        v = float(raw)
    except Exception:
        raise ValueError("NEXUS_TIMEOUT_S must be a number between 1 and 120")
    if not math.isfinite(v) or not 1 <= v <= 120:
        raise ValueError("NEXUS_TIMEOUT_S must be a number between 1 and 120")
    return v

def _shared_problems():
    problems = []
    models = _models()
    if len(models) != 3 or len(set(models)) != 3:
        got = ", ".join(models) if models else "none"
        problems.append(
            f"NEXUS_MODELS must list exactly 3 distinct model ids (got {len(models)}: {got})")
    if not _escalation_model():
        problems.append("set NEXUS_ESCALATION_MODEL to a non-empty model id")
    return problems

def _is_loopback_host(host):
    # No name resolution here: only the literal loopback names count, so a
    # hostname that merely looks local can never qualify.
    host = (host or "").strip().lower()
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False

def _base_url_problem():
    base = os.environ.get("NEXUS_BASE_URL", "").strip()
    if not base:
        return "set NEXUS_BASE_URL"
    try:
        u = urllib.parse.urlparse(base)
        host = u.hostname
    except ValueError:
        # urlparse raises on e.g. an unterminated IPv6 literal; a bad URL is
        # a config problem to report, never an exception out of /health.
        return "NEXUS_BASE_URL is not a valid URL"
    if u.scheme not in ("http", "https") or not u.netloc:
        return "NEXUS_BASE_URL must be an http(s) URL"
    if u.scheme == "http" and not _is_loopback_host(host):
        return ("NEXUS_BASE_URL must use https for a non-loopback host "
                "(http would send NEXUS_API_KEY in cleartext)")
    return None

def _nexus_problems():
    problems = []
    bp = _base_url_problem()
    if bp:
        problems.append(bp)
    if not os.environ.get("NEXUS_API_KEY", "").strip():
        problems.append("set NEXUS_API_KEY")
    problems += _shared_problems()
    try:
        _timeout_s()
    except ValueError as e:
        problems.append(str(e))
    return problems

def _missing_nexus_vars():
    missing = []
    if _base_url_problem():
        missing.append("NEXUS_BASE_URL")
    if not os.environ.get("NEXUS_API_KEY", "").strip():
        missing.append("NEXUS_API_KEY")
    models = _models()
    if len(models) != 3 or len(set(models)) != 3:
        missing.append("NEXUS_MODELS")
    if not _escalation_model():
        missing.append("NEXUS_ESCALATION_MODEL")
    try:
        _timeout_s()
    except ValueError:
        missing.append("NEXUS_TIMEOUT_S")
    return missing

PROMPT = """Verdict this claim independently. Reply ONLY as JSON:
{{"verdict":"supported|refuted|uncertain","confidence":0.0-1.0,
"evidence":"one or two sentences, NO urls or citations - do not invent sources","source_hint":"where to verify (name only, no url)"}}
Claim: {claim}"""

def _as_text(text):
    if isinstance(text, str):
        return text
    if isinstance(text, list):
        parts = []
        for p in text:
            if isinstance(p, str):
                parts.append(p)
            elif isinstance(p, dict):
                parts.append(str(p.get("text") or p.get("content") or ""))
        return "".join(parts)
    if isinstance(text, dict):
        return str(text.get("text") or text.get("content") or "")
    return ""

def _extract_obj(text):
    if not text:
        return None
    # A hostile or broken upstream can return megabytes of brace soup; the
    # salvage scan below is linear in the number of '{' offsets it retries, so
    # both the text and the retry count are capped (a real reply is tiny).
    text = text[:MAX_PARSE_CHARS]
    try:
        d = json.loads(text.strip())
        if isinstance(d, dict):
            return d
    except Exception:
        pass
    dec = json.JSONDecoder()
    first = None
    tried = 0
    for i, ch in enumerate(text):
        if ch != "{":
            continue
        if tried >= MAX_PARSE_CANDIDATES:
            break
        tried += 1
        try:
            d, _ = dec.raw_decode(text[i:])
        except Exception:
            continue
        if isinstance(d, dict):
            if "verdict" in d:
                return d
            if first is None:
                first = d
    return first

def parse_verdict(text):
    text = _as_text(text)
    d = _extract_obj(text)
    if d is None:
        msg = "invalid JSON from model" if "{" in text else "unparseable model output"
        return {"verdict": "uncertain", "confidence": 0.0, "parse_ok": False,
                "evidence": msg, "source_hint": ""}
    v = str(d.get("verdict", "uncertain")).strip().lower()
    if v not in VERDICTS:
        v = "uncertain"
    raw_c = d.get("confidence", 0)
    try:
        c = 0.0 if isinstance(raw_c, bool) else float(raw_c)
        if not math.isfinite(c):
            c = 0.0
        c = max(0.0, min(1.0, c))
    except Exception:
        c = 0.0
    strip_url = lambda t: re.sub(r"https?://\S+", "[url removed]", str(t))
    clean = lambda x, limit: strip_url(
        x if isinstance(x, str) else "" if x is None else str(x))[:limit]
    return {"verdict": v, "confidence": c, "parse_ok": True,
            "evidence": clean(d.get("evidence", ""), 600),
            "source_hint": clean(d.get("source_hint", ""), 200)}

def estimate_cost(model, tin, tout):
    if tin is None or tout is None:
        return None
    pin, pout = PRICES.get(model, PRICES["default"])
    return round((tin * pin + tout * pout) / 1_000_000, 6)

def _safe_token(v):
    if isinstance(v, bool) or v is None:
        return None
    try:
        if isinstance(v, float):
            return int(v) if math.isfinite(v) and v.is_integer() and v >= 0 else None
        iv = int(v.strip()) if isinstance(v, str) else int(v)
    except Exception:
        return None
    return iv if iv >= 0 else None

def _mock_call(model, claim):
    """Deterministic split: hash(claim+model) picks a verdict, so demos show
    real disagreement + escalation without any API key or spend."""
    t0 = time.time()
    h = int(hashlib.sha256((claim + "|" + model).encode()).hexdigest()[:8], 16)
    v = VERDICTS[h % 3]
    time.sleep(0.05 + (h % 40) / 1000)
    tin, tout = max(20, len(claim) // 4), 60
    return {"model": model, "routed_model": model, "verdict": v, "confidence": round(0.55 + (h % 40) / 100, 2),
            "parse_ok": True, "evidence": f"[mock] {model} reads the claim as {v}; replace with Nexus output.",
            "source_hint": "mock", "latency_ms": int((time.time() - t0) * 1000),
            "tokens_in": tin, "tokens_out": tout, "attempts": 1,
            "cost_usd_est": estimate_cost(model, tin, tout), "mode": "mock"}

class _SameHostRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Never hand the bearer key to another host.

    urllib's stock handler follows a 301/302/303 on POST and copies every
    request header, Authorization included, to the redirect target — so one
    redirect from a misconfigured, proxied or hostile endpoint hands the
    Nexus key to another host (and replays the call as a bodyless GET).
    Only a same-scheme, same-host:port, method-preserving redirect (307/308)
    is followed, re-sending the identical POST; anything else is surfaced as
    a failed call.
    """

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old = urllib.parse.urlsplit(req.full_url)
        new = urllib.parse.urlsplit(newurl)
        if (new.scheme.lower(), new.netloc.lower()) != (old.scheme.lower(), old.netloc.lower()):
            raise urllib.error.HTTPError(
                req.full_url, code,
                f"refusing cross-host redirect to {new.scheme}://{new.netloc}", headers, fp)
        if code not in (307, 308):
            raise urllib.error.HTTPError(
                req.full_url, code,
                f"refusing redirect that would replay the POST as a bodyless GET "
                f"(HTTP {code})", headers, fp)
        return urllib.request.Request(
            newurl, data=req.data, headers=dict(req.headers),
            origin_req_host=req.origin_req_host, method=req.get_method())


def _read_capped(resp, limit, deadline):
    """Buffer at most `limit` bytes of a response body within a wall-clock budget.

    `read1` returns after one underlying read, so the deadline is enforced
    between chunks: an upstream that drips body bytes just under the socket
    timeout cannot hold the worker thread for the whole drip, and an
    oversized body is refused instead of buffered. (The header phase is
    still bounded only by the socket timeout.)
    """
    chunks, total = [], 0
    while True:
        if time.time() > deadline:
            raise TimeoutError("Nexus response body exceeded the per-attempt time budget")
        chunk = resp.read1(min(65536, limit + 1 - total))
        if not chunk:
            return b"".join(chunks)
        chunks.append(chunk)
        total += len(chunk)
        if total > limit:
            raise ValueError(f"Nexus response body exceeded {limit} bytes")


def _redact(text):
    """Keep the configured key out of results, the ledger, history and logs."""
    key = os.environ.get("NEXUS_API_KEY", "").strip()
    return text.replace(key, "[redacted]") if key else text


def _nexus_call(model, claim, extra=""):
    base = os.environ["NEXUS_BASE_URL"].strip().rstrip("/")
    # Accept a dashboard value pasted either as the OpenAI-compatible base
    # (.../v1) or as the full endpoint (.../v1/chat/completions): strip any
    # trailing endpoint suffix so the append below never doubles it (404).
    while base.endswith("/chat/completions"):
        base = base[: -len("/chat/completions")].rstrip("/")
    key = os.environ["NEXUS_API_KEY"].strip()
    timeout = _timeout_s()
    t0 = time.time()
    # ProxyHandler() with no argument reads http_proxy/https_proxy from the
    # environment, which would hand the bearer key to whatever proxy is
    # configured; an empty mapping disables proxies for these calls.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _SameHostRedirectHandler)
    d = None
    attempts_used = 0
    for attempt in range(3):  # 429/503 = shed/rate-limit: backoff, then surface
        attempts_used = attempt + 1
        body = json.dumps({"model": model, "temperature": 0.2,
            "messages": [{"role": "user", "content": PROMPT.format(claim=claim) + extra}]}).encode()
        req = urllib.request.Request(base + "/chat/completions", data=body, headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {key}",
            "User-Agent": "Mozilla/5.0 disagreement-engine"})
        try:
            with opener.open(req, timeout=timeout) as r:
                raw = _read_capped(r, MAX_RESPONSE_BYTES, time.time() + timeout)
            d = json.loads(raw)
            break
        except urllib.error.HTTPError as e:
            e._attempts = attempts_used
            if e.code not in (429, 503) or attempt == 2:
                raise
            time.sleep(1.5 * (attempt + 1))
        except Exception as e:
            e._attempts = attempts_used
            raise
    if not isinstance(d, dict):
        raise ValueError("Nexus response was not a JSON object")
    # Nexus may report the actually-routed model; keep it for usage proof.
    routed_model = str(d.get("model") or "not_returned")[:200]
    latency = int((time.time() - t0) * 1000)
    usage = d.get("usage") if isinstance(d.get("usage"), dict) else {}
    tin, tout = _safe_token(usage.get("prompt_tokens")), _safe_token(usage.get("completion_tokens"))
    choices = d.get("choices")
    content = None
    if isinstance(choices, list) and choices and isinstance(choices[0], dict):
        msg = choices[0].get("message")
        if isinstance(msg, dict):
            content = msg.get("content")
        if content is None:
            content = choices[0].get("text")
    if content is None:
        raise ValueError("Nexus response missing choices[0].message.content")
    out = parse_verdict(content)
    out.update({"model": model, "routed_model": routed_model, "latency_ms": latency,
                "tokens_in": tin, "tokens_out": tout, "attempts": attempts_used,
                "cost_usd_est": estimate_cost(model, tin, tout),
                "mode": "nexus"})
    return out

def _call(model, claim, mode, extra=""):
    t0 = time.time()
    try:
        return _mock_call(model, claim) if mode == "mock" else _nexus_call(model, claim, extra)
    except Exception as e:  # one model dying must not kill the panel
        # No usable usage returned: tokens/cost stay null (shown "-"), never a
        # fabricated 0 that would silently total as free (see ledger contract).
        return {"model": model, "routed_model": "not_returned", "verdict": "uncertain", "confidence": 0.0,
                "evidence": f"call failed: {type(e).__name__}", "source_hint": "",
                "parse_ok": False, "attempts": getattr(e, "_attempts", 1),
                "latency_ms": int((time.time() - t0) * 1000), "tokens_in": None, "tokens_out": None,
                "cost_usd_est": None, "mode": mode, "error": _redact(str(e))[:200]}

def config_status():
    """Non-secret Nexus wiring status for UI/health. Never returns the key."""
    mode = os.environ.get("ENGINE_MODE", "mock").strip().lower()
    nexus_problems = _nexus_problems()
    if mode == "mock":
        problems = _shared_problems()
    elif mode == "nexus":
        problems = nexus_problems
    else:
        problems = [f"ENGINE_MODE must be 'mock' or 'nexus' (got {mode!r})"]
    return {"mode": mode,
            "nexus_base_url_set": bool(os.environ.get("NEXUS_BASE_URL", "").strip()),
            "nexus_key_set": bool(os.environ.get("NEXUS_API_KEY", "").strip()),
            "panel_models": _models(),
            "escalation_model": _escalation_model(),
            "ready_for_nexus": not nexus_problems,
            "missing_nexus_vars": _missing_nexus_vars(),
            "config_problems": problems}

def _history_path():
    return os.environ.get("ENGINE_HISTORY",
        os.path.join(os.path.dirname(__file__), "..", "history.jsonl"))

def append_history(result):
    """Local JSONL run log (claim + verdict + ledger) = demo/usage evidence.
    Best-effort: logging failure never kills a verdict."""
    with _HISTORY_LOCK:
        try:
            row = {"ts": datetime.now(timezone.utc).isoformat(),
                   "claim": result["claim"], "mode": result["mode"],
                   "final_verdict": result["final_verdict"],
                   "final_confidence": result["final_confidence"],
                   "agreement": result["agreement"], "escalated": result["escalated"],
                   "degraded": bool(result.get("degraded")),
                   "failed_calls": result.get("failed_calls"),
                   "ledger": result["ledger"]}
            with open(_history_path(), "a") as f:
                f.write(json.dumps(row) + "\n")
        except Exception:
            pass

def read_history(limit=20):
    try:
        limit = int(limit)
    except Exception:
        limit = 20
    limit = max(1, min(limit, 100))
    path = _history_path()
    try:
        size = os.path.getsize(path)
        if size == 0:
            return []
        read_size = min(size, max(1_048_576, limit * 32768))
        with open(path, "rb") as f:
            f.seek(size - read_size)
            data = f.read()
        lines = data.decode("utf-8", "replace").splitlines()
        if read_size < size and lines:
            lines = lines[1:]  # first line in window is partial
        rows = []
        for x in lines[-limit:]:
            if not x.strip():
                continue
            try:
                rows.append(json.loads(x))
            except Exception:
                continue
        return rows
    except Exception:
        return []

def ledger_rows(result):
    """Flat per-call usage-proof rows for one run_panel result.

    Each row carries the model id the API reported in its response
    (``routed_model``; ``not_returned`` when the API omitted it), latency,
    tokens and the cost estimate. Cost is always labeled an estimate:
    ``cost_is_estimated`` is True until dashboard pricing is wired.
    """
    entries = list(result.get("panel") or [])
    if result.get("escalation"):
        entries.append(result["escalation"])
    rows = []
    for p in entries:
        rows.append({
            "model": p.get("model"),
            "routed_model": p.get("routed_model") or "not_returned",
            "mode": p.get("mode", result.get("mode")),
            "verdict": p.get("verdict"),
            "latency_ms": p.get("latency_ms"),
            "tokens_in": p.get("tokens_in"),
            "tokens_out": p.get("tokens_out"),
            "attempts": p.get("attempts"),
            "cost_usd_est": p.get("cost_usd_est"),
            "cost_is_estimated": True,
            # A failed/unparsed call is marked per row, so an export can
            # never present a dead call as a normal priced one.
            "failed": bool(not p.get("parse_ok") or "error" in p),
        })
    return rows


def ledger_rows_from_history(rows):
    """Flatten history.jsonl rows (as returned by read_history) to per-call rows.

    Pre-fix history rows have no per-call ``routed_model``; those rows get
    ``not_returned`` rather than an invented model id.
    """
    out = []
    for r in rows or []:
        ledger = r.get("ledger") or {}
        for p in ledger.get("per_model") or []:
            out.append({
                "ts": r.get("ts"),
                "claim": r.get("claim"),
                "mode": r.get("mode"),
                "final_verdict": r.get("final_verdict"),
                "model": p.get("model"),
                "routed_model": p.get("routed_model") or "not_returned",
                "latency_ms": p.get("latency_ms"),
                "tokens_in": p.get("tokens_in"),
                "tokens_out": p.get("tokens_out"),
                "attempts": p.get("attempts"),
                "cost_usd_est": p.get("cost_usd_est"),
                "cost_is_estimated": bool(ledger.get("cost_is_estimated", True)),
                # Run-level flag written by run_panel; null on rows written
                # before the flag existed (never backfilled as a clean run).
                "degraded": r.get("degraded"),
            })
    return out


def _validate_claim(claim):
    if not isinstance(claim, str):
        raise ValueError("claim must be a string")
    claim = claim.strip()
    if not claim or len(claim) > 4000:
        raise ValueError("claim must be 1..4000 chars")
    for ch in claim:
        o = ord(ch)
        if (o < 32 and ch not in "\t\n\r") or o == 127:
            raise ValueError(
                f"claim contains a control character (U+{o:04X}); paste plain text")
    try:
        claim.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError(
            "claim contains invalid Unicode (lone surrogate); re-paste as plain UTF-8 text") from None
    return claim

def _validate_mode(mode):
    raw = os.environ.get("ENGINE_MODE", "mock") if mode is None else mode
    if not isinstance(raw, str) or raw.strip().lower() not in ("mock", "nexus"):
        raise ValueError(f"invalid mode {raw!r}: expected 'mock' or 'nexus'")
    return raw.strip().lower()

def run_panel(claim, mode=None):
    claim = _validate_claim(claim)
    mode = _validate_mode(mode)
    if mode == "nexus":
        problems = _nexus_problems()
        if problems:
            raise ValueError("Nexus mode is not configured: "
                             + "; ".join(problems) + ". See .env.example.")
    else:
        problems = _shared_problems()
        if problems:
            raise ValueError("; ".join(problems) + ". See .env.example.")
    models = _models()
    t0 = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
        panel = list(ex.map(lambda m: _call(m, claim, mode), models))
    counts = {v: sum(1 for p in panel if p["verdict"] == v) for v in VERDICTS}
    top = max(counts, key=counts.get)
    agreement = counts[top] / len(panel) if panel else 0
    dissent = [p for p in panel if p["verdict"] != top]
    escalation = None
    final, confidence = top, round(sum(p["confidence"] for p in panel
                                      if p["verdict"] == top) / max(1, counts[top]), 2)
    # Escalation matrix: adjudicate only on real conflict (supported AND
    # refuted present, incl. 1-1-1). 2+1-uncertain = majority, dissent noted,
    # no adjudicator spend. Dissent preserved either way.
    if counts["supported"] and counts["refuted"]:
        extra = "\nPanel so far: " + json.dumps(
            [{k: p[k] for k in ("model", "verdict", "confidence", "evidence")} for p in panel])
        escalation = _call(_escalation_model(), claim, mode, extra)
        if mode == "mock":  # mock adjudicator sides with a unique majority; on a 1-1-1 tie keep its own hash verdict
            escalation["confidence"] = 0.62
            escalation["evidence"] = "[mock] escalation weighs panel evidence; dissent kept below."
            if list(counts.values()).count(counts[top]) == 1:
                escalation["verdict"] = top
        final, confidence = escalation["verdict"], escalation["confidence"]
    ledger = panel + ([escalation] if escalation else [])
    # A failed or unparsed call is an uncertain/0% fallback, so an all-failed
    # panel still reads agreement 1.0 with no dissent. Flag that explicitly:
    # consumers (UI, harnesses, exports) must never present it as a clean run.
    failed_calls = sum(1 for p in ledger if not p.get("parse_ok") or "error" in p)
    def _sum_or_none(key):
        return None if any(p.get(key) is None for p in ledger) else sum(p[key] for p in ledger)
    total_cost = _sum_or_none("cost_usd_est")
    result = {
        "claim": claim, "mode": mode, "panel": panel,
        "agreement": round(agreement, 2), "counts": counts,
        "parsed": f"{sum(1 for p in panel if p.get('parse_ok'))} of {len(panel)} parsed",
        "confidence_range": [min(p["confidence"] for p in panel),
                             max(p["confidence"] for p in panel)] if panel else [0, 0],
        "evidence_label": "model-provided, not retrieved",
        "degraded": failed_calls > 0, "failed_calls": failed_calls,
        "escalated": bool(escalation), "escalation": escalation,
        "final_verdict": final, "final_confidence": confidence,
        "dissent": dissent,
        "ledger": {"calls": len(ledger),
                   "total_latency_ms": int((time.time() - t0) * 1000),
                   "sum_call_latency_ms": sum(p["latency_ms"] for p in ledger),
                   "tokens_in": _sum_or_none("tokens_in"),
                   "tokens_out": _sum_or_none("tokens_out"),
                   "cost_usd_est": None if total_cost is None else round(total_cost, 6),
                   "cost_is_estimated": True,
                   "per_model": [{k: p[k] for k in
                       ("model", "routed_model", "latency_ms", "tokens_in", "tokens_out", "cost_usd_est", "attempts")}
                       for p in ledger]},
    }
    append_history(result)
    return result
