# Prompts.md

All runtime prompts live as individual files in [`prompts/`](prompts/) and are loaded
by [`skeptic/prompts.py`](skeptic/prompts.py). This file collates them plus the key
build prompts used to generate the artifacts.

## Runtime agent prompts

| Agent | System prompt | Human/template |
|---|---|---|
| Router | [prompts/router.system.txt](prompts/router.system.txt) | [prompts/router.human.txt](prompts/router.human.txt) |
| Source Reliability Analyst | [prompts/scorer.system.txt](prompts/scorer.system.txt) | [prompts/scorer.human.txt](prompts/scorer.human.txt) |
| Supporting / Opposing advocate | [prompts/advocate.system.txt](prompts/advocate.system.txt) | [prompts/advocate.human.txt](prompts/advocate.human.txt) |
| Evaluator | [prompts/evaluator.system.txt](prompts/evaluator.system.txt) | [prompts/evaluator.human.txt](prompts/evaluator.human.txt) |

### Template variables
- Router: `{question}`, `{iteration}`, `{history}`
- Scorer: `{question}`, `{sources}`
- Advocate: `{role}`, `{stance}`, `{claim}`, `{sources}`
- Evaluator: `{question}`, `{claim}`, `{pro}`, `{con}`, `{sources}`

All agents are forced into structured Pydantic outputs (see `skeptic/models.py`):
`Reformulation`, `SourceScores`, `Argument`, `Verdict`.

## Key build prompts (used to produce this solution)

1. *"Design a production-grade multi-agent adversarial evidence evaluator (The Skeptic's Brief) for the history domain. Query/antiquery split → supporting/opposing debate → evaluator with calibrated confidence; loop ≤3 then human-in-the-loop. Build it on LangGraph; no cloud/Kafka."*
2. *"Make all source retrieval dynamic via the OpenRouter web-search plugin; parse url_citation annotations as sources. Add domain-policy backends (web/wikipedia/news) and optional local FEVER/HotpotQA."*
3. *"Add a Source Reliability Analyst step so advocates can't lean on commercial/irrelevant sources, and let the evaluator return INSUFFICIENT instead of forcing a winner."*
4. *"Externalize every prompt into a prompts/ folder and load them by name."*
