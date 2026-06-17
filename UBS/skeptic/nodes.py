"""Graph nodes — one function per agent / step."""
from __future__ import annotations

import hashlib
import json
import sys
import time

from . import corpus, credibility, prompts
from .config import load_config
from .llm import call_structured
from .models import Argument, Evaluation, Reformulation, TemporalReport


def log(msg: str):
    print(msg, file=sys.stderr)


def _trace(agent: str, loop: int, response_obj) -> list[dict]:
    """Capture a full LLM response as an observability reasoning trace."""
    dump = response_obj.model_dump() if hasattr(response_obj, "model_dump") else response_obj
    log(f"[trace] loop={loop} agent={agent} :: {json.dumps(dump, default=str)[:400]}")
    return [{"loop": loop, "agent": agent, "response": dump}]


def _fmt_sources(sources: list[dict]) -> str:
    if not sources:
        return "(no sources)"
    out = []
    for s in sources:
        out.append(
            f"[{s['id']}] {s['title']} ({s.get('source_type_label', s.get('origin','?'))}) "
            f"| credibility={s.get('credibility_score','?')} tier={s.get('credibility_tier','?')} "
            f"relevance={s.get('relevance','?')} flags={s.get('bias_flags',[])}\n"
            f"  {s['text'][:600]}"
        )
    return "\n\n".join(out)


def _confidence_label(c: float) -> str:
    if c >= 0.85:
        return "HIGH"
    if c >= 0.70:
        return "MEDIUM"
    return "LOW"


# --------------------------------------------------------------------------- #
def ingress(state):
    q = (state.get("question") or "").strip()
    if not q:
        raise ValueError("ingress: empty query")
    if len(q) > 512:
        raise ValueError("ingress: query exceeds 512 chars")
    domain = state.get("domain", "history")
    if domain != "history":
        raise ValueError(f"ingress: unsupported domain '{domain}'")

    cfg = load_config(state.get("config"))
    backends = state.get("backends") or cfg["source_preferences"]
    sid = state.get("session_id") or "sess_" + hashlib.sha256(
        f"{q}|{json.dumps(cfg, sort_keys=True, default=str)}|{backends}".encode()
    ).hexdigest()[:16]
    log(f"[ingress] session={sid} domain={domain} backends={backends} threshold={cfg['confidence_threshold']}")
    return {
        "session_id": sid, "question": q, "domain": domain, "config": cfg,
        "backends": backends, "started_at": time.time(),
        "iteration": 0, "query_history": [],
        "pro_sources": [], "con_sources": [], "pro_discarded": [], "con_discarded": [],
        "loop_logs": [], "best_confidence": 0.0, "reasoning_trace": [],
        "decision_path": ["ingress"],
    }


def router(state):
    it = state.get("iteration", 0) + 1
    history = state.get("query_history", [])
    log(f"[router] iteration {it}")
    r: Reformulation = call_structured(
        Reformulation, prompts.ROUTER_SYS,
        prompts.ROUTER_HUMAN.format(
            question=state["question"], iteration=it,
            history=json.dumps(history[-2:]) if history else "none",
        ),
    )
    return {
        "iteration": it, "claim": r.claim, "anticlaim": r.anticlaim,
        "pro_queries": r.pro_queries, "con_queries": r.con_queries,
        "query_history": history + [{"iteration": it, "pro": r.pro_queries, "con": r.con_queries}],
        "reasoning_trace": _trace("router", it, r),
        "decision_path": state.get("decision_path", []) + [f"router#{it}"],
    }


def _retrieve(state, side):
    cfg = state["config"]
    it = state["iteration"]
    k = cfg["max_sources_per_agent"]
    min_cred = cfg["loop_relax"].get(it, cfg["min_credibility_score"])  # diversify: relax on later loops
    queries = state["pro_queries"] if side == "pro" else state["con_queries"]
    existing = state.get(f"{side}_sources", [])
    discarded = state.get(f"{side}_discarded", [])
    seen = {s["id"] for s in existing} | {s["id"] for s in discarded}
    log(f"[retrieve_{side}] iter={it} k={k} min_cred={min_cred}")

    fresh = corpus.search(queries, state["backends"], k, exclude_ids=seen, log=log)
    accepted, dropped = [], []
    for s in fresh:
        credibility.score_source(state["question"], s, cfg["credibility_weights"])
        tier = credibility.assign_tier(s, min_cred, cfg["flag_credibility_below"], cfg["min_relevance_score"])
        (dropped if tier == "DISCARD" else accepted).append(s)
    log(f"[retrieve_{side}] accepted={len(accepted)} discarded={len(dropped)}")
    return {f"{side}_sources": existing + accepted, f"{side}_discarded": discarded + dropped}


