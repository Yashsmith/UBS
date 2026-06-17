"""CLI entry point for The Skeptic's Brief.

Examples:
  python run.py "Subhash Chandra Bose died in a plane crash"
  python run.py "..." --source-preferences web wikipedia --confidence-threshold 0.90 --max-loops 3
  python run.py "..." --interactive                 # enable human-in-the-loop prompt
  python run.py --replay <session_id>               # print a stored decision
  python run.py --input request.json                # full INPUT object
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from skeptic.audit import load_cached
from skeptic.config import load_config
from skeptic.graph import build_graph

DEFAULT_Q = "Did Subhas Chandra Bose die in the August 1945 plane crash in Taipei?"


def build_request(args) -> dict:
    if args.input:
        with open(args.input) as f:
            return json.load(f)
    overrides = {
        "confidence_threshold": args.confidence_threshold,
        "max_loops": args.max_loops,
        "max_sources_per_agent": args.top_k,
        "hil_enabled": args.hil_enabled,
        "interactive": args.interactive,
    }
    return {
        "session_id": args.session_id,
        "query": args.query,
        "domain": args.domain,
        "config": {k: v for k, v in overrides.items() if v is not None},
        "source_preferences": args.source_preferences,
    }


def main():
    ap = argparse.ArgumentParser(description="The Skeptic's Brief")
    ap.add_argument("query", nargs="?", default=DEFAULT_Q)
    ap.add_argument("--input", help="path to a full INPUT json object")
    ap.add_argument("--session-id", default=None)
    ap.add_argument("--domain", default="history")
    ap.add_argument("--source-preferences", nargs="+", default=None,
                    help="web wikipedia news fever hotpotqa all")
    ap.add_argument("--confidence-threshold", type=float, default=None)
    ap.add_argument("--max-loops", type=int, default=None)
    ap.add_argument("--top-k", type=int, default=None, help="max sources per agent")
    ap.add_argument("--hil-enabled", dest="hil_enabled", action="store_true", default=None)
    ap.add_argument("--no-hil", dest="hil_enabled", action="store_false")
    ap.add_argument("--interactive", action="store_true", default=None)
    ap.add_argument("--force", action="store_true", help="ignore idempotency cache")
    ap.add_argument("--replay", metavar="SESSION_ID", help="print a stored decision and exit")
    args = ap.parse_args()

    if args.replay:
        rec = load_cached(args.replay)
        print(json.dumps(rec, indent=2) if rec else f"no record for {args.replay}")
        return

    req = build_request(args)

    # map INPUT -> initial graph state
    cfg = load_config(req.get("config"))
    state_in = {
        "session_id": req.get("session_id"),
        "question": req.get("query"),
        "domain": req.get("domain", "history"),
        "config": req.get("config"),
        "backends": req.get("source_preferences") or cfg["source_preferences"],
    }

    # idempotency: if session_id resolves to a cached answer, short-circuit
    if not args.force and state_in["session_id"]:
        if cached := load_cached(state_in["session_id"]):
            print("[idempotent] returning cached decision; --force to re-run.\n", file=sys.stderr)
            print(json.dumps(cached, indent=2))
            return

    app = build_graph()
    final = app.invoke(state_in, config={"recursion_limit": 50})
    out = final["final_output"]
    print("\n" + json.dumps(out, indent=2))

    # auto-save every run's output + observability log into tests/
    tests_dir = os.path.join(os.path.dirname(__file__), "tests")
    os.makedirs(tests_dir, exist_ok=True)
    sid = out["session_id"]

    path = os.path.join(tests_dir, f"{sid}.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=2)

    log_path = os.path.join(tests_dir, f"{sid}.log")
    with open(log_path, "w") as f:
        f.write(f"QUERY: {out['query']}\nSESSION: {sid}\n")
        f.write(f"ANSWER: {out['answer']}  confidence={out['confidence']} ({out['confidence_label']})\n")
        f.write("DECISION PATH: " + " -> ".join(final.get("decision_path", [])) + "\n")
        f.write("\n==== LLM REASONING TRACES ====\n")
        for t in final.get("reasoning_trace", []):
            f.write(f"\n--- loop {t['loop']} | {t['agent']} ---\n")
            f.write(json.dumps(t["response"], indent=2, default=str) + "\n")

    print(f"\n[saved] {path}\n[saved] {log_path}", file=sys.stderr)


if __name__ == "__main__":
    main()
