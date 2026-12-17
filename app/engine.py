"""Disagreement Engine core.

Three independent open-weight models verdict a claim via Fireworks Nexus
(OpenAI-compatible endpoint). If they split, a deeper reasoning model
adjudicates. The dissent is preserved, never averaged away, and every call
lands in a cost/latency ledger.

Modes:
  mock   - deterministic offline verdicts (demo/dev, no key, no spend)
  nexus  - real calls; requires NEXUS_API_KEY + NEXUS_BASE_URL in env and
           uses real Fireworks model ids by default (see .env.example).
           Verify exact Nexus surface at kickoff before trusting pricing.

Never-silent-fallback contract
------------------------------
A failed Nexus call stays a visible error entry: uncertain verdict,
``parse_ok: false``, stable ``error_kind`` / ``error_status``, null tokens and
cost (never a fabricated 0), and the attempt count. Nexus mode never degrades
to mock on its own. The only automatic fallback is an explicit opt-in
(``NEXUS_FALLBACK=mock``), and it is loud: the run keeps ``mode: "nexus"``,
adds ``fallback_mode: "mock"``, marks every substituted entry
``fallback_from: "nexus"`` and keeps the original per-call errors in
``fallback_errors``. Consumers (smoke / rehearsal / calibration) treat a
fallback entry as a failed call, so it can never be counted as live usage.
"""
import concurrent.futures, email.utils, hashlib, json, math, os, random, re, socket, threading, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone

VERDICTS = ("supported", "refuted", "uncertain")

# USD per 1M tokens (input, output) — PLACEHOLDER estimates for the ledger UI.
# Replace with Nexus dashboard pricing at kickoff; ledger marks cost estimated.
PRICES = {"default": (0.20, 0.80)}

# Model ids. Mock keeps the long-standing placeholder ids because the mock
# panel is hash-seeded by (claim|model) and every mock expectation in
# scripts/calibration.py and tests/ depends on those exact names. Nexus
# defaults to real, publicly documented Fireworks ids instead of placeholders
# that would 404 on the first live call:
#   docs.fireworks.ai/nexus/open-models lists `glm-latest`, `kimi-latest` and
#   `deepseek-flash-latest` as the "Latest" aliases; the public catalog
#   (models.dev mirror of GET /v1/serverless/models) also carries
#   `minimax-latest`. All four are version-tracking aliases, not pinned
#   snapshots, and `glm-latest` is the flagship reasoning model.
# Availability on the caller's account is never assumed: an unavailable id
# surfaces as a visible not_found error entry, and NEXUS_MODELS overrides all
# of this.
DEFAULT_MOCK_PANEL_MODELS = ("model-a", "model-b", "model-c")
DEFAULT_MOCK_ESCALATION_MODEL = "model-reasoning"
DEFAULT_NEXUS_PANEL_MODELS = ("glm-latest", "deepseek-flash-latest", "minimax-latest")
DEFAULT_NEXUS_ESCALATION_MODEL = "kimi-latest"

_HISTORY_LOCK = threading.Lock()

# Retry policy (docs.fireworks.ai/guides/reliability): retry 429/500/502/503/
# 504 with backoff, never 400/401/404/422; honor Retry-After on 429/503 when
# present, otherwise exponential backoff with jitter. 401 is terminal on
# purpose — retrying a rejected key only burns the attempt budget.
RETRY_STATUSES = (429, 500, 502, 503, 504)
DEFAULT_MAX_ATTEMPTS = 3
BASE_BACKOFF_S = 1.5
MAX_BACKOFF_S = 8.0
# Cap on the Retry-After we will actually sleep. Fireworks Spot answers
# `Retry-After: 60` when capacity is 0; sleeping that inside a UI request
# freezes the panel, so it is clamped and the clamp is reported in the error
# entry instead of being silently dropped.
MAX_RETRY_AFTER_S = 30.0
# Per-attempt response cap: a verdict is a few hundred bytes, so a huge body
# is a misconfigured endpoint (HTML error page, proxy banner), not an answer.
MAX_RESPONSE_BYTES = 1_048_576
MAX_MODEL_ID_LEN = 200
# Loopback hosts are the only ones allowed over plaintext http: a bearer token
# must never cross the network in cleartext.
_LOOPBACK_HOSTS = ("localhost", "127.0.0.1", "::1", "0.0.0.0")


