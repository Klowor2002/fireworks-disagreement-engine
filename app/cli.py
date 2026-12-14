"""CLI: python3 cli.py "claim text" [--mode mock|nexus] ; --config ; --history"""
import argparse, json, sys
from engine import config_status, read_history, run_panel

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Disagreement Engine CLI")
    ap.add_argument("claim", nargs="?", help="claim to verdict")
    ap.add_argument("--mode", choices=["mock", "nexus"], default=None)
    ap.add_argument("--config", action="store_true", help="show non-secret Nexus wiring status")
    ap.add_argument("--history", action="store_true", help="show recent local run log")
    a = ap.parse_args()
    try:
        if a.config:
            print(json.dumps(config_status(), indent=2)); sys.exit(0)
        if a.history:
            print(json.dumps(read_history(), indent=2)); sys.exit(0)
        if not a.claim:
            ap.error("claim required (or --config / --history)")
        print(json.dumps(run_panel(a.claim, mode=a.mode), indent=2))
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr); sys.exit(2)