def retrieve_pro(state):
    return _retrieve(state, "pro")


def retrieve_con(state):
    return _retrieve(state, "con")


def _advocate(state, side):
    role, stance = ("Supporting", "for") if side == "pro" else ("Opposing", "against")
    sources = state.get(f"{side}_sources", [])
    log(f"[advocate_{side}] {len(sources)} sources")
    if not sources:
        empty = Argument(stance=stance, thesis="No usable sources for this side.",
                         steps=[], overall_strength="LOW", self_confidence=0.0,
                         uncertainties=["No credible, relevant sources retrieved."], evidence_gaps=["everything"])
        return {f"{side}_argument": empty.model_dump(),
                "reasoning_trace": _trace(f"advocate_{side}", state["iteration"], empty)}
    arg: Argument = call_structured(
        Argument,
        prompts.ADVOCATE_SYS.format(role=role, stance=stance, claim=state["claim"]),
        prompts.ADVOCATE_HUMAN.format(sources=_fmt_sources(sources)),
    )
    return {f"{side}_argument": arg.model_dump(),
            "reasoning_trace": _trace(f"advocate_{side}", state["iteration"], arg)}


def advocate_pro(state):
    return _advocate(state, "pro")


def advocate_con(state):
    return _advocate(state, "con")


def temporal_drift(state):
    """Map evidence onto a timeline and detect consensus shifts (runs before the Evaluator)."""
    all_sources = state.get("pro_sources", []) + state.get("con_sources", [])
    if not all_sources:
        report = {"timeline": [], "eras": [], "drift_detected": False,
                  "drift_summary": "No sources to place on a timeline.",
                  "latest_era": "none", "latest_era_stance": "none"}
    else:
        tr: TemporalReport = call_structured(
            TemporalReport, prompts.TEMPORAL_SYS,
            prompts.TEMPORAL_HUMAN.format(
                question=state["question"], claim=state["claim"],
                sources=_fmt_sources(all_sources),
            ),
        )
        report = tr.model_dump()
    log(f"[temporal_drift] drift={report['drift_detected']} latest_era={report['latest_era']} "
        f"latest_stance={report['latest_era_stance']}")
    return {"temporal_report": report,
            "reasoning_trace": _trace("temporal_drift", state["iteration"], report),
            "decision_path": state.get("decision_path", []) + [f"temporal_drift#{state['iteration']}"]}


