"""Calibration claim set + report: measured disagreement vs expected, not anecdotes.

Stdlib only. Runs the fixed 16-claim calibration set (docs/CALIBRATION-CLAIMS.md
is the human-synced copy) against a local server and reports, per claim, the
EXPECTED panel-pattern class vs the OBSERVED one, plus split / escalation /
consensus rates on both sides.

Classes (panel pattern, mutually exclusive — not ground-truth labels):
  supported   3 supported            (consensus, agreement 1.0, no escalation)
  refuted     3 refuted              (consensus, agreement 1.0, no escalation)
  split       agreement < 1.0, no supported+refuted conflict (no escalation)
  escalated   supported AND refuted both present (escalation fires)
A 3-uncertain panel classifies as "uncertain" (outside the expected classes).

Expectations are DETERMINISTIC IN MOCK MODE ONLY: the mock panel is
hash-seeded by (claim|model), so every expected class/final/counts below is
reproduced exactly on every mock run, on any machine. In nexus mode the same
expectations are the mock-derived baseline: deviations are the live
measurement judges want to see, reported as DEVIATIONS, and fail the run
only with --strict. One exception in every mode: a claim whose panel or
adjudicator call failed/unparsed (engine error entry, parse_ok=false —
e.g. an expired key turns every provider call into an uncertain fallback)
is never a measurement. It is recorded as an error claim, excluded from
the observed rates, and exits 1 regardless of --strict.

Commands:
    python3 scripts/calibration.py                     # spawn mock server (default)
    python3 scripts/calibration.py --mode mock --json out.json
    python3 scripts/calibration.py --mode nexus --base-url http://127.0.0.1:8090
    python3 scripts/calibration.py --mode nexus --strict   # live deviations also exit 1

With --base-url the server's /api/config mode must agree with an explicit
--mode, and a nexus-but-not-ready server exits 2 — same guards as
scripts/rehearsal.py, whose HTTP/spawn helpers are reused here.
Exit codes: 0 = all answered and (in mock, or with --strict) every claim
matches its expectation; 1 = a claim errored (HTTP error, or any
panel/adjudicator entry with error/unparsed output — always, in every
mode), or a mismatch under strict semantics; 2 = setup error (no report
emitted).
"""
import argparse, json, os, subprocess, sys, tempfile, time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rehearsal  # same-directory harness: _http/_free_port/_wait_for_health/_claim_cell

VERDICTS = ("supported", "refuted", "uncertain")
CLASSES = ("supported", "refuted", "split", "escalated")

# (claim, expected class, expected final verdict, expected panel counts S/R/U).
# Escalated is derived (S>0 and R>0) — never stored separately, so the spec
# cannot contradict itself. Keep in sync with docs/CALIBRATION-CLAIMS.md
# (enforced by tests/test_calibration.py).
CALIBRATION_CLAIMS = [
    # supported consensus (3/0/0)
    ("The Sahara is a large desert in Africa.", "supported", "supported", (3, 0, 0)),
    ("The periodic table organizes chemical elements.", "supported", "supported", (3, 0, 0)),
    ("Bangkok adalah ibu kota Thailand.", "supported", "supported", (3, 0, 0)),
    ("Santiago adalah ibu kota Chile.", "supported", "supported", (3, 0, 0)),
    # refuted consensus (0/3/0)
    ("Brazilia is the capital of Australia.", "refuted", "refuted", (0, 3, 0)),
    ("Buenos Aires is the capital of the Czech Republic.", "refuted", "refuted", (0, 3, 0)),
    ("Ankara adalah ibu kota Peru.", "refuted", "refuted", (0, 3, 0)),
    ("Manusia hanya menggunakan sepuluh persen otaknya.", "refuted", "refuted", (0, 3, 0)),
    # split, no escalation (2+1 with an uncertain dissent)
    ("Humans have 206 bones in the adult skeleton.", "split", "supported", (2, 0, 1)),
    ("Goldfish have a three-second memory.", "split", "refuted", (0, 2, 1)),
    ("Bali adalah sebuah pulau di Indonesia.", "split", "supported", (2, 0, 1)),
    ("Multitasking membuat manusia lebih produktif dalam semua tugas.", "split", "refuted", (0, 2, 1)),
    # escalated (supported+refuted conflict; last one is the 1-1-1 tie path)
    ("The Eiffel Tower was completed in 1889.", "escalated", "supported", (2, 1, 0)),
    ("Water boils at 100 degrees Celsius at sea level.", "escalated", "supported", (2, 1, 0)),
    ("Minum air es setelah makan membuat lemak membeku di perut.", "escalated", "refuted", (1, 2, 0)),
    ("Kopi membuat tubuh dehidrasi lebih banyak daripada cairan yang diminum.", "escalated", "uncertain", (1, 1, 1)),
]


