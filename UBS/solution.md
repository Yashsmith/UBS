# solution.md — The Skeptic's Brief (runnable artifact)

A production-shaped, multi-agent adversarial evidence evaluator on **LangGraph**.
Router splits a historical claim into claim/anti-claim; a **query agent** and
**anti-query agent** retrieve live sources; a **deterministic Source Credibility
Scorer** filters them; **supporting** and **opposing** agents debate; an
**Evaluator** computes a **calibrated confidence (0.0–1.0)** via a fixed formula;
the loop runs up to `max_loops`, then escalates to a **human (HIL)**.

## INPUT

```json
{
  "session_id": "uuid-or-null",
  "query": "Subhash Chandra Bose died in a plane crash",
  "domain": "history",
  "config": {
    "confidence_threshold": 0.90,
    "max_loops": 3,
    "hil_enabled": true,
    "interactive": false
  },
  "source_preferences": ["web", "wikipedia"]
}
```

Run:
```bash
python run.py "Subhash Chandra Bose died in a plane crash"
python run.py --input request.json
```

Defaults come from `config.yaml`; the INPUT `config` overrides per request.

## OUTPUT CONTRACT

```json
{
  "session_id": "string",
  "query": "string",
  "answer": "SUPPORTED | REFUTED | INSUFFICIENT_EVIDENCE | GENUINELY_AMBIGUOUS | HIL_PENDING | HIL_RESOLVED",
  "confidence": 0.0,
  "confidence_label": "LOW | MEDIUM | HIGH",
  "answered_by": "SYSTEM | HIL",
  "status": "ANSWERED | HIL_PENDING | HIL_RESOLVED",
  "loops_completed": 1,
  "conclusion": "string",
  "evidence_map": [
    {"claim": "..", "source_id": "src:..", "side": "SUPPORTING|OPPOSING",
     "strength": "strong|moderate|weak", "source_title": "..", "passage": "..", "credibility_score": 0.0}
  ],
  "contradictions": ["string"],
  "uncertainties": ["string"],
  "temporal_analysis": {
    "drift_detected": false, "summary": "..", "latest_era": "..", "latest_era_stance": "supports|refutes|mixed|none",
    "eras": [{"era": "..", "dominant_stance": "..", "consensus_strength": ".."}], "timeline": [{"source_id": "..", "period": "..", "era": "..", "stance": ".."}]
  },
  "discarded_sources": [{"source_id": "src:..", "title": "..", "reason": ".."}],
  "human_decision": null,
  "metadata": {
    "total_sources_evaluated": 0, "accepted_sources": 0, "discarded_sources": 0,
    "contradiction_count": 0, "supporting_score": 0.0, "opposing_score": 0.0,
    "total_duration_ms": 0
  }
}
```

## Agents (per-agent contracts)

| Agent | Node | Role / authority |
|---|---|---|
| Router (Agent 0) | `nodes.router` | Split claim/anti-claim + pro/con queries; broadens on retry. No conclusion. |
| Query agent (1) | `nodes.retrieve_pro` | Live-retrieve evidence FOR. |
| Anti-query agent (2) | `nodes.retrieve_con` | Live-retrieve evidence AGAINST (parallel). |
| Source Credibility Scorer | `credibility.py` (shared, **deterministic**) | Score reliability + relevance, tag, tier (ACCEPT/FLAG/DISCARD). |
| Supporting agent (3) | `nodes.advocate_pro` | Honest case FOR: cited steps, self_confidence, uncertainties. |
| Opposing agent (4) | `nodes.advocate_con` | Honest case AGAINST. |
| Temporal Drift Agent | `nodes.temporal_drift` | Maps evidence on a timeline, detects consensus shifts (before Evaluator). |
| Evaluator (5) | `nodes.evaluator` | Only agent that concludes: scores → deterministic confidence formula (incl. temporal penalty). |
| Human (6, HIL) | `nodes.human_review` | Final call when confidence stays < threshold or GENUINELY_AMBIGUOUS. |

## Orchestrator & control flow (`skeptic/graph.py`)

```
START → ingress → router ─┬─► retrieve_pro → advocate_pro ─┐
                          └─► retrieve_con → advocate_con ─┴─► temporal_drift → evaluator → [route]
[route] accept → egress → audit → END
[route] loop   → router            (broaden + relax credibility floor; bounded by max_loops)
[route] human  → human_review → egress → audit → END
```

- **Parallelism:** pro/con branches write disjoint `pro_*` / `con_*` keys; the **Temporal Drift Agent** is the join barrier and feeds the Evaluator.
- **Temporal Drift Agent:** maps evidence onto a timeline, detects consensus shifts across eras, and applies a confidence penalty when the latest reliable evidence opposes the leaning side (see `agents/temporal.md`).

## Evaluator confidence formula (calibrated, deterministic)

```
delta            = supporting_score − opposing_score          # LLM-scored, weighted by credibility
winner           = SUPPORTING if delta ≥ 0 else OPPOSING
base             = 0.5 + |delta|/2                            # decisiveness
confidence       = base + coverage_bonus(±) + asymmetry_bonus − uncertainty_penalty − overclaiming_penalty
                   capped at 0.85 (PARTIAL) / 0.70 (SEVERE) contradictions, clamped [0,1]
```

## Routing & explicit termination criteria (`nodes.route_after_eval`)

```python
if verdict == "INSUFFICIENT_EVIDENCE":              return "accept"   # valid terminal answer
if verdict == "GENUINELY_AMBIGUOUS":                return "human" if hil else "accept"  # fast-escalate
if verdict == "CONFIDENT":  # confidence ≥ threshold return "accept"
if iteration >= max_loops:                          return "human" if hil else "accept"
return "loop"
```

Verdicts: `CONFIDENT` (≥ threshold), `LEANING_SUPPORTING/OPPOSING`, `INSUFFICIENT_EVIDENCE`
(both sides weak / no usable sources), `GENUINELY_AMBIGUOUS` (|delta| ≤ ambiguity_band).

## Production properties

- **Configurability:** `config.yaml` + per-request `config` overrides.
- **Idempotency / replay:** keyed by `session_id`; cached `audit/{session_id}/final_answer.json` returned on repeat (`--force` overrides; `--replay <id>` prints).
- **Determinism:** `temperature=0`, deterministic scorer + confidence formula, sorted retrieval.
- **Failure isolation:** retriever backends wrapped → `[]` on failure; empty side → INSUFFICIENT.
- **Observability / auditability:** per-loop trace under `audit/{session_id}/loop_k/`.
- **Safety:** down-weights commercial/biased/irrelevant sources; can return INSUFFICIENT; never forces a winner.