def evaluator(state):
    cfg = state["config"]
    pro_arg = state.get("pro_argument", {})
    con_arg = state.get("con_argument", {})
    tr = state.get("temporal_report", {})
    all_sources = state.get("pro_sources", []) + state.get("con_sources", [])
    log("[evaluator] judging")

    e: Evaluation = call_structured(
        Evaluation, prompts.EVALUATOR_SYS,
        prompts.EVALUATOR_HUMAN.format(
            question=state["question"], claim=state["claim"],
            pro=json.dumps(pro_arg, indent=2), con=json.dumps(con_arg, indent=2),
            temporal=json.dumps(tr, indent=2),
            sources=_fmt_sources(all_sources),
        ),
    )

    # ---- deterministic confidence formula (§Evaluator) ----
    sup, opp = e.supporting_score, e.opposing_score
    delta = sup - opp
    winner = "SUPPORTING" if delta >= 0 else "OPPOSING"
    base = 0.5 + abs(delta) / 2.0                       # decisiveness in [0.5, 1.0]
    coverage_bonus = 0.10 if e.coverage == "ADDRESSED" else -0.15

    ns_pro, ns_con = len(state.get("pro_sources", [])), len(state.get("con_sources", []))
    asym = 0.0
    if winner == "SUPPORTING" and ns_pro >= 3 * max(ns_con, 1):
        asym = 0.10
    if winner == "OPPOSING" and ns_con >= 3 * max(ns_pro, 1):
        asym = 0.10

    n_unc = len(pro_arg.get("uncertainties", [])) + len(con_arg.get("uncertainties", []))
    uncertainty_penalty = 0.03 * n_unc
    overclaim_penalty = 0.10 if e.overclaiming_detected else 0.0

    # temporal drift: if the most recent reliable evidence diverges from the leaning side,
    # the static consensus is less trustworthy -> reduce confidence.
    temporal_penalty = 0.0
    if tr.get("drift_detected"):
        winner_stance = "supports" if winner == "SUPPORTING" else "refutes"
        if tr.get("latest_era_stance") in ("supports", "refutes") and tr["latest_era_stance"] != winner_stance:
            temporal_penalty = 0.10
            log("[evaluator] temporal drift penalty applied (recent evidence opposes leaning side)")

    confidence = (base + coverage_bonus + asym
                  - uncertainty_penalty - overclaim_penalty - temporal_penalty)
    if e.contradiction_severity == "PARTIAL":
        confidence = min(confidence, 0.85)
    elif e.contradiction_severity == "SEVERE":
        confidence = min(confidence, 0.70)
    confidence = round(max(0.0, min(1.0, confidence)), 2)

    # ---- verdict ----
    threshold = cfg["confidence_threshold"]
    if max(sup, opp) < 0.30 or not all_sources:
        verdict, winner = "INSUFFICIENT_EVIDENCE", "NONE"
    elif abs(delta) <= cfg["ambiguity_band"]:
        verdict, winner = "GENUINELY_AMBIGUOUS", "NONE"
    elif confidence >= threshold:
        verdict = "CONFIDENT"
    else:
        verdict = "LEANING_SUPPORTING" if winner == "SUPPORTING" else "LEANING_OPPOSING"

    log(f"[evaluator] verdict={verdict} winner={winner} confidence={confidence} "
        f"(sup={sup} opp={opp} sev={e.contradiction_severity})")

    loop_log = {
        "loop": state["iteration"], "winner": winner, "confidence": confidence,
        "verdict": verdict, "supporting_score": sup, "opposing_score": opp,
        "pro_sources": state.get("pro_sources", []), "con_sources": state.get("con_sources", []),
        "pro_argument": pro_arg, "con_argument": con_arg,
        "temporal_report": tr,
        "contradiction_flags": e.contradiction_flags,
    }
    return {
        "winner": winner, "confidence": confidence, "confidence_label": _confidence_label(confidence),
        "verdict": verdict, "supporting_score": sup, "opposing_score": opp,
        "contradiction_flags": e.contradiction_flags,
        "uncertainties": (pro_arg.get("uncertainties", []) + con_arg.get("uncertainties", [])
                          + [e.uncertainty_summary]),
        "evidence_map": [m.model_dump() for m in e.evidence_map],
        "recommendation": e.recommendation,
        "loop_logs": state.get("loop_logs", []) + [loop_log],
        "best_confidence": max(state.get("best_confidence", 0.0), confidence),
        "reasoning_trace": _trace("evaluator", state["iteration"], e),
        "decision_path": state.get("decision_path", []) + [f"evaluator#{state['iteration']}"],
    }


def route_after_eval(state) -> str:
    cfg = state["config"]
    v = state["verdict"]
    if v == "INSUFFICIENT_EVIDENCE":
        return "accept"
    if v == "GENUINELY_AMBIGUOUS":
        return "human" if (cfg["hil_enabled"] and cfg["fast_escalation_on_ambiguous"]) else "accept"
    if v == "CONFIDENT":
        return "accept"
    if state["iteration"] >= cfg["max_loops"]:
        return "human" if cfg["hil_enabled"] else "accept"
    return "loop"


def human_review(state):
    cfg = state["config"]
    print("\n" + "=" * 70)
    print("HUMAN-IN-THE-LOOP — system could not reach confidence threshold.")
    print(f"Query : {state['question']}")
    print(f"Best system confidence: {state.get('best_confidence',0):.0%} "
          f"(leaning {state['winner']}, verdict {state['verdict']})")
    print("\n--- SUPPORTING brief ---\n" + json.dumps(state.get("pro_argument", {}), indent=2))
    print("\n--- OPPOSING brief ---\n" + json.dumps(state.get("con_argument", {}), indent=2))
    print("\nContradictions:", state.get("contradiction_flags", []))
    print("=" * 70)

    decision = state.get("human_decision")
    if not decision and cfg.get("interactive") and sys.stdin.isatty():
        choice = input("Verdict [supported/refuted/insufficient]: ").strip().lower()
        just = input("Justification: ").strip()
        decision = {"side": choice, "justification": just, "by": "human"}
    return {
        "needs_human": True, "human_decision": decision,
        "decision_path": state.get("decision_path", []) + ["human_review"],
    }