def _env(name):
    """Raw env value with surrounding whitespace and matching quotes removed.

    A quoted value (``NEXUS_API_KEY="fw_..."`` exported from a file by hand)
    is the single most common wiring mistake; stripping it here turns a
    confusing 401 into a working call.
    """
    raw = os.environ.get(name)
    if raw is None:
        return None
    v = raw.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
        v = v[1:-1].strip()
    return v


def _env_mode():
    return (os.environ.get("ENGINE_MODE", "mock") or "mock").strip().lower()


def _validate_model_id(mid, where):
    if not mid:
        raise ValueError(f"{where} must be a non-empty model id")
    if len(mid) > MAX_MODEL_ID_LEN:
        raise ValueError(f"{where} must be at most {MAX_MODEL_ID_LEN} characters")
    for ch in mid:
        o = ord(ch)
        if o < 32 or o == 127:
            raise ValueError(f"{where} contains a control character (U+{o:04X})")
    return mid


def _split_models(raw):
    return [_validate_model_id(m.strip(), "NEXUS_MODELS") for m in raw.split(",") if m.strip()]


def _models(mode=None):
    """Panel model ids.

    An unset NEXUS_MODELS falls back to the documented default for the
    effective mode (mock placeholders vs real Fireworks ids). An explicitly
    empty value stays invalid so a half-filled .env cannot silently pass.
    """
    raw = _env("NEXUS_MODELS")
    if raw is None:
        m = _env_mode() if mode is None else mode
        raw = ",".join(DEFAULT_NEXUS_PANEL_MODELS if m == "nexus" else DEFAULT_MOCK_PANEL_MODELS)
    return _split_models(raw)


def _escalation_model(mode=None):
    raw = _env("NEXUS_ESCALATION_MODEL")
    if raw is None:
        m = _env_mode() if mode is None else mode
        return DEFAULT_NEXUS_ESCALATION_MODEL if m == "nexus" else DEFAULT_MOCK_ESCALATION_MODEL
    return _validate_model_id(raw, "NEXUS_ESCALATION_MODEL")


def _models_source(mode=None):
    return "env" if _env("NEXUS_MODELS") is not None else (
        "default-nexus" if (_env_mode() if mode is None else mode) == "nexus" else "default-mock")


def _timeout_s():
    raw = _env("NEXUS_TIMEOUT_S")
    if raw is None or raw == "":
        raw = "60"
    try:
        v = float(raw)
    except Exception:
        raise ValueError("NEXUS_TIMEOUT_S must be a number between 1 and 120")
    if not math.isfinite(v) or not 1 <= v <= 120:
        raise ValueError("NEXUS_TIMEOUT_S must be a number between 1 and 120")
    return v


def _max_attempts():
    raw = _env("NEXUS_MAX_ATTEMPTS")
    if raw is None or raw == "":
        return DEFAULT_MAX_ATTEMPTS
    try:
        v = int(str(raw).strip())
    except Exception:
        raise ValueError("NEXUS_MAX_ATTEMPTS must be an integer between 1 and 5")
    if not 1 <= v <= 5:
        raise ValueError("NEXUS_MAX_ATTEMPTS must be an integer between 1 and 5")
    return v


def _fallback_mode():
    """Explicit opt-in degraded mode: 'off' (default) or 'mock'.

    Never inferred from a missing or rejected key: a wiring problem must stay
    visible. Only an explicit NEXUS_FALLBACK=mock lets the panel answer when
    Nexus is down, and the answer is labeled mock everywhere.
    """
    raw = _env("NEXUS_FALLBACK")
    if raw is None or raw == "":
        return "off"
    v = raw.strip().lower()
    return v if v in ("off", "mock") else "invalid"


