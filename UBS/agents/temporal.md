# Agent: Temporal Drift Agent

**Node:** `nodes.py:temporal_drift` · **Prompt:** `prompts/temporal.system.txt`
**Position:** join node after both advocates, immediately **before the Evaluator**.

| | |
|---|---|
| **Why** | Generic RAG treats a 1950 document and a 2020 document as equal. Historical consensus drifts as files are declassified and witnesses come forward. |
| **Responsibility** | Map every retrieved source onto a chronological timeline (by the period its evidence *dates from / refers to*, not the webpage publish date), bucket into eras, and detect consensus shifts. |
| **Inputs** | `pro_sources` + `con_sources`, `question`, `claim`. |
| **Outputs** | `temporal_report = {timeline[], eras[oldest→newest], drift_detected, drift_summary, latest_era, latest_era_stance}`. |
| **Authority** | Analysis only — does not conclude. Feeds the Evaluator. |
| **Contract** | `models.TemporalReport` |

## Effect on the Evaluator

1. The full report is injected into the Evaluator prompt; the Evaluator must reflect drift in `uncertainty_summary` / `recommendation` and let it temper scores.
2. Deterministic **temporal penalty** in the confidence formula: if `drift_detected` and the **latest-era stance opposes the leaning side**, confidence is reduced by `0.10`.

This makes the verdict time-aware, e.g.: *"Supporting side is strong on official documents up to 1970, but the opposing side gains a foothold post-2016 declassifications"* → confidence is lowered rather than reported as a timeless 95%.