def _answer(state):
    """Map verdict + (optional) human decision to the final answer enum + author."""
    hd = state.get("human_decision")
    if hd and hd.get("side"):
        return ({"supported": "SUPPORTED", "refuted": "REFUTED",
                 "insufficient": "INSUFFICIENT_EVIDENCE"}.get(hd["side"], "INSUFFICIENT_EVIDENCE"),
                "HIL", "HIL_RESOLVED")
    if state.get("needs_human"):
        return "HIL_PENDING", "SYSTEM", "HIL_PENDING"
    v = state["verdict"]
    if v == "CONFIDENT":
        return ("SUPPORTED" if state["winner"] == "SUPPORTING" else "REFUTED"), "SYSTEM", "ANSWERED"
    if v == "INSUFFICIENT_EVIDENCE":
        return "INSUFFICIENT_EVIDENCE", "SYSTEM", "ANSWERED"
    if v == "GENUINELY_AMBIGUOUS":
        return "GENUINELY_AMBIGUOUS", "SYSTEM", "ANSWERED"
    # leaning but loops exhausted with HIL disabled
    return ("SUPPORTED" if state["winner"] == "SUPPORTING" else "REFUTED"), "SYSTEM", "ANSWERED"


def egress(state):
    answer, answered_by, status = _answer(state)

    # dedup sources scored by both sides; keep higher-credibility view
    deduped: dict[str, dict] = {}
    for s in state.get("pro_sources", []) + state.get("con_sources", []):
        cur = deduped.get(s["id"])
        if cur is None or s.get("credibility_score", 0) > cur.get("credibility_score", 0):
            deduped[s["id"]] = s
    accepted = sorted(deduped.values(), key=lambda x: -x.get("credibility_score", 0))

    discarded = state.get("pro_discarded", []) + state.get("con_discarded", [])
    titles = {s["id"]: s for s in accepted}
    evidence_map = []
    for m in state.get("evidence_map", []):
        src = titles.get(m["source_id"], {})
        evidence_map.append({**m, "source_title": src.get("title", ""),
                             "passage": src.get("text", "")[:300],
                             "credibility_score": src.get("credibility_score")})

    output = {
        "session_id": state["session_id"],
        "query": state["question"],
        "answer": answer,
        "confidence": state["confidence"],
        "confidence_label": state.get("confidence_label", ""),
        "answered_by": answered_by,
        "status": status,
        "loops_completed": state["iteration"],
        "conclusion": state.get("recommendation", "") if answer == "HIL_PENDING"
                      else _conclusion(state, answer),
        "evidence_map": evidence_map,
        "contradictions": state.get("contradiction_flags", []),
        "uncertainties": state.get("uncertainties", []),
        "temporal_analysis": _temporal_summary(state.get("temporal_report", {})),
        "discarded_sources": [{"source_id": s["id"], "title": s["title"],
                               "reason": f"credibility {s.get('credibility_score')}/relevance "
                                         f"{s.get('relevance')} below threshold ({s.get('tag')})"}
                              for s in discarded],
        "human_decision": state.get("human_decision"),
        "metadata": {
            "total_sources_evaluated": len(accepted) + len(discarded),
            "accepted_sources": len(accepted),
            "discarded_sources": len(discarded),
            "contradiction_count": len(state.get("contradiction_flags", [])),
            "supporting_score": state.get("supporting_score"),
            "opposing_score": state.get("opposing_score"),
            "llm_calls_traced": len(state.get("reasoning_trace", [])),
            "total_duration_ms": int((time.time() - state.get("started_at", time.time())) * 1000),
        },
    }
    return {"final_output": output,
            "decision_path": state.get("decision_path", []) + ["egress"]}


def _conclusion(state, answer):
    w = state.get("winner")
    if answer == "SUPPORTED":
        side = "supports the claim"
    elif answer == "REFUTED":
        side = "refutes the claim"
    elif answer == "INSUFFICIENT_EVIDENCE":
        return ("The credible, relevant evidence retrieved does not adequately answer the "
                "question; the system declines to force a conclusion.")
    elif answer == "GENUINELY_AMBIGUOUS":
        return ("Sufficient evidence exists on both sides without a decisive winner; "
                "the question is genuinely contested.")
    else:
        side = "is inconclusive"
    base = (f"At {state.get('confidence',0):.0%} confidence the weighed, credibility-scored "
            f"evidence {side} (winner: {w}).")
    tr = state.get("temporal_report", {})
    if tr.get("drift_detected"):
        base += f" Note (temporal drift): {tr.get('drift_summary','')}"
    return base


def _temporal_summary(tr: dict) -> dict:
    return {
        "drift_detected": tr.get("drift_detected", False),
        "summary": tr.get("drift_summary", ""),
        "latest_era": tr.get("latest_era", ""),
        "latest_era_stance": tr.get("latest_era_stance", ""),
        "eras": tr.get("eras", []),
        "timeline": tr.get("timeline", []),
    }
