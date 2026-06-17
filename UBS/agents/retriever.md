# Agents: Query Agent & Antiquery Agent (+ Source Reliability Analyst)

**Nodes:** `nodes.py:retrieve_pro`, `nodes.py:retrieve_con` · **Scorer prompt:** `prompts/scorer.system.txt`

| | |
|---|---|
| **Responsibility** | Live-retrieve sources for one side, then score each for reliability & relevance. |
| **Inputs** | `pro_queries` / `con_queries`, `backends`, `iteration`. |
| **Outputs** | `pro_sources[]` / `con_sources[]`, each annotated `reliability`, `relevance`, `tag`, `score_note`. |
| **Authority** | Fetch + score only. No argument, no conclusion. |
| **Retrieval** | `corpus.search()` — OpenRouter web plugin (`web`/`wikipedia`/`news`) + optional FEVER/HotpotQA. Failure-isolated. |
| **Broadening** | `k = top_k + (iteration-1)`; already-seen source IDs excluded so loops bring new evidence. |
| **Scoring contract** | `models.SourceScores` |

The reliability scoring is the heart of "the Skeptic doing real work": commercial
pages, uncited blogs, and irrelevant look-alikes get low scores / `irrelevant` tags so
they cannot drive the verdict.
