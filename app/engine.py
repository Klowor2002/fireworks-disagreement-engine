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
import concurrent.futures, hashlib, json, math, os, re, threading, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone

VERDICTS = ("supported", "refuted", "uncertain")

# USD per 1M tokens (input, output) — PLACEHOLDER estimates for the ledger UI.
# Replace with Nexus dashboard pricing at kickoff; ledger marks cost estimated.
PRICES = {"default": (0.20, 0.80)}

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

def _base_url_problem():
    base = os.environ.get("NEXUS_BASE_URL", "").strip()
    if not base:
        return "set NEXUS_BASE_URL"
    u = urllib.parse.urlparse(base)
    if u.scheme not in ("http", "https") or not u.netloc:
        return "NEXUS_BASE_URL must be an http(s) URL"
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

# Seat lenses (disclosed in UI/results): the same router model answering
# three times converges; independent seats judge through different lenses.
# Measured 19 Dec 2026 on live Nexus: 16 claims, 0 splits without lenses;
# with lenses, contested claims split (e.g. IKN capital) and escalation fires.
LENSES = (
    ("literal", "You are the LITERAL seat: judge the claim exactly as worded, strict definitions, no charitable reading."),
    ("skeptic", "You are the SKEPTIC seat: default to doubting; only support if evidence is strong and direct."),
    ("context", "You are the CONTEXT seat: judge by common usage and real-world context, charitable reading."),
)
ADJUDICATOR_LENS = ("adjudicator", "You are the ADJUDICATOR: weigh the panel evidence and decide; preserve the dissent in your reasoning.")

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
    try:
        d = json.loads(text.strip())
        if isinstance(d, dict):
            return d
    except Exception:
        pass
    dec = json.JSONDecoder()
    first = None
    for i, ch in enumerate(text):
        if ch != "{":
            continue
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
    raw_v = d.get("verdict") if isinstance(d, dict) else None
    if not isinstance(raw_v, str) or not raw_v.strip():
        # A JSON object without a usable verdict string is NOT a parsed
        # verdict. It must never count as "parsed" in the UI, the smoke or
        # the harnesses: a router/shape change would otherwise read as a
        # clean all-uncertain consensus with "3 of 3 parsed".
        if d is None:
            msg = "invalid JSON from model" if "{" in text else "unparseable model output"
        else:
            msg = "model reply had no usable verdict field"
        return {"verdict": "uncertain", "confidence": 0.0, "parse_ok": False,
                "evidence": msg, "source_hint": ""}
    v = raw_v.strip().lower()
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
    return {"model": model, "routed_model": model, "routed_model_source": "request",
            "verdict": v, "confidence": round(0.55 + (h % 40) / 100, 2),
            "parse_ok": True, "evidence": f"[mock] {model} reads the claim as {v}; replace with Nexus output.",
            "source_hint": "mock", "latency_ms": int((time.time() - t0) * 1000),
            "tokens_in": tin, "tokens_out": tout, "attempts": 1,
            "cost_usd_est": estimate_cost(model, tin, tout),
            "cost_is_estimated": True, "lens": None, "mode": "mock"}

def _nexus_call(model, claim, extra="", lens=None):
    base = os.environ["NEXUS_BASE_URL"].strip().rstrip("/")
    # Accept a dashboard value pasted either as the OpenAI-compatible base
    # (.../v1) or as the full endpoint (.../v1/chat/completions): strip any
    # trailing endpoint suffix so the append below never doubles it (404).
    while base.endswith("/chat/completions"):
        base = base[: -len("/chat/completions")].rstrip("/")
    key = os.environ["NEXUS_API_KEY"].strip()
    timeout = _timeout_s()
    t0 = time.time()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler())
    d = None
    attempts_used = 0
    for attempt in range(3):  # 429/503 = shed/rate-limit: backoff, then surface
        attempts_used = attempt + 1
        messages = ([{"role": "system", "content": lens[1]}] if lens else []) + \
            [{"role": "user", "content": PROMPT.format(claim=claim) + extra}]
        body = json.dumps({"model": model, "temperature": 0.2, "max_tokens": 2048,
            "messages": messages}).encode()
        req = urllib.request.Request(base + "/chat/completions", data=body, headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {key}",
            "User-Agent": "Mozilla/5.0 disagreement-engine"})
        try:
            with opener.open(req, timeout=timeout) as r:
                d = json.loads(r.read())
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
    routed_model_source = "api_response" if d.get("model") else "not_returned"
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
    # Nexus returns the real per-call cost in usage.cost; prefer it over the
    # placeholder estimate and say so (cost_is_estimated False).
    real_cost = usage.get("cost")
    if isinstance(real_cost, (int, float)) and not isinstance(real_cost, bool) \
            and math.isfinite(real_cost) and real_cost >= 0:
        cost, cost_est = round(float(real_cost), 8), False
    else:
        cost, cost_est = estimate_cost(model, tin, tout), True
    out.update({"model": model, "routed_model": routed_model,
                "routed_model_source": routed_model_source, "latency_ms": latency,
                "tokens_in": tin, "tokens_out": tout, "attempts": attempts_used,
                "cost_usd_est": cost, "cost_is_estimated": cost_est,
                "lens": lens[0] if lens else None,
                "mode": "nexus"})
    return out

