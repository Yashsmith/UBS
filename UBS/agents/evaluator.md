# Agent: Evaluator (+ Human-in-the-Loop)

**Nodes:** `nodes.py:evaluator`, `nodes.py:human_review` · **Prompt:** `prompts/evaluator.system.txt`

## Evaluator

| | |
|---|---|
| **Responsibility** | The only agent allowed to conclude. Weigh both arguments + scored sources into a calibrated verdict. |
| **Inputs** | `pro_argument`, `con_argument`, all scored sources, `question`, `claim`. |
| **Outputs** | `verdict` (SUPPORTED/REFUTED/INSUFFICIENT), `winning_side`, `confidence` (0–100), `confidence_label`, `support_map`, `contradictions`, `uncertainties`, `rationale`. |
| **Calibration rules** | Down-weight commercial/biased/irrelevant sources; unresolved contradictions lower confidence; return INSUFFICIENT rather than force a winner. |
| **Contract** | `models.Verdict` |

## Routing (`nodes.route_after_eval`)

- `confidence ≥ threshold` → **accept** (incl. confident INSUFFICIENT)
- else if `iteration ≥ max_loops` → **human**
- else → **loop** (back to Router, broaden)

## Human-in-the-Loop

| | |
|---|---|
| **Trigger** | Confidence stays below threshold after `max_loops`. |
| **Inputs** | Both frozen briefs + evaluator leaning. |
| **Outputs** | `human_decision = {side, by, note}`; sets `needs_human=true`. |
| **Modes** | Interactive prompt (`--interactive`) or flagged escalation when non-interactive. |
| **Authority** | Final say; overrides the evaluator verdict in egress. |