def counts_dict(sru):
    return {"supported": int(sru[0]), "refuted": int(sru[1]), "uncertain": int(sru[2])}


def classify_counts(counts, escalated):
    """Panel-pattern class from panel counts + escalation flag (see module docstring)."""
    s, r, u = (counts.get(v, 0) for v in VERDICTS)
    if s == 3:
        return "supported"
    if r == 3:
        return "refuted"
    if u == 3:
        return "uncertain"
    if escalated:
        return "escalated"
    return "split"


def spec_expected(spec):
    claim, expected_class, expected_final, sru = spec
    counts = counts_dict(sru)
    return {
        "expected_class": expected_class,
        "expected_final": expected_final,
        "expected_counts": counts,
        "expected_escalated": counts["supported"] > 0 and counts["refuted"] > 0,
        "expected_agreement": round(max(counts.values()) / 3, 2) if counts else 0,
    }


def validate_specs(specs=CALIBRATION_CLAIMS):
    """Raise ValueError if the embedded expectations contradict themselves."""
    claims = [s[0] for s in specs]
    if len(claims) < 12:
        raise ValueError(f"calibration set needs >= 12 claims (got {len(claims)})")
    if len(set(claims)) != len(claims):
        raise ValueError("calibration claims must be unique")
    per_class = {c: 0 for c in CLASSES}
    for spec in specs:
        claim, expected_class, expected_final, sru = spec
        if expected_class not in CLASSES:
            raise ValueError(f"{claim!r}: unknown class {expected_class!r}")
        if expected_final not in VERDICTS:
            raise ValueError(f"{claim!r}: unknown final verdict {expected_final!r}")
        if len(sru) != 3 or sum(sru) != 3 or any((not isinstance(x, int)) or x < 0 for x in sru):
            raise ValueError(f"{claim!r}: counts must be 3 non-negative ints (got {sru!r})")
        exp = spec_expected(spec)
        if classify_counts(exp["expected_counts"], exp["expected_escalated"]) != expected_class:
            raise ValueError(f"{claim!r}: counts {sru} do not classify as {expected_class!r}")
        per_class[expected_class] += 1
    thin = [c for c, n in per_class.items() if n < 3]
    if thin:
        raise ValueError(f"calibration set needs >= 3 claims per class (thin: {thin})")
    return per_class


def expected_rates(specs=CALIBRATION_CLAIMS):
    total = len(specs)
    split = sum(1 for s in specs if max(s[3]) < 3)
    escalated = sum(1 for s in specs if s[3][0] > 0 and s[3][1] > 0)
    return {
        "total": total,
        "split": (split, split / total if total else 0),
        "escalation": (escalated, escalated / total if total else 0),
        "consensus": (total - split, (total - split) / total if total else 0),
    }