def _call(model, claim, mode, extra="", lens=None):
    t0 = time.time()
    try:
        if mode == "mock":
            out = _mock_call(model, claim)
            out["lens"] = lens[0] if lens else None
            return out
        return _nexus_call(model, claim, extra, lens)
    except Exception as e:  # one model dying must not kill the panel
        # No usable usage returned: tokens/cost stay null (shown "-"), never a
        # fabricated 0 that would silently total as free (see ledger contract).
        return {"model": model, "routed_model": "not_returned",
                "routed_model_source": "not_returned", "verdict": "uncertain", "confidence": 0.0,
                "evidence": f"call failed: {type(e).__name__}", "source_hint": "",
                "parse_ok": False, "attempts": getattr(e, "_attempts", 1),
                "latency_ms": int((time.time() - t0) * 1000), "tokens_in": None, "tokens_out": None,
                "cost_usd_est": None, "cost_is_estimated": True,
                "lens": lens[0] if lens else None,
                "mode": mode, "error": str(e)[:200]}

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
            "routed_model_source": p.get("routed_model_source") or "unknown",
            "mode": p.get("mode", result.get("mode")),
            "verdict": p.get("verdict"),
            "latency_ms": p.get("latency_ms"),
            "tokens_in": p.get("tokens_in"),
            "tokens_out": p.get("tokens_out"),
            "attempts": p.get("attempts"),
            "cost_usd_est": p.get("cost_usd_est"),
            "cost_is_estimated": bool(p.get("cost_is_estimated", True)),
            "lens": p.get("lens"),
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
                "routed_model_source": p.get("routed_model_source") or "unknown",
                "latency_ms": p.get("latency_ms"),
                "tokens_in": p.get("tokens_in"),
                "tokens_out": p.get("tokens_out"),
                "attempts": p.get("attempts"),
                "cost_usd_est": p.get("cost_usd_est"),
                "cost_is_estimated": bool(ledger.get("cost_is_estimated", True)),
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
        panel = list(ex.map(lambda i_m: _call(i_m[1], claim, mode, lens=LENSES[i_m[0] % len(LENSES)]),
                            list(enumerate(models))))
    counts = {v: sum(1 for p in panel if p["verdict"] == v) for v in VERDICTS}
    top = max(counts, key=counts.get)
    # A 1-1-1 panel has no majority: `top` is only a dict-order tie-break, so
    # it must never be reported as a majority verdict.
    has_majority = list(counts.values()).count(counts[top]) == 1
    agreement = counts[top] / len(panel) if panel else 0
    dissent = [p for p in panel if p["verdict"] != top]
    escalation = None
    final, confidence = top, round(sum(p["confidence"] for p in panel
                                      if p["verdict"] == top) / max(1, counts[top]), 2)
    # Escalation: any dissent (agreement < 1.0) summons the adjudicator.
    # Measured 19 Dec 2026 on live Nexus: supported-vs-uncertain splits are
    # the common real split; a supported+refuted-only trigger almost never
    # fires, so the adjudicator would be dead code in the demo. Unanimous
    # panels spend no adjudicator call. Dissent preserved either way.
    if agreement < 1.0:
        extra = "\nPanel so far: " + json.dumps(
            [{k: p[k] for k in ("model", "verdict", "confidence", "evidence")} for p in panel])
        escalation = _call(_escalation_model(), claim, mode, extra, lens=ADJUDICATOR_LENS)
        if mode == "mock":  # mock adjudicator sides with a unique majority; on a 1-1-1 tie keep its own hash verdict
            escalation["confidence"] = 0.62
            escalation["evidence"] = "[mock] escalation weighs panel evidence; dissent kept below."
            if has_majority:
                escalation["verdict"] = top
        final, confidence = escalation["verdict"], escalation["confidence"]
    # Dissent that matters on screen is measured against the VERDICT OF
    # RECORD, not the panel majority: when the adjudicator overrules the
    # majority, the overruled majority members are the dissenters.
    dissent_from_final = [p for p in panel if p["verdict"] != final]
    ledger = panel + ([escalation] if escalation else [])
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
        "escalated": bool(escalation), "escalation": escalation,
        "final_verdict": final, "final_confidence": confidence,
        "final_confidence_basis": "adjudicator" if escalation else "panel_majority_mean",
        "has_majority": has_majority,
        "majority_verdict": top if has_majority else None,
        "dissent": dissent,
        "dissent_from_final": dissent_from_final,
        "ledger": {"calls": len(ledger),
                   "total_latency_ms": int((time.time() - t0) * 1000),
                   "sum_call_latency_ms": sum(p["latency_ms"] for p in ledger),
                   "tokens_in": _sum_or_none("tokens_in"),
                   "tokens_out": _sum_or_none("tokens_out"),
                   "cost_usd_est": None if total_cost is None else round(total_cost, 6),
                   "cost_is_estimated": any(p.get("cost_is_estimated", True) for p in ledger),
                   "per_model": [dict({k: p[k] for k in
                       ("model", "routed_model", "latency_ms",
                        "tokens_in", "tokens_out", "cost_usd_est", "attempts")},
                       routed_model_source=p.get("routed_model_source", "unknown"))
                       for p in ledger]},
    }
    append_history(result)
    return result
