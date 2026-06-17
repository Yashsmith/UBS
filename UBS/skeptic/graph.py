"""Wire the agents into a LangGraph state machine.

START → ingress → router ─┬─► retrieve_pro → advocate_pro ─┐
                          └─► retrieve_con → advocate_con ─┴─► evaluator
evaluator ─(conditional)─► accept→egress | loop→router | human→human_review→egress
egress → audit → END
"""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from . import nodes
from .audit import audit
from .state import SkepticState


def build_graph():
    g = StateGraph(SkepticState)

    g.add_node("ingress", nodes.ingress)
    g.add_node("router", nodes.router)
    g.add_node("retrieve_pro", nodes.retrieve_pro)
    g.add_node("retrieve_con", nodes.retrieve_con)
    g.add_node("advocate_pro", nodes.advocate_pro)
    g.add_node("advocate_con", nodes.advocate_con)
    g.add_node("temporal_drift", nodes.temporal_drift)
    g.add_node("evaluator", nodes.evaluator)
    g.add_node("human_review", nodes.human_review)
    g.add_node("egress", nodes.egress)
    g.add_node("audit", audit)

    g.add_edge(START, "ingress")
    g.add_edge("ingress", "router")

    # fan-out: query agent + antiquery agent in parallel
    g.add_edge("router", "retrieve_pro")
    g.add_edge("router", "retrieve_con")
    g.add_edge("retrieve_pro", "advocate_pro")
    g.add_edge("retrieve_con", "advocate_con")

    # join: Temporal Drift Agent waits for both advocates, then feeds the Evaluator
    g.add_edge("advocate_pro", "temporal_drift")
    g.add_edge("advocate_con", "temporal_drift")
    g.add_edge("temporal_drift", "evaluator")

    # decision: accept / loop / escalate
    g.add_conditional_edges(
        "evaluator", nodes.route_after_eval,
        {"accept": "egress", "loop": "router", "human": "human_review"},
    )
    g.add_edge("human_review", "egress")
    g.add_edge("egress", "audit")
    g.add_edge("audit", END)

    return g.compile()