def build_record(spec, response):
    """One expected-vs-observed record from a /api/verdict response dict.

    Failed calls are not measurements: engine._call turns a provider
    rejection into an uncertain/verdict entry with parse_ok=false and an
    "error" key, and the server still returns HTTP 200. Any such entry —
    panel or fired adjudicator, same failed-entry definition as
    scripts/nexus_smoke.py — makes the whole claim an error record
    ("error" key, match=false), so compute_rates excludes it from the
    observed denominators and main() exits 1 in every mode.
    """
    claim, _, _, _ = spec
    exp = spec_expected(spec)
    panel = response.get("panel") or []
    entries = list(panel) + ([response["escalation"]] if response.get("escalation") else [])
    # A mock-fallback entry is a live failure by definition (NEXUS_FALLBACK=mock
    # replaced a failed call with an offline verdict), so it is an error here.
    failed = [p for p in entries
              if not p.get("parse_ok") or "error" in p or p.get("fallback_from")]
    counts = response.get("counts") or {}
    # /api/verdict answers 502 when every call failed: that payload is an
    # error record, never a measurement, even if its counts happen to look
    # like the expected class (three uncertain fallbacks read as agreement
    # 1.0). Record the per-call failures so the table names the cause.
    if response.get("_http_status") == 502:
        counts = {"supported": 0, "refuted": 0, "uncertain": 0}
        for p in panel:
            if p.get("verdict") in counts:
                counts[p["verdict"]] += 1
    if sum(counts.get(v, 0) for v in VERDICTS) != 3 and len(panel) == 3:
        counts = {v: sum(1 for p in panel if p.get("verdict") == v) for v in VERDICTS}
    escalated = bool(response.get("escalated"))
    observed_class = classify_counts(counts, escalated)
    final = response.get("final_verdict")
    match = (
        bool(entries)
        and not failed
        and observed_class == exp["expected_class"]
        and final == exp["expected_final"]
        and escalated == exp["expected_escalated"]
        and counts == exp["expected_counts"]
    )
    record = {
        "claim": response.get("claim", claim),
        **exp,
        "observed_class": observed_class,
        "verdict": final,
        "agreement": response.get("agreement"),
        "counts": counts,
        "escalated": escalated,
        "match": match,
        "mode": response.get("mode"),
        "panel": [{"model": p.get("model"), "verdict": p.get("verdict"),
                   "confidence": p.get("confidence")} for p in panel],
        "ledger_rows": [
            {"model": p.get("model"),
             "routed_model": p.get("routed_model") or "not_returned",
             "mode": p.get("mode", response.get("mode")),
             "verdict": p.get("verdict"),
             "latency_ms": p.get("latency_ms"),
             "tokens_in": p.get("tokens_in"),
             "tokens_out": p.get("tokens_out"),
             "attempts": p.get("attempts"),
             "cost_usd_est": p.get("cost_usd_est"),
             "cost_is_estimated": True}
            for p in entries],
        "failed_entries": [
            {"model": p.get("model"), "verdict": p.get("verdict"),
             "parse_ok": p.get("parse_ok"), "error": p.get("error")}
            for p in failed],
    }
    if failed or not entries:
        if entries:
            detail = "; ".join(
                f"{p.get('model', '?')}={p.get('error') or 'unparsed reply'}" for p in failed)
            detail = detail.replace("|", "/").replace("\n", " ").replace("\r", " ")[:240]
            prefix = ("HTTP 502 no live verdict: " if response.get("_http_status") == 502 else "")
            record["error"] = f"{prefix}{len(failed)}/{len(entries)} calls failed (error/unparsed): {detail}"
        else:
            record["error"] = "no panel entries returned (error/unparsed)"
    return record


def compute_rates(records, specs=CALIBRATION_CLAIMS):
    """Observed vs expected split/escalation/consensus rates + per-class matches.

    Observed rates use answered records as the denominator; expected rates
    use the full spec set. In a full mock pass both denominators are len(specs).
    """
    answered = [r for r in records if "error" not in r]
    n = len(answered)
    exp = expected_rates(specs)

    def rate(k, total):
        return (k, k / total if total else 0)

    per_class = {}
    for cls in CLASSES:
        subset = [r for r in answered if r.get("expected_class") == cls]
        per_class[cls] = (sum(1 for r in subset if r.get("match")), len(subset))
    return {
        "answered": n,
        "expected_total": exp["total"],
        "split_observed": rate(sum(1 for r in answered if (r.get("agreement") or 1) < 1.0), n),
        "split_expected": exp["split"],
        "escalation_observed": rate(sum(1 for r in answered if r.get("escalated")), n),
        "escalation_expected": exp["escalation"],
        "consensus_observed": rate(sum(1 for r in answered if r.get("agreement") == 1.0), n),
        "consensus_expected": exp["consensus"],
        "matches": sum(1 for r in answered if r.get("match")),
        "per_class": per_class,
    }


