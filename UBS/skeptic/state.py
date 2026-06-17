"""The shared graph state — the message bus passed between all agents.

Parallel branches (pro vs. con) only ever write DISJOINT keys (pro_* vs con_*),
so LangGraph merges them without a custom reducer. Sequential nodes own the
shared bookkeeping keys (iteration, decision_path, loop_logs, ...).
"""
from __future__ import annotations

import operator
from typing import Annotated, List, Optional, TypedDict


class SkepticState(TypedDict, total=False):
    # ---- ingress (INPUT) ----
    session_id: str
    question: str
    domain: str
    config: dict                 # merged config.yaml + per-request overrides
    backends: List[str]          # from source_preferences
    started_at: float

    # ---- router ----
    iteration: int
    claim: str
    anticlaim: str
    pro_queries: List[str]
    con_queries: List[str]
    query_history: List[dict]

    # ---- retrieval (disjoint keys -> safe parallel writes) ----
    pro_sources: List[dict]      # ACCEPT + FLAG (enter debate)
    con_sources: List[dict]
    pro_discarded: List[dict]    # DISCARD (kept for audit only)
    con_discarded: List[dict]

    # ---- debate ----
    pro_argument: dict
    con_argument: dict

    # ---- temporal drift ----
    temporal_report: dict

    # ---- evaluator ----
    winner: str                  # SUPPORTING | OPPOSING | NONE
    confidence: float            # 0.0-1.0
    confidence_label: str
    verdict: str                 # CONFIDENT | LEANING_* | INSUFFICIENT_EVIDENCE | GENUINELY_AMBIGUOUS
    supporting_score: float
    opposing_score: float
    contradiction_flags: list
    uncertainties: list
    evidence_map: list
    recommendation: str

    # ---- observability ----
    # full LLM responses, in call order; reducer lets parallel branches both append
    reasoning_trace: Annotated[List[dict], operator.add]

    # ---- bookkeeping / control ----
    loop_logs: List[dict]
    best_confidence: float
    decision_path: List[str]
    needs_human: bool
    human_decision: Optional[dict]
    final_output: dict
