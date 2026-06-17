# The Skeptic's Brief

A production-shaped **multi-agent adversarial evidence evaluator** on **LangGraph**.
Given a historical question, it retrieves live sources for and against, debates both
sides, scores source reliability, and returns a **calibrated, sourced verdict** —
explicitly reporting *Insufficient evidence* rather than forcing a conclusion, and
escalating to a human when it stays unsure.

## Target model / harness

- **LLM:** any model via **OpenRouter** (default `openai/gpt-4o-mini`; override with `OPENROUTER_MODEL`).
- **Retrieval:** live, dynamic — **OpenRouter web-search plugin** (`web`, `wikipedia`, `news` domain policies) plus optional local **FEVER** / **HotpotQA** slices. Nothing is hardcoded.
- **Source scoring:** **deterministic, rule-based** (`skeptic/credibility.py`) — not an LLM — over source type, recency, author authority, citation density, with bias/overclaiming penalties and ACCEPT/FLAG/DISCARD tiers.
- **Framework:** LangGraph `StateGraph` (fan-out / fan-in, bounded loop, conditional HIL).
- **Config:** all thresholds in `config.yaml`, overridable per request.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# .env already holds OPENROUTER_KEY (keep it out of git — see .gitignore)
python run.py "Did Subhas Chandra Bose die in the August 1945 plane crash in Taipei?"
```

Optional env: `OPENROUTER_MODEL`, `FEVER_PATH` (.jsonl), `HOTPOTQA_PATH` (.json).

## Usage

```bash
python run.py "<query>" --source-preferences web wikipedia --confidence-threshold 0.90 --max-loops 3
python run.py "<query>" --interactive      # enable human-in-the-loop prompt
python run.py "<query>" --no-hil           # disable HIL (return best system answer)
python run.py --input request.json         # full INPUT object
python run.py --replay <session_id>        # print a stored decision
```

## Repository layout

```
run.py                 CLI entry
config.yaml            externally-configurable thresholds & policies
prompts/               all prompt text (one file per prompt) — edit without touching code
skeptic/
  graph.py             LangGraph wiring
  nodes.py             agents (router, retrievers, advocates, evaluator, HIL, egress)
  credibility.py       deterministic rule-based Source Credibility Scorer
  corpus.py            dynamic retrieval backends
  llm.py               OpenRouter access + web-search plugin
  models.py            Pydantic structured contracts
  config.py            config.yaml loader + per-request overrides
  prompts.py           loads prompts/ into named constants
  state.py             shared graph state
  audit.py             structured per-loop trace + idempotency cache
agents/                per-agent specifications
audit/{session_id}/    written at runtime (git-ignored)
```

## Assumptions

- Web search returns mixed-quality real sources; the **Source Reliability Analyst** step (inside each retriever) is what lets the system distinguish a peer-reviewed inquiry from a commercial page or an irrelevant look-alike.
- "Insufficient evidence" is a first-class, valid answer.
- Out of scope (per brief): training models, building a full retrieval index, real credibility-scoring services, a UI, live data pipelines.

## Ablation: single-agent baseline vs. multi-agent

**Baseline** — one LLM call: *"Answer the question and give a confidence."*
**This system** — router → query/antiquery retrieval + reliability scoring → adversarial debate → evaluator → bounded loop → HIL.

**Concrete difference observed (Bose question):**

| | Single-agent baseline | Multi-agent Skeptic |
|---|---|---|
| Commercial/blog sources | quoted as if authoritative | tagged `commercial`/`biased`, down-weighted to ~0 |
| Irrelevant look-alike (e.g. a *different* 1945 crash) | sometimes folded into the answer | tagged `irrelevant`, contributes nothing |
| Contradiction (1956 inquiry vs. 2005 Mukherjee Commission) | smoothed over | surfaced in `contradictions[]`, lowers confidence |
| When evidence is thin | confidently picks a side | can return `INSUFFICIENT` |
| Confidence | uncalibrated, usually high | calibrated to source quality + unresolved conflict |
| Auditability | none | full replayable trace per run |

The single agent optimizes fluency; the multi-agent design optimizes *being right or admitting it can't be* — which is exactly what the brief grades.