def format_report(records, config, base_url, started_iso, elapsed_s=None):
    mode_raw = (config or {}).get("mode", "?")
    mode = str(mode_raw).upper()
    rates = compute_rates(records)
    lines = [
        "# Calibration report — expected vs observed panel patterns",
        "",
        f"- Mode: **{mode}**" + (" — deterministic mock expectations (hash-seeded) are a hard gate"
                                 if mode_raw == "mock" else " — live measurement vs mock-derived expectations"
                                 if mode_raw == "nexus" else " — unknown, treat results as unlabeled"),
        f"- Panel: {', '.join((config or {}).get('panel_models') or [])}"
        f" · escalation: {(config or {}).get('escalation_model', '?')}",
        f"- Server: {base_url} · started (UTC): {started_iso} · claims: {len(CALIBRATION_CLAIMS)}"
        + (f" · elapsed: {elapsed_s:.2f}s" if elapsed_s is not None else ""),
        "",
        "| # | Claim | Expected class → final | Observed class → final | Panel S/R/U | Esc | Match |",
        "|---|-------|--------------------------|------------------------|-------------|-----|-------|",
    ]
    for i, rec in enumerate(records, 1):
        if "error" in rec:
            err = str(rec["error"]).replace("|", "/").replace("\n", " ").replace("\r", " ")
            lines.append(f"| {i} | {rehearsal._claim_cell(rec['claim'], 56)} | {rec.get('expected_class', '?')} → {rec.get('expected_final', '?')} | ERROR: {err} | — | — | no |")
            continue
        c = rec.get("counts") or {}
        panel_counts = f"{c.get('supported', '?')}/{c.get('refuted', '?')}/{c.get('uncertain', '?')}"
        lines.append(
            f"| {i} | {rehearsal._claim_cell(rec['claim'], 56)} "
            f"| {rec.get('expected_class')} → {rec.get('expected_final')} "
            f"| {rec.get('observed_class')} → {rec.get('verdict')} "
            f"| {panel_counts} | {'yes' if rec.get('escalated') else 'no'} "
            f"| {'yes' if rec.get('match') else 'NO'} |")

    lines += [
        "",
        f"Matches: {rates['matches']}/{rates['answered']} answered claims match class + final + counts + escalation exactly",
        "",
        "| Rate | Observed | Expected (mock baseline) |",
        "|------|----------|--------------------------|",
        f"| Split rate (agreement < 1.0) | {rates['split_observed'][0]}/{rates['answered']} ({rates['split_observed'][1]:.2f}) | {rates['split_expected'][0]}/{rates['expected_total']} ({rates['split_expected'][1]:.2f}) |",
        f"| Escalation rate | {rates['escalation_observed'][0]}/{rates['answered']} ({rates['escalation_observed'][1]:.2f}) | {rates['escalation_expected'][0]}/{rates['expected_total']} ({rates['escalation_expected'][1]:.2f}) |",
        f"| Consensus rate (agreement 1.0) | {rates['consensus_observed'][0]}/{rates['answered']} ({rates['consensus_observed'][1]:.2f}) | {rates['consensus_expected'][0]}/{rates['expected_total']} ({rates['consensus_expected'][1]:.2f}) |",
        "",
        "Per-class matches (expected class): "
        + " · ".join(f"{cls} {rates['per_class'][cls][0]}/{rates['per_class'][cls][1]}" for cls in CLASSES),
    ]
    if mode_raw == "mock":
        lines.append("Mock expectations are hash-seeded panel patterns, not ground-truth labels and "
                     "not a measured Nexus split rate. Any mismatch here is a mock-determinism regression.")
    elif mode_raw == "nexus":
        lines.append("Live deviations from these mock-derived expectations are measurements, not "
                     "failures, unless --strict was passed. Claims with failed/unparsed calls are "
                     "errors (above): excluded from observed rates and exit 1 regardless of "
                     "--strict — fix wiring/credentials and re-run. Never quote mock rates as "
                     "Nexus behavior.")
    return "\n".join(lines) + "\n"


def run_claims(base_url):
    """POST every calibration claim; returns (records, failures). Never raises
    on a single bad claim — the record carries the error and the run continues."""
    records, failures = [], 0
    for spec in CALIBRATION_CLAIMS:
        claim = spec[0]
        try:
            r = rehearsal._http("POST", base_url + "/api/verdict", {"claim": claim},
                                timeout=rehearsal._REQUEST_TIMEOUT_S)
        except Exception as e:
            failures += 1
            exp = spec_expected(spec)
            records.append({"claim": claim, **exp, "error": f"{type(e).__name__}: {e}", "match": False})
            continue
        record = build_record(spec, r)
        if "error" in record:
            # Provider/parse failures inside a 200 response are claim
            # errors, not live measurements (see build_record docstring).
            failures += 1
        records.append(record)
    return records, failures


