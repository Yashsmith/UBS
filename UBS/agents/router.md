# Agent: Router

**Node:** `skeptic/nodes.py:router` · **Prompt:** `prompts/router.system.txt`

| | |
|---|---|
| **Responsibility** | Split the user question into a `claim` and `anticlaim`, and generate pro/con search queries. |
| **Inputs** | `question`, prior `query_history` (for retries). |
| **Outputs** | `claim`, `anticlaim`, `pro_queries[]`, `con_queries[]`, appended `query_history`, incremented `iteration`. |
| **Authority** | Decides search strategy only. **Cannot** conclude. |
| **Loop behavior** | On retry, must produce *broader/different* queries to surface new evidence (new angles, named reports, primary sources). |
| **Contract** | `models.Reformulation` |