def _api_key():
    """The bearer token, normalized. Never logged, never returned by config.

    Accepts a value pasted with the ``Bearer `` prefix (a common copy-paste
    from a curl example) and rejects anything that cannot legally sit in an
    HTTP header, so a stray newline fails at preflight instead of deep inside
    http.client.
    """
    raw = _env("NEXUS_API_KEY")
    if not raw:
        return ""
    v = raw.strip()
    if v.lower().startswith("bearer "):
        v = v[7:].strip()
    elif v.lower() == "bearer":
        # A pasted "Bearer " with the key missing: treat as unset, never as a
        # key literally named "Bearer" (which would 401 confusingly).
        return ""
    if not v:
        return ""
    for ch in v:
        o = ord(ch)
        if o < 33 or o > 126:
            raise ValueError(
                "NEXUS_API_KEY contains a character that cannot be sent in an "
                f"HTTP header (U+{o:04X}); re-paste the key without spaces or newlines")
    return v


def _shared_problems(mode=None):
    problems = []
    try:
        models = _models(mode)
    except ValueError as e:
        problems.append(str(e))
        models = []
    if len(models) != 3 or len(set(models)) != 3:
        got = ", ".join(models) if models else "none"
        problems.append(
            f"NEXUS_MODELS must list exactly 3 distinct model ids (got {len(models)}: {got})")
    try:
        if not _escalation_model(mode):
            problems.append("set NEXUS_ESCALATION_MODEL to a non-empty model id")
    except ValueError as e:
        problems.append(str(e))
    return problems


def _base_url():
    return (_env("NEXUS_BASE_URL") or "").strip()


def _base_url_problem():
    base = _base_url()
    if not base:
        return "set NEXUS_BASE_URL"
    u = urllib.parse.urlparse(base)
    if u.scheme not in ("http", "https") or not u.netloc:
        return "NEXUS_BASE_URL must be an http(s) URL"
    if u.scheme == "http" and (u.hostname or "").lower() not in _LOOPBACK_HOSTS:
        return ("NEXUS_BASE_URL must use https for a non-local host "
                "(the API key would be sent in cleartext over http)")
    for ch in base:
        if ord(ch) < 32 or ord(ch) == 127:
            return "NEXUS_BASE_URL contains a control character"
    return None


def _nexus_problems():
    problems = []
    bp = _base_url_problem()
    if bp:
        problems.append(bp)
    try:
        if not _api_key():
            problems.append("set NEXUS_API_KEY")
    except ValueError as e:
        problems.append(str(e))
    problems += _shared_problems("nexus")
    try:
        _timeout_s()
    except ValueError as e:
        problems.append(str(e))
    try:
        _max_attempts()
    except ValueError as e:
        problems.append(str(e))
    if _fallback_mode() == "invalid":
        problems.append("NEXUS_FALLBACK must be 'off' or 'mock' (got "
                        f"{_env('NEXUS_FALLBACK')!r})")
    return problems


def _missing_nexus_vars():
    missing = []
    if _base_url_problem():
        missing.append("NEXUS_BASE_URL")
    try:
        key_ok = bool(_api_key())
    except ValueError:
        key_ok = False
    if not key_ok:
        missing.append("NEXUS_API_KEY")
    try:
        models = _models("nexus")
    except ValueError:
        models = []
    if len(models) != 3 or len(set(models)) != 3:
        missing.append("NEXUS_MODELS")
    try:
        if not _escalation_model("nexus"):
            missing.append("NEXUS_ESCALATION_MODEL")
    except ValueError:
        missing.append("NEXUS_ESCALATION_MODEL")
    try:
        _timeout_s()
    except ValueError:
        missing.append("NEXUS_TIMEOUT_S")
    try:
        _max_attempts()
    except ValueError:
        missing.append("NEXUS_MAX_ATTEMPTS")
    if _fallback_mode() == "invalid":
        missing.append("NEXUS_FALLBACK")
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


class NexusCallError(Exception):
    """A Nexus call that produced no usable verdict.

    Carries the non-secret diagnostics the UI needs to say what to fix: a
    stable ``kind`` (auth / rate_limited / timeout / network / protocol /
    server / not_found / http), the HTTP ``status`` when there was one,
    whether a retry was possible, and the provider's own message. The API key
    is never part of this object.
    """

    def __init__(self, message, *, kind="unknown", status=None, attempts=1,
                 retryable=False, retry_after_s=None, detail="",
                 retry_after_clamped=False):
        super().__init__(message)
        self.kind = kind
        self.status = status
        self.attempts = attempts
        self.retryable = retryable
        self.retry_after_s = retry_after_s
        self.detail = detail
        self.retry_after_clamped = retry_after_clamped


