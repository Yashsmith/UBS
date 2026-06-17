# Agents: Supporting Agent & Opposing Agent

**Nodes:** `nodes.py:advocate_pro`, `nodes.py:advocate_con` · **Prompt:** `prompts/advocate.system.txt`

| | |
|---|---|
| **Responsibility** | Build the strongest *honest* case for one side from its scored sources. |
| **Inputs** | `pro_sources` (Supporting) / `con_sources` (Opposing), `claim`. |
| **Outputs** | `pro_argument` / `con_argument` = `{stance, thesis, support[claim→source_ids,strength], weakest_point}`. |
| **Authority** | Argue, not decide. |
| **Honesty rules** | Map every sub-claim to backing source IDs; do not lean on low-reliability/irrelevant sources (mark weak if mentioned); declare own weakest point. |
| **Contract** | `models.Argument` |

This is the adversarial core: two opposed advocates force the evaluator to weigh
competing interpretations instead of latching onto the first plausible answer.