def main(argv=None):
    ap = argparse.ArgumentParser(description="Disagreement Engine calibration report (stdlib only)")
    ap.add_argument("--mode", choices=["mock", "nexus"], default=None,
                    help="default: mock when spawning, server's own mode with --base-url")
    ap.add_argument("--base-url", default=None,
                    help="reuse an already-running server instead of spawning one")
    ap.add_argument("--port", type=int, default=None, help="port for the spawned server")
    ap.add_argument("--history", default=None,
                    help="ENGINE_HISTORY path for the spawned server (default: temp file)")
    ap.add_argument("--strict", action="store_true",
                    help="nexus mode: exit 1 on any deviation from mock expectations (mock is always strict)")
    ap.add_argument("--out", default=None, help="also write the human report to this path")
    ap.add_argument("--json", dest="json_out", default=None, help="write full per-claim records as JSON")
    a = ap.parse_args(argv)

    try:
        validate_specs()
    except ValueError as e:
        print(f"error: invalid calibration spec: {e}", file=sys.stderr)
        return 2

    repo_app = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app")
    started_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    proc = None
    tmp_history = None
    try:
        if a.base_url:
            base_url = a.base_url.rstrip("/")
            try:
                config = rehearsal._http("GET", base_url + "/api/config", timeout=10)
            except Exception as e:
                print(f"error: cannot read {base_url}/api/config ({type(e).__name__}: {e})",
                      file=sys.stderr)
                return 2
            if a.mode and config.get("mode") != a.mode:
                print(f"error: --mode {a.mode} disagrees with server mode "
                      f"{config.get('mode')!r} at {base_url}; refusing to emit a mislabeled report",
                      file=sys.stderr)
                return 2
            if config.get("mode") not in ("mock", "nexus"):
                print(f"error: server mode {config.get('mode')!r} is not mock/nexus; "
                      "refusing to emit an unlabeled calibration report", file=sys.stderr)
                return 2
            if config.get("mode") == "nexus" and not config.get("ready_for_nexus"):
                print("error: server mode is nexus but Nexus is not configured "
                      f"(missing: {', '.join(config.get('missing_nexus_vars') or [])}); "
                      "refusing to emit a mislabeled report", file=sys.stderr)
                return 2
            if config.get("mode") == "nexus" and config.get("nexus_fallback") == "mock":
                print("error: server mode is nexus with NEXUS_FALLBACK=mock; a failed call "
                      "would be replaced by an offline mock verdict, so this harness refuses "
                      "to emit a report that could read as a live measurement", file=sys.stderr)
                return 2
        else:
            mode = a.mode or "mock"
            port = a.port or rehearsal._free_port()
            base_url = f"http://127.0.0.1:{port}"
            env = dict(os.environ, ENGINE_MODE=mode, PORT=str(port))
            if a.history:
                env["ENGINE_HISTORY"] = a.history
            else:
                fd, tmp_history = tempfile.mkstemp(prefix=f"calibration-history-{mode}-", suffix=".jsonl")
                os.close(fd)
                env["ENGINE_HISTORY"] = tmp_history
            proc = subprocess.Popen(
                [sys.executable, "server.py"], cwd=repo_app, env=env,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                rehearsal._wait_for_health(base_url, proc)
                config = rehearsal._http("GET", base_url + "/api/config", timeout=10)
            except Exception as e:
                print(f"error: spawned server unusable ({type(e).__name__}: {e})", file=sys.stderr)
                return 2
            if config.get("mode") != mode:
                print(f"error: spawned server reports mode {config.get('mode')!r}, expected {mode!r}",
                      file=sys.stderr)
                return 2
            if mode == "nexus" and not config.get("ready_for_nexus"):
                print("error: spawned server mode is nexus but Nexus is not configured "
                      f"(missing: {', '.join(config.get('missing_nexus_vars') or [])}); "
                      "refusing to emit a mislabeled report", file=sys.stderr)
                return 2
            if mode == "nexus" and config.get("nexus_fallback") == "mock":
                print("error: spawned server mode is nexus with NEXUS_FALLBACK=mock; "
                      "refusing to emit a report that could read as a live measurement",
                      file=sys.stderr)
                return 2
        t0 = time.time()
        records, failures = run_claims(base_url)
        elapsed_s = time.time() - t0
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
        if tmp_history and os.path.exists(tmp_history):
            os.unlink(tmp_history)

    report = format_report(records, config, base_url, started_iso, elapsed_s=elapsed_s)
    sys.stdout.write(report)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(report)
    if a.json_out:
        with open(a.json_out, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2, ensure_ascii=False)
            f.write("\n")
    mode = config.get("mode")
    mismatches = sum(1 for r in records if "error" not in r and not r.get("match"))
    strict = a.strict or mode == "mock"
    if failures or (strict and mismatches):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