def _status_kind(code):
    if code in (401, 403):
        return "auth"
    if code == 402:
        return "payment"
    if code == 404:
        return "not_found"
    if code == 429:
        return "rate_limited"
    if code in (408, 504):
        return "timeout"
    if code >= 500:
        return "server"
    return "http"


def _parse_retry_after(raw):
    """Retry-After in seconds, from the delta-seconds or HTTP-date form.

    Returns None when absent or unparseable; the caller then falls back to
    exponential backoff with jitter
    (docs.fireworks.ai/serverless/rate-limits: "honor Retry-After; if absent,
    retry with exponential backoff and jitter").
    """
    if raw is None:
        return None
    raw = str(raw).strip()
    if not raw:
        return None
    try:
        v = float(raw)
        return v if math.isfinite(v) and v >= 0 else None
    except (TypeError, ValueError):
        pass
    try:
        when = email.utils.parsedate_to_datetime(raw)
    except (TypeError, ValueError):
        return None
    if when is None:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return max(0.0, (when - datetime.now(timezone.utc)).total_seconds())


def _scrub_key(text, key):
    """Defense in depth: no error string may ever echo the bearer token."""
    if not key:
        return str(text)
    return str(text).replace(key, "[redacted]")


def _error_body_detail(err, key):
    """The provider's own non-secret message from an HTTPError body.

    A 401/429 body is the most useful thing to show ("invalid API key",
    "rate limit reached") and contains no credential — the Authorization
    header is request-side only. It is still scrubbed of any echoed token,
    reduced to the ``error.message`` string and truncated; the whole body is
    never kept.
    """
    try:
        raw = err.read(MAX_RESPONSE_BYTES)
    except Exception:
        return ""
    if not raw:
        return ""
    try:
        doc = json.loads(raw.decode("utf-8", "replace"))
    except Exception:
        return _scrub_key(re.sub(r"\s+", " ", raw.decode("utf-8", "replace").strip())[:200], key)
    if not isinstance(doc, dict):
        return ""
    e = doc.get("error")
    if isinstance(e, dict):
        msg = e.get("message") or e.get("code") or e.get("type") or ""
    elif isinstance(e, str):
        msg = e
    else:
        msg = doc.get("message") or ""
    return _scrub_key(re.sub(r"\s+", " ", str(msg))[:200], key)


def _backoff_s(attempt):
    """Exponential backoff with jitter for 0-based attempt N."""
    base = min(MAX_BACKOFF_S, BASE_BACKOFF_S * (2 ** attempt))
    return base + random.uniform(0, 0.25 * base)


def _request_url():
    base = _base_url().rstrip("/")
    # Accept a dashboard value pasted either as the OpenAI-compatible base
    # (.../v1) or as the full endpoint (.../v1/chat/completions): strip any
    # trailing endpoint suffix so the append below never doubles it (404).
    while base.endswith("/chat/completions"):
        base = base[: -len("/chat/completions")].rstrip("/")
    return base + "/chat/completions"


