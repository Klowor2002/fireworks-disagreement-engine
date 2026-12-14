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
import concurrent.futures, hashlib, json, os, re, time, urllib.error, urllib.request
from datetime import datetime, timezone

VERDICTS = ("supported", "refuted", "uncertain")

# USD per 1M tokens (input, output) — PLACEHOLDER estimates for the ledger UI.
# Replace with Nexus dashboard pricing at kickoff; ledger marks cost estimated.
PRICES = {"default": (0.20, 0.80)}

def _models():
    raw = os.environ.get("NEXUS_MODELS", "model-a,model-b,model-c")
    return [m.strip() for m in raw.split(",") if m.strip()][:3]

def _escalation_model():
    return os.environ.get("NEXUS_ESCALATION_MODEL", "model-reasoning")

PROMPT = """Verdict this claim independently. Reply ONLY as JSON:
{{"verdict":"supported|refuted|uncertain","confidence":0.0-1.0,
"evidence":"one or two sentences, NO urls or citations - do not invent sources","source_hint":"where to verify (name only, no url)"}}
Claim: {claim}"""

def parse_verdict(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return {"verdict": "uncertain", "confidence": 0.0, "parse_ok": False,
                "evidence": "unparseable model output", "source_hint": ""}
    try:
        d = json.loads(m.group(0))
    except Exception:
        return {"verdict": "uncertain", "confidence": 0.0, "parse_ok": False,
                "evidence": "invalid JSON from model", "source_hint": ""}
    v = str(d.get("verdict", "uncertain")).lower()
    if v not in VERDICTS:
        v = "uncertain"
    try:
        c = max(0.0, min(1.0, float(d.get("confidence", 0))))
    except Exception:
        c = 0.0
    strip_url = lambda t: re.sub(r"https?://\S+", "[url removed]", str(t))
    return {"verdict": v, "confidence": c, "parse_ok": True,
            "evidence": strip_url(d.get("evidence", ""))[:600],
            "source_hint": strip_url(d.get("source_hint", ""))[:200]}

def estimate_cost(model, tin, tout):
    pin, pout = PRICES.get(model, PRICES["default"])
    return round((tin * pin + tout * pout) / 1_000_000, 6)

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
            "tokens_in": tin, "tokens_out": tout,
            "cost_usd_est": estimate_cost(model, tin, tout), "mode": "mock"}

def _nexus_call(model, claim, extra=""):
    base = os.environ["NEXUS_BASE_URL"].rstrip("/")
    key = os.environ["NEXUS_API_KEY"]
    body = json.dumps({"model": model, "temperature": 0.2,
        "messages": [{"role": "user", "content": PROMPT.format(claim=claim) + extra}]}).encode()
    req = urllib.request.Request(base + "/chat/completions", data=body, headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {key}",
        "User-Agent": "Mozilla/5.0 disagreement-engine"})
    t0 = time.time()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler())
    d = None
    for attempt in range(3):  # 429/503 = shed/rate-limit: backoff, then surface
        try:
            with opener.open(req, timeout=60) as r:
                d = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or attempt == 2:
                raise
            time.sleep(1.5 * (attempt + 1))
    # Nexus may report the actually-routed model; keep it for usage proof.
    routed_model = d.get("model") or "not_returned"
    latency = int((time.time() - t0) * 1000)
    usage = d.get("usage") or {}
    tin, tout = int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0))
    out = parse_verdict(d["choices"][0]["message"]["content"])
    out.update({"model": model, "routed_model": routed_model, "latency_ms": latency, "tokens_in": tin,
                "tokens_out": tout, "cost_usd_est": estimate_cost(model, tin, tout),
                "mode": "nexus"})
    return out

def _call(model, claim, mode, extra=""):
    try:
        return _mock_call(model, claim) if mode == "mock" else _nexus_call(model, claim, extra)
    except Exception as e:  # one model dying must not kill the panel
        return {"model": model, "verdict": "uncertain", "confidence": 0.0,
                "evidence": f"call failed: {type(e).__name__}", "source_hint": "",
                "latency_ms": 0, "tokens_in": 0, "tokens_out": 0,
                "cost_usd_est": 0.0, "mode": mode, "error": str(e)[:200]}

def config_status():
    """Non-secret Nexus wiring status for UI/health. Never returns the key."""
    return {"mode": os.environ.get("ENGINE_MODE", "mock"),
            "nexus_base_url_set": bool(os.environ.get("NEXUS_BASE_URL")),
            "nexus_key_set": bool(os.environ.get("NEXUS_API_KEY")),
            "panel_models": _models(),
            "escalation_model": _escalation_model(),
            "ready_for_nexus": bool(os.environ.get("NEXUS_BASE_URL")
                                    and os.environ.get("NEXUS_API_KEY"))}

def _history_path():
    return os.environ.get("ENGINE_HISTORY",
        os.path.join(os.path.dirname(__file__), "..", "history.jsonl"))

def append_history(result):
    """Local JSONL run log (claim + verdict + ledger) = demo/usage evidence.
    Best-effort: logging failure never kills a verdict."""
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
        with open(_history_path()) as f:
            lines = f.readlines()[-max(1, min(limit, 100)):]
        return [json.loads(x) for x in lines if x.strip()]
    except Exception:
        return []


def run_panel(claim, mode=None):
    claim = (claim or "").strip()
    if not claim or len(claim) > 4000:
        raise ValueError("claim must be 1..4000 chars")
    mode = mode or os.environ.get("ENGINE_MODE", "mock")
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
        if mode == "mock":  # mock adjudicator sides with majority, lower conf
            escalation.update({"verdict": top, "confidence": 0.62,
                "evidence": "[mock] escalation weighs panel evidence; dissent kept below."})
        final, confidence = escalation["verdict"], escalation["confidence"]
    ledger = panel + ([escalation] if escalation else [])
    result = {
        "claim": claim, "mode": mode, "panel": panel,
        "agreement": round(agreement, 2), "counts": counts,
        "parsed": f"{sum(1 for p in panel if p.get('parse_ok'))} of {len(panel)} parsed",
        "confidence_range": [min(p["confidence"] for p in panel),
                             max(p["confidence"] for p in panel)] if panel else [0, 0],
        "evidence_label": "model-provided, not retrieved",
        "escalated": bool(escalation), "escalation": escalation,
        "final_verdict": final, "final_confidence": confidence,
        "dissent": dissent,
        "ledger": {"calls": len(ledger),
                   "total_latency_ms": int((time.time() - t0) * 1000),
                   "sum_call_latency_ms": sum(p["latency_ms"] for p in ledger),
                   "tokens_in": sum(p["tokens_in"] for p in ledger),
                   "tokens_out": sum(p["tokens_out"] for p in ledger),
                   "cost_usd_est": round(sum(p["cost_usd_est"] for p in ledger), 6),
                   "cost_is_estimated": True,
                   "per_model": [{k: p[k] for k in
                       ("model", "latency_ms", "tokens_in", "tokens_out", "cost_usd_est")}
                       for p in ledger]},
    }
    append_history(result)
    return result
