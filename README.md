# The Skeptic's Brief

**Adversarial Historical Evidence Verification — Multi-Agent System**

A multi-agent system that debates both sides of a historical claim using specialized AI agents, measures confidence adversarially, and loops until it is certain — or escalates to a human if it cannot be.

---

## Table of Contents

- [Why This Exists](#why-this-exists)
- [Core Philosophy](#core-philosophy)
- [Architecture Overview](#architecture-overview)
- [Agents](#agents)
- [How the Adversarial Loop Works](#how-the-adversarial-loop-works)
- [Temporal Drift Agent](#temporal-drift-agent)
- [Data Sources](#data-sources)
- [Input / Output Contract](#input--output-contract)
- [Configuration](#configuration)
- [Safety Controls](#safety-controls)
- [Human-in-the-Loop](#human-in-the-loop)
- [Deployment](#deployment)
- [Development](#development)

---

## Why This Exists

Naive RAG systems treat every document as equal. A Wikipedia article from 2023 and a declassified government memo from 1952 get the same weight. When a query like *"Did Subhash Chandra Bose die in a plane crash?"* hits a standard RAG pipeline, it hallucinates a single confident answer — ignoring that credible sources disagree.

This system **does not do that.** It explicitly debates both sides, penalizes overconfidence, detects when evidence is genuinely ambiguous, and refuses to answer when it isn't sure.

---

## Core Philosophy

> **"If the system cannot beat its own devil's advocate, it is not confident enough to answer."**

Every answer is challenged by an agent whose sole job is to disprove it. Only when one side accumulates enough evidence to overcome adversarial pressure (confidence >= 90%) does the system commit to an answer. Otherwise, it loops to find more evidence or escalates to a human expert.

---

## Architecture Overview

```
User Query
    │
    ▼
┌─────────────────────────────────┐
│  AGENT 0 — Router/Orchestrator  │
│  Validate → Normalize → Spawn   │
└──────────────┬──────────────────┘
               │
    ┌──────────┴──────────┐
    ▼                     ▼
┌──────────────┐   ┌──────────────┐
│  Query Agent │   │ Anti-Query   │
│  (supports)  │   │ Agent        │
│              │   │ (contradicts)│
└──────┬───────┘   └──────┬───────┘
       │                  │
       ▼                  ▼
┌──────────────┐   ┌──────────────┐
│  Credibility │   │  Credibility │
│  Scorer      │   │  Scorer      │
└──────┬───────┘   └──────┬───────┘
       │                  │
       ▼                  ▼
┌──────────────┐   ┌──────────────┐
│  Supporting  │   │  Opposing    │
│  Agent       │   │  Agent       │
└──────┬───────┘   └──────┬───────┘
       │                  │
       └────────┬─────────┘
                ▼
    ┌───────────────────┐
    │  Temporal Drift   │
    │  Agent            │
    └─────────┬─────────┘
              ▼
    ┌───────────────────┐
    │  Evaluator Agent  │
    │  Score confidence │
    └─────────┬─────────┘
              │
    ┌─────────┴─────────┐
    │                   │
  >= 90%            < 90%
    │                   │
  OUTPUT            LOOP or HIL
```

---

## Agents

### Agent 0 — Router / Orchestrator

The central brain. Receives the user query, manages the adversarial loop, and decides when to output an answer or escalate to a human.

- Validates and normalizes queries
- Generates the anti-query (negated claim)
- Manages `loop_count` (0 to max 3)
- Tracks used source IDs to avoid repetition
- Sole authority over loop termination

### Agent 1 — Query Agent

Finds evidence that **supports** the original claim.

- Decomposes the query into search terms (entities, time markers, event type)
- Searches the corpus using BM25 + semantic search
- Returns the top 10 supporting documents with source metadata

### Agent 2 — Anti-Query Agent

Finds evidence that **contradicts** the original claim.

- Uses the negated version of the query
- Searches FEVER for `REFUTES`-labeled evidence
- Targets controversy/conspiracy sections in Wikipedia
- Returns the top 10 opposing documents

### Shared Module — Source Credibility Scorer

A **deterministic module** (not an LLM) that scores every retrieved document before it enters the debate.

| Dimension | Weight | Logic |
|---|---|---|
| Source Type | 35% | Peer-reviewed=1.0, Encyclopedia=0.85, Govt doc=0.80, News=0.65, Blog=0.30 |
| Recency | 20% | Score = 1.0 - (years_old / 100), floored at 0.2 |
| Author Authority | 25% | Academic=1.0, Journalist=0.70, Anonymous=0.30 |
| Citation Density | 20% | 10+ citations=1.0, 5-9=0.75, 1-4=0.50, 0=0.10 |

**Filtering:**
- Score < 0.25 — DISCARD
- Score 0.25-0.50 — FLAG as LOW_RELIABILITY
- Score > 0.50 — ACCEPT

### Agent 3 — Supporting Agent

Constructs the strongest possible argument **in favor** of the claim using credibility-scored sources.

- Identifies 3-5 strongest pieces of evidence
- Cites source_id for every claim
- Addresses the strongest counterargument
- Rates own argument strength (LOW / MEDIUM / HIGH)
- Lists uncertainties and evidence gaps

### Agent 4 — Opposing Agent

Constructs the strongest possible argument **against** the claim.

- Mirrors Supporting Agent structure, framed adversarially
- Identifies weaknesses in the pro-claim evidence
- Lists what would be needed to conclusively disprove the claim

### Agent 4.5 — Temporal Drift Agent

Maps evidence onto a chronological timeline and detects consensus shifts across eras. This prevents the system from treating a 1950 document and a 2020 document as equal data points.

**Example output:**
```
1945-1950: High consensus (official reports) -> SUPPORTING dominant
1970s-1990s: Counter-narratives emerge -> OPPOSING gains ground
2010s: Declassifications add nuance -> MIXED
```

The Evaluator uses this to produce era-segmented confidence scores rather than a single static number. See [Temporal Drift Agent](#temporal-drift-agent) for details.

### Agent 5 — Evaluator Agent

The most critical agent. Reads both sides' reasoning plus the temporal drift report and assigns a calibrated confidence score.

**Evaluation criteria:**
1. Evidence Quality Delta — credibility-weighted score comparison
2. Argument Coverage — does the winner address the other side's strongest point?
3. Source Count Asymmetry — 3x+ source advantage gets a bonus
4. Contradiction Detection — caps confidence if sources directly contradict
5. Uncertainty Penalty — each acknowledged uncertainty reduces score
6. Overclaiming Penalty — uncited claims get penalized

**Special verdicts:**
- Both sides within +/-0.05 — `INSUFFICIENT_EVIDENCE`
- Both agents flagged gaps — `GENUINELY_AMBIGUOUS`

### Agent 6 — Human Evaluator (HIL)

When the system cannot reach confidence >= 90% after max loops, the full debate package is handed to a human expert.

---

## How the Adversarial Loop Works

```
loop_count = 0
WHILE loop_count < max_loops:
    1. Generate anti-query from original query
    2. Spawn Query Agent + Anti-Query Agent (PARALLEL)
    3. Wait for both to return source bundles
    4. Score credibility (deterministic module)
    5. Spawn Supporting Agent + Opposing Agent (PARALLEL)
    6. Wait for both reasoning chains
    7. Run Temporal Drift Agent on both reasoning chains
    8. Send both sides + temporal drift to Evaluator
    9. Receive confidence score
   10. IF confidence >= threshold -> BREAK -> emit answer
   11. ELSE -> loop_count += 1 -> continue with new source seeds

IF loop_count == max_loops AND confidence < threshold:
    -> ESCALATE to HIL
```

**Source diversification across loops:**
- **Loop 1:** Default BM25 + Vector search
- **Loop 2:** Expand search terms using Evaluator's `recommendation` as query hint
- **Loop 3:** Broaden to all corpus sources, lower minimum credibility threshold from 0.25 to 0.15

---

## Temporal Drift Agent

Generic RAG systems have a fundamental flaw: they treat a document written in 1950 and a document written in 2020 as equal points of data. In history, narratives change over time as new files are declassified, witnesses come forward, and political contexts shift.

The Temporal Drift Agent solves this by:

1. **Mapping evidence onto a chronological timeline** — grouping sources by the era they represent
2. **Detecting consensus shifts** — identifying where the dominant narrative changes
3. **Producing era-segmented confidence** — the Evaluator gets a nuanced picture instead of a flat score

**Example — Bose plane crash query:**

| Era | Dominant Narrative | Confidence |
|---|---|---|
| 1945-1950 | Official reports confirm crash | SUPPORTING 95% |
| 1970s-1990s | Counter-narratives emerge | MIXED 60/40 |
| 2010s | Declassifications corroborate official account | SUPPORTING 85% |

This allows the Evaluator to say: *"The supporting side has 95% confidence based on official documents up to 1970, but the anti-query side gains a strong evidentiary foothold post-2016 declassifications."*

---

## Data Sources

| Source | Type | Coverage | Credibility Tier |
|---|---|---|---|
| Wikipedia Dump | Encyclopedia | Broad historical events | HIGH (0.80-0.90) |
| HotpotQA | Multi-hop QA | Complex historical facts | HIGH (0.75-0.85) |
| FEVER | Fact verification | Claims labeled SUPPORTS/REFUTES | HIGH (0.80-0.90) |
| TriviaQA | QA dataset | Historical trivia with context | MEDIUM (0.60-0.75) |
| HistoricalQA | Domain QA | Specific dated claims | HIGH (0.75-0.85) |

**Why these work for adversarial design:**
- **FEVER** already labels documents as SUPPORTS or REFUTES — Query Agent prefers SUPPORTS, Anti-Query Agent prefers REFUTES
- **HotpotQA** contains multi-hop reasoning chains for complex historical causality
- **Wikipedia Dump** is the broadest but requires careful credibility scoring

**Indexing stack (local, no cloud required):**
- Vector Store: ChromaDB (local, persistent)
- BM25 Engine: BM25Okapi (rank_bm25)
- Embedding Model: sentence-transformers (all-MiniLM-L6-v2)

---

## Input / Output Contract

### Input

```json
{
  "session_id": "uuid-v4",
  "query": "Subhash Chandra Bose died in a plane crash",
  "domain": "history",
  "max_loops": 3,
  "confidence_threshold": 0.90,
  "hil_enabled": true,
  "source_preferences": ["wikipedia", "hotpotqa", "fever"],
  "timestamp": "2024-01-15T10:30:00Z"
}
```

| Field | Type | Required | Description |
|---|---|---|---|
| `session_id` | UUID | Yes | Unique identifier for idempotency and audit |
| `query` | string | Yes | The claim to evaluate (max 512 chars) |
| `domain` | enum | Yes | `history` — determines corpus |
| `max_loops` | int | No | Max adversarial loops (default: 3) |
| `confidence_threshold` | float | No | Minimum confidence to auto-answer (default: 0.90) |
| `hil_enabled` | bool | No | Allow human escalation (default: true) |
| `source_preferences` | list | No | Preferred corpus sources |
| `timestamp` | ISO 8601 | Yes | Request time for recency scoring |

### Output

```json
{
  "session_id": "uuid-v4",
  "query": "Subhash Chandra Bose died in a plane crash",
  "answer": "SUPPORTED",
  "confidence": 0.91,
  "confidence_label": "HIGH",
  "answered_by": "SYSTEM",
  "loops_completed": 2,
  "conclusion": "The available historical evidence strongly supports...",
  "evidence_map": [
    {
      "claim": "Bose was on a Japanese military plane on 18 August 1945",
      "source_id": "wiki_bose_001",
      "source_title": "Death of Subhash Chandra Bose - Wikipedia",
      "passage": "Bose boarded a Japanese military aircraft...",
      "credibility_score": 0.85,
      "side": "SUPPORTING"
    }
  ],
  "contradictions": ["Bose's ashes were disputed by his family"],
  "uncertainties": ["Gumnami Baba identity was never conclusively ruled out by DNA testing"],
  "discarded_sources": [
    {
      "source_id": "blog_001",
      "reason": "Credibility score 0.15 — anonymous blog, no citations"
    }
  ]
}
```

**Answer values:**

| Value | Meaning |
|---|---|
| `SUPPORTED` | Evidence strongly favors the claim |
| `REFUTED` | Evidence strongly contradicts the claim |
| `INSUFFICIENT_EVIDENCE` | Not enough credible sources to determine |
| `GENUINELY_AMBIGUOUS` | Sufficient evidence on both sides; cannot resolve automatically |
| `HIL_PENDING` | Escalated to human; awaiting response |
| `HIL_RESOLVED` | Human evaluator has made the final call |

---

## Configuration

```yaml
# config.yaml
confidence_threshold: 0.90
max_loops: 3
max_sources_per_agent: 10
min_credibility_score: 0.25
source_weights:
  wikipedia: 1.0
  fever: 0.95
  hotpotqa: 0.90
  triviaqa: 0.75
fast_escalation_on_ambiguous: true
hil_enabled: true
llm_model: "gpt-4o"         # or "gemini-1.5-pro" or local model
embedding_model: "all-MiniLM-L6-v2"
```

All thresholds are externally configurable. The system is designed to run locally with no cloud dependencies.

---

## Safety Controls

1. **Hallucination guard** — Every claim must cite a `source_id`. Uncited claims get a -0.10 penalty and are flagged in output.
2. **Overclaiming guard** — Evaluator detects claims that go beyond what sources state.
3. **Bias detection** — Source Credibility Scorer applies penalties for commercial/partisan sources.
4. **Misinformation shield** — If a source labeled `REFUTES` in FEVER is used to support the claim, it is flagged and penalized.
5. **Loop bomb prevention** — Hard cap at `max_loops = 3` regardless of confidence trajectory.
6. **Circuit breaker** — If an agent fails > 2 times in a session, it is bypassed in degraded mode.

---

## Human-in-the-Loop

HIL is triggered when:
1. **Loop exhaustion** — After 3 loops, confidence still < 90%
2. **Fast escalation** — `verdict == "GENUINELY_AMBIGUOUS"` at any loop
3. **Safety override** — A source is flagged as potentially fabricated

The human receives a self-contained debate package with:
- Loop-by-loop confidence progression
- Supporting case (condensed)
- Opposing case (condensed)
- Detected contradictions
- Temporal drift analysis
- Recommended additional sources

The human can select SUPPORTING / OPPOSING / INSUFFICIENT_EVIDENCE, add justification, override confidence, or request re-analysis.

---

## Deployment

### Prerequisites

- Python 3.10+
- 8GB+ RAM (for embedding model + ChromaDB)
- No cloud account required — fully local

### Install

```bash
pip install -r requirements.txt
```

### Key dependencies

| Package | Purpose |
|---|---|
| `chromadb` | Local vector store |
| `rank_bm25` | BM25 Okapi retrieval |
| `sentence-transformers` | Local embeddings (all-MiniLM-L6-v2) |
| `openai` or `anthropic` | LLM for agent reasoning (or local model) |
| `pydantic` | Data validation for message schemas |

### Run

```bash
python main.py
```

### API

```python
from skeptic_brief import SkepticsBrief

system = SkepticsBrief(config_path="config.yaml")

result = system.evaluate(
    query="Subhash Chandra Bose died in a plane crash",
    domain="history",
    max_loops=3,
    hil_enabled=True
)

print(result.answer)        # "SUPPORTED"
print(result.confidence)    # 0.91
print(result.conclusion)    # Human-readable summary
```

---

## Development

### Project structure

```
ubs/
├── README.md
├── solution.md              # Full system architecture
├── prompts.md               # Agent prompt templates
├── design.md                # Design decisions
├── config.yaml              # Runtime configuration
├── main.py                  # Entry point
├── src/
│   ├── orchestrator.py      # Agent 0 — Router/Orchestrator
│   ├── query_agent.py       # Agent 1 — Query Agent
│   ├── anti_query_agent.py  # Agent 2 — Anti-Query Agent
│   ├── credibility.py       # Source Credibility Scorer
│   ├── supporting_agent.py  # Agent 3 — Supporting Agent
│   ├── opposing_agent.py    # Agent 4 — Opposing Agent
│   ├── temporal_drift.py    # Agent 4.5 — Temporal Drift Agent
│   ├── evaluator.py         # Agent 5 — Evaluator Agent
│   ├── hil.py               # Agent 6 — Human Evaluator
│   ├── models.py            # Dataclass message schemas
│   └── corpus/              # Indexing and retrieval
│       ├── indexer.py
│       ├── bm25_engine.py
│       └── vector_store.py
├── data/                    # Corpus datasets
│   ├── wikipedia/
│   ├── hotpotqa/
│   ├── fever/
│   └── triviaqa/
├── audit/                   # Session audit records
└── tests/
    ├── test_orchestrator.py
    ├── test_credibility.py
    ├── test_evaluator.py
    └── test_temporal_drift.py
```

### Budget limits

| Resource | Limit | Action on Breach |
|---|---|---|
| Max loops per session | 3 | Escalate to HIL |
| Max sources per agent per loop | 10 | Truncate to top-10 by credibility |
| Max reasoning tokens per agent | 2000 | Truncate and flag |
| Max total session duration | 120 seconds | Return best result + warning |
| LLM calls per session | 15 | Hard cap; HIL if not resolved |

### Latency targets

| Component | Target | Degraded Mode |
|---|---|---|
| Router + normalization | < 500ms | — |
| Query + Anti-Query (parallel) | < 5s/loop | Return top-5 |
| Supporting + Opposing (parallel) | < 15s/loop | Truncate to 3 steps |
| Temporal Drift | < 3s/loop | Skip drift analysis |
| Evaluator | < 5s/loop | Best-effort score |
| **Total per loop** | **< 25s** | **< 45s** |
| **Full session (3 loops)** | **< 75s** | **< 135s** |

### Testing

```bash
pytest tests/ -v
```

### Concurrency model

```
SEQUENTIAL:  Router -> normalize -> spawn agents

PARALLEL PHASE 1:  Query Agent || Anti-Query Agent

SEQUENTIAL:  Source Credibility Scorer (shared, deterministic)

PARALLEL PHASE 2:  Supporting Agent || Opposing Agent

SEQUENTIAL:  Temporal Drift Agent

SEQUENTIAL:  Evaluator Agent

SEQUENTIAL:  Router -> loop or terminate
```

---

## License

Internal use only.

---

*Architecture Version: 1.0*
*Domain: Historical Event Verification*
*Pattern: Adversarial Dual-Agent with Confidence Loop + Temporal Drift + HIL*