def _nexus_call(model, claim, extra=""):
    key = _api_key()
    if not key:
        raise NexusCallError("NEXUS_API_KEY is not set", kind="auth", retryable=False)
    url = _request_url()
    timeout = _timeout_s()
    max_attempts = _max_attempts()
    t0 = time.time()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler())
    d = None
    attempts_used = 0
    for attempt in range(max_attempts):
        attempts_used = attempt + 1
        body = json.dumps({"model": model, "temperature": 0.2,
            "messages": [{"role": "user", "content": PROMPT.format(claim=claim) + extra}]}).encode()
        req = urllib.request.Request(url, data=body, headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {key}",
            "User-Agent": "Mozilla/5.0 disagreement-engine"})
        try:
            with opener.open(req, timeout=timeout) as r:
                raw = r.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise NexusCallError(
                    f"Nexus response exceeded {MAX_RESPONSE_BYTES} bytes; refusing to parse",
                    kind="protocol", attempts=attempts_used)
            d = json.loads(raw)
            break
        except urllib.error.HTTPError as e:
            retryable = e.code in RETRY_STATUSES
            ra = _parse_retry_after(e.headers.get("Retry-After") if e.headers else None)
            clamped = ra is not None and ra > MAX_RETRY_AFTER_S
            detail = _error_body_detail(e, key)
            if clamped:
                # Reported on every path (retry or raise): a caller must be
                # able to see that the provider asked for a longer wait than
                # this client will ever sleep.
                detail = (detail + f"; retry-after {ra:g}s exceeds the "
                          f"{MAX_RETRY_AFTER_S:g}s cap").strip("; ")
            err = NexusCallError(
                _scrub_key(f"HTTP {e.code} {e.reason}".strip(), key),
                kind=_status_kind(e.code), status=e.code, attempts=attempts_used,
                retryable=retryable, retry_after_s=ra, detail=detail,
                retry_after_clamped=clamped)
            if not retryable or attempt == max_attempts - 1:
                raise err from None
            delay = min(ra, MAX_RETRY_AFTER_S) if ra is not None else _backoff_s(attempt)
            time.sleep(delay)
        except NexusCallError:
            raise
        except (socket.timeout, TimeoutError):
            # Per-attempt timeout: the model did not answer within
            # NEXUS_TIMEOUT_S. Same class as Fireworks 408/504, so it is
            # retried, then surfaced as a timeout error entry — never as an
            # uncertain verdict that looks like a model opinion.
            err = NexusCallError(
                f"timed out after {timeout:g}s", kind="timeout",
                attempts=attempts_used, retryable=True,
                detail="no response within NEXUS_TIMEOUT_S")
            if attempt == max_attempts - 1:
                raise err from None
            time.sleep(_backoff_s(attempt))
        except urllib.error.URLError as e:
            reason = e.reason
            if isinstance(reason, (socket.timeout, TimeoutError)):
                err = NexusCallError(
                    f"timed out after {timeout:g}s", kind="timeout",
                    attempts=attempts_used, retryable=True,
                    detail="connection timed out within NEXUS_TIMEOUT_S")
            else:
                err = NexusCallError(
                    _scrub_key(f"network error: {reason}", key), kind="network",
                    attempts=attempts_used, retryable=True,
                    detail=type(reason).__name__)
            if attempt == max_attempts - 1:
                raise err from None
            time.sleep(_backoff_s(attempt))
        except json.JSONDecodeError as e:
            # A 200 whose body is not JSON (HTML error page, proxy banner).
            raise NexusCallError(
                _scrub_key(f"Nexus response was not JSON: {e}", key),
                kind="protocol", attempts=attempts_used) from None
        except Exception as e:
            # Truncated body / closed connection / anything else transport
            # shaped: not retried, because the server may already have billed
            # the tokens for a partial answer.
            raise NexusCallError(
                _scrub_key(f"{type(e).__name__}: {e}", key), kind="network",
                attempts=attempts_used, retryable=False) from None
    if not isinstance(d, dict):
        raise NexusCallError("Nexus response was not a JSON object",
                             kind="protocol", attempts=attempts_used)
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
        raise NexusCallError("Nexus response missing choices[0].message.content",
                             kind="protocol", attempts=attempts_used)
    out = parse_verdict(content)
    out.update({"model": model, "routed_model": routed_model, "latency_ms": latency,
                "tokens_in": tin, "tokens_out": tout, "attempts": attempts_used,
                "cost_usd_est": estimate_cost(model, tin, tout),
                "mode": "nexus"})
    return out


def _error_entry(model, mode, e, t0):
    """The one shape every failed call takes: visible, labeled, no fake usage.

    No usable usage returned: tokens/cost stay null (shown "-"), never a
    fabricated 0 that would silently total as free (see ledger contract).
    ``error_kind``/``error_status`` are the stable fields the UI branches on;
    ``error`` stays the short human string and never contains the key.
    """
    kind = getattr(e, "kind", None) or "unknown"
    attempts = getattr(e, "attempts", None)
    if attempts is None:
        attempts = getattr(e, "_attempts", 1)
    return {"model": model, "routed_model": "not_returned", "verdict": "uncertain",
            "confidence": 0.0, "evidence": f"call failed ({kind})", "source_hint": "",
            "parse_ok": False, "attempts": attempts,
            "latency_ms": int((time.time() - t0) * 1000), "tokens_in": None,
            "tokens_out": None, "cost_usd_est": None, "mode": mode,
            "error": str(e)[:200], "error_kind": kind,
            "error_status": getattr(e, "status", None),
            "error_retryable": bool(getattr(e, "retryable", False)),
            "error_retry_after_s": getattr(e, "retry_after_s", None),
            "error_retry_after_clamped": bool(getattr(e, "retry_after_clamped", False)),
            "error_detail": (getattr(e, "detail", "") or "")[:200]}


