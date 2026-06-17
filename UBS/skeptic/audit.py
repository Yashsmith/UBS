"""Async post-decision: structured, replayable audit trace + idempotency cache.

Layout (§14):
  audit/{session_id}/
    session_metadata.json
    loop_1/  {query_agent_sources, anti_query_agent_sources,
              supporting_reasoning, opposing_reasoning, evaluator_result}.json
    loop_2/ ...
    final_answer.json
"""
from __future__ import annotations

import json
import os

AUDIT_DIR = os.path.join(os.path.dirname(__file__), "..", "audit")


def _dir(session_id: str) -> str:
    return os.path.join(AUDIT_DIR, session_id)


def _write(path: str, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, indent=2, default=str)


def audit(state):
    """Graph node: persist the full, per-loop decision record."""
    base = _dir(state["session_id"])
    _write(os.path.join(base, "session_metadata.json"), {
        "session_id": state["session_id"], "query": state["question"],
        "domain": state.get("domain"), "config": state["config"],
        "backends": state["backends"], "loops_completed": state["iteration"],
        "decision_path": state.get("decision_path", []),
        "query_history": state.get("query_history", []),
    })
    for lg in state.get("loop_logs", []):
        d = os.path.join(base, f"loop_{lg['loop']}")
        _write(os.path.join(d, "query_agent_sources.json"), lg["pro_sources"])
        _write(os.path.join(d, "anti_query_agent_sources.json"), lg["con_sources"])
        _write(os.path.join(d, "supporting_reasoning.json"), lg["pro_argument"])
        _write(os.path.join(d, "opposing_reasoning.json"), lg["con_argument"])
        _write(os.path.join(d, "temporal_drift.json"), lg.get("temporal_report", {}))
        _write(os.path.join(d, "evaluator_result.json"), {
            "loop": lg["loop"], "winner": lg["winner"], "confidence": lg["confidence"],
            "verdict": lg["verdict"], "supporting_score": lg["supporting_score"],
            "opposing_score": lg["opposing_score"], "contradiction_flags": lg["contradiction_flags"],
        })
    # observability: full LLM reasoning traces, in call order
    _write(os.path.join(base, "reasoning_trace.json"), state.get("reasoning_trace", []))
    _write(os.path.join(base, "final_answer.json"), state.get("final_output", {}))
    return {}


def load_cached(session_id: str):
    """Idempotency / replay: return a prior final answer if one exists."""
    p = os.path.join(_dir(session_id), "final_answer.json")
    if os.path.exists(p):
        with open(p) as f:
            return json.load(f)
    return None