def _call(model, claim, mode, extra=""):
    t0 = time.time()
    try:
        return _mock_call(model, claim) if mode == "mock" else _nexus_call(model, claim, extra)
    except Exception as e:  # one model dying must not kill the panel
        return _error_entry(model, mode, e, t0)


def panel_health(result):
    """Per-call failure summary. Pure function of a result: no env, no network.

    ``all_failed`` is what separates "one model was rate limited" from "there
    is no live verdict here at all" — the second must never be read as a
    unanimous uncertain panel.
    """
    entries = list(result.get("panel") or [])
    if result.get("escalation"):
        entries.append(result["escalation"])
    failed = [p for p in entries if p.get("parse_ok") is False or "error" in p]
    return {"calls": len(entries), "failed": len(failed), "ok": len(entries) - len(failed),
            "all_failed": bool(entries) and len(failed) == len(entries),
            "any_failed": bool(failed),
            "error_kinds": sorted({p.get("error_kind") or "unparsed" for p in failed}),
            "error_statuses": sorted({p["error_status"] for p in failed
                                      if p.get("error_status") is not None})}


def _ledger(entries, wall_ms):
    def _sum_or_none(key):
        return None if any(p.get(key) is None for p in entries) else sum(p[key] for p in entries)
    total_cost = _sum_or_none("cost_usd_est")
    return {"calls": len(entries),
            "total_latency_ms": wall_ms,
            "sum_call_latency_ms": sum(p["latency_ms"] for p in entries),
            "tokens_in": _sum_or_none("tokens_in"),
            "tokens_out": _sum_or_none("tokens_out"),
            "cost_usd_est": None if total_cost is None else round(total_cost, 6),
            "cost_is_estimated": True,
            "per_model": [{k: p.get(k) for k in
                ("model", "routed_model", "latency_ms", "tokens_in", "tokens_out",
                 "cost_usd_est", "attempts", "mode", "error", "error_kind",
                 "error_status", "fallback_from")}
                for p in entries]}


def _run_panel(claim, mode):
    models = _models(mode)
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
        escalation = _call(_escalation_model(mode), claim, mode, extra)
        if mode == "mock":  # mock adjudicator sides with a unique majority; on a 1-1-1 tie keep its own hash verdict
            escalation["confidence"] = 0.62
            escalation["evidence"] = "[mock] escalation weighs panel evidence; dissent kept below."
            if list(counts.values()).count(counts[top]) == 1:
                escalation["verdict"] = top
        final, confidence = escalation["verdict"], escalation["confidence"]
    entries = panel + ([escalation] if escalation else [])
    return {"claim": claim, "mode": mode, "panel": panel,
            "agreement": round(agreement, 2), "counts": counts,
            "parsed": f"{sum(1 for p in panel if p.get('parse_ok'))} of {len(panel)} parsed",
            "confidence_range": [min(p["confidence"] for p in panel),
                                 max(p["confidence"] for p in panel)] if panel else [0, 0],
            "evidence_label": "model-provided, not retrieved",
            "escalated": bool(escalation), "escalation": escalation,
            "final_verdict": final, "final_confidence": confidence,
            "dissent": dissent,
            "ledger": _ledger(entries, int((time.time() - t0) * 1000))}


def config_status():
    """Non-secret Nexus wiring status for UI/health. Never returns the key."""
    mode = _env_mode()
    nexus_problems = _nexus_problems()
    if mode == "mock":
        problems = _shared_problems("mock")
    elif mode == "nexus":
        problems = nexus_problems
    else:
        problems = [f"ENGINE_MODE must be 'mock' or 'nexus' (got {mode!r})"]
    try:
        timeout_s = _timeout_s()
    except ValueError:
        timeout_s = None
    try:
        max_attempts = _max_attempts()
    except ValueError:
        max_attempts = None
    return {"mode": mode,
            "nexus_base_url_set": bool(_base_url()),
            "nexus_key_set": bool(_env("NEXUS_API_KEY")),
            "panel_models": _models(mode) if mode in ("mock", "nexus") else [],
            "panel_models_source": _models_source(mode),
            "escalation_model": _escalation_model(mode) if mode in ("mock", "nexus") else "",
            "ready_for_nexus": not nexus_problems,
            "missing_nexus_vars": _missing_nexus_vars(),
            "config_problems": problems,
            # Labels and policy only — never a value. The base URL is a
            # boolean (a URL can embed a token) and the key is never present.
            "nexus_fallback": _fallback_mode(),
            "timeout_s": timeout_s,
            "retry_policy": {"max_attempts": max_attempts,
                             "retry_statuses": list(RETRY_STATUSES),
                             "honors_retry_after": True,
                             "max_retry_after_s": MAX_RETRY_AFTER_S,
                             "max_response_bytes": MAX_RESPONSE_BYTES}}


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
            if result.get("fallback_mode"):
                row["fallback_mode"] = result["fallback_mode"]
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
    ``cost_is_estimated`` is True until dashboard pricing is wired. A failed
    call keeps ``error_kind``/``error_status`` so a ledger reader can tell a
    failed call from a cheap one, and a fallback row keeps ``fallback_from``.
    """
    entries = list(result.get("panel") or [])
    if result.get("escalation"):
        entries.append(result["escalation"])
    rows = []
    for p in entries:
        row = {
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
        }
        if p.get("fallback_from"):
            row["fallback_from"] = p["fallback_from"]
        if p.get("error"):
            row["error_kind"] = p.get("error_kind")
            row["error_status"] = p.get("error_status")
        rows.append(row)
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


def _fallback_result(claim, failed):
    """Re-run the panel deterministically in mock mode after a Nexus failure.

    The result is a complete, internally consistent mock panel (so counts,
    final verdict and ledger all agree) that cannot be mistaken for a live
    one: ``mode`` stays ``"nexus"`` because that is what was requested,
    ``fallback_mode`` is ``"mock"``, every entry carries
    ``fallback_from: "nexus"``, and the original per-call errors survive in
    ``fallback_errors``.
    """
    result = _run_panel(claim, "mock")
    result["mode"] = "nexus"
    result["fallback_mode"] = "mock"
    result["fallback_errors"] = failed
    for p in list(result["panel"]) + ([result["escalation"]] if result.get("escalation") else []):
        p["fallback_from"] = "nexus"
        p["evidence"] = "[MOCK FALLBACK — not a live Nexus verdict] " + p["evidence"]
    result["ledger"]["per_model"] = [{k: p.get(k) for k in
        ("model", "routed_model", "latency_ms", "tokens_in", "tokens_out",
         "cost_usd_est", "attempts", "mode", "error", "error_kind",
         "error_status", "fallback_from")}
        for p in list(result["panel"]) + ([result["escalation"]] if result.get("escalation") else [])]
    result["fallback_reason"] = "; ".join(
        f"{f.get('model')}:{f.get('error_kind') or 'unparsed'}" for f in failed)
    return result


def run_panel(claim, mode=None):
    claim = _validate_claim(claim)
    mode = _validate_mode(mode)
    if mode == "nexus":
        problems = _nexus_problems()
        if problems:
            raise ValueError("Nexus mode is not configured: "
                             + "; ".join(problems) + ". See .env.example.")
    else:
        problems = _shared_problems("mock")
        if problems:
            raise ValueError("; ".join(problems) + ". See .env.example.")
    result = _run_panel(claim, mode)
    health = panel_health(result)
    if mode == "nexus" and health["any_failed"] and _fallback_mode() == "mock":
        entries = list(result["panel"]) + ([result["escalation"]] if result.get("escalation") else [])
        failed = [{"model": p.get("model"), "error": p.get("error"),
                   "error_kind": p.get("error_kind"), "error_status": p.get("error_status"),
                   "attempts": p.get("attempts"), "error_detail": p.get("error_detail")}
                  for p in entries if p.get("parse_ok") is False or "error" in p]
        result = _fallback_result(claim, failed)
        result["health"] = panel_health(result)
        result["health"]["nexus_failed"] = len(failed)
    else:
        result["health"] = health
    append_history(result)
    return result
