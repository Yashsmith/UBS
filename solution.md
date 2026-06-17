# The Skeptic's Brief — Adversarial Historical Evidence Verification
## End-to-End Multi-Agent System Architecture

**Domain:** Historical Events  
**Data Sources:** Wikipedia Dump, HotpotQA, FEVER, TriviaQA, HistoricalQA  
**Design Pattern:** Adversarial Dual-Agent Debate with Iterative Confidence Loop + Human-in-the-Loop (HIL)

---

## TABLE OF CONTENTS

1. [System Overview](#1-system-overview)
2. [Full System Topology](#2-full-system-topology)
3. [INPUT Slot](#3-input-slot)
4. [Agent Role Definitions](#4-agent-role-definitions)
5. [Data Sources & Corpus](#5-data-sources--corpus)
6. [Orchestrator & Control Flow](#6-orchestrator--control-flow)
7. [Communication Model (Message Schemas)](#7-communication-model-message-schemas)
8. [Confidence Loop & Termination Criteria](#8-confidence-loop--termination-criteria)
9. [Human-in-the-Loop (HIL)](#9-human-in-the-loop-hil)
10. [Production-Grade Requirements](#10-production-grade-requirements)
11. [OUTPUT CONTRACT](#11-output-contract)
12. [Functional Behavior Matrix](#12-functional-behavior-matrix)
13. [Failure Isolation & Safety Controls](#13-failure-isolation--safety-controls)
14. [Audit, Observability & Replay](#14-audit-observability--replay)

---

## 1. SYSTEM OVERVIEW

### Problem Being Solved

Historical events are inherently contested. A query like *"Did Subhash Chandra Bose die in a plane crash?"* will surface:
- **Reliable sources** that confirm the official narrative
- **Opposing sources** that contradict it (conspiracy theories with partial evidence, declassified documents, witness testimony)
- **Ambiguous sources** that neither confirm nor deny

A naive RAG system will hallucinate a single confident answer. This system instead **debates both sides** using specialized agents, measures confidence adversarially, and loops until it is sure — or escalates to a human if it cannot be.

### Core Design Principle

> **"If the system cannot beat its own devil's advocate, it is not confident enough to answer."**

Every answer is challenged by an agent whose sole job is to disprove it. Only when one side accumulates enough evidence to overcome adversarial pressure (confidence ≥ 90%) does the system commit to an answer.

### What Makes This Non-Trivial

| Challenge | How This System Addresses It |
|---|---|
| Sources contradict each other | Adversarial agents explicitly surface contradictions |
| Some sources appear relevant but aren't | Source Credibility Scorer filters before debate |
| Systems tend toward overconfidence | Anti-Query Agent is structurally required to challenge every answer |
| Insufficient evidence must be detected | Evaluator can return `INSUFFICIENT_EVIDENCE` as a valid conclusion |
| Multiple interpretations exist | Both sides present interpretations; Evaluator scores overlap |

---

## 2. FULL SYSTEM TOPOLOGY

```
╔══════════════════════════════════════════════════════════════════════════════╗
║                          INGRESS LAYER                                       ║
║                                                                              ║
║   User / API Client                                                          ║
║   { query, session_id, max_loops?, hil_enabled? }                           ║
╚═══════════════════════════════════╤══════════════════════════════════════════╝
                                    │
                                    ▼
╔══════════════════════════════════════════════════════════════════════════════╗
║  AGENT 0 — ROUTER / ORCHESTRATOR                                             ║
║  Validates query → normalises → assigns session → spawns parallel agents    ║
║  Tracks loop_count (0 → max 3) → decides ANSWER or HIL                     ║
╚═══════════════╤═══════════════════════════════╤════════════════════════════╝
                │                               │
    ┌───────────▼──────────┐       ┌────────────▼──────────┐
    │  AGENT 1             │       │  AGENT 2               │
    │  QUERY AGENT         │       │  ANTI-QUERY AGENT      │
    │                      │       │                        │
    │  "What evidence      │       │  "What evidence        │
    │   supports the       │       │   contradicts the      │
    │   claim?"            │       │   claim?"              │
    │                      │       │                        │
    │  Searches corpus     │       │  Searches corpus for   │
    │  for supporting      │       │  contradicting         │
    │  documents           │       │  documents             │
    └───────────┬──────────┘       └────────────┬──────────┘
                │                               │
    ┌───────────▼──────────┐       ┌────────────▼──────────┐
    │  Source Credibility  │       │  Source Credibility    │
    │  Scorer (shared)     │       │  Scorer (shared)       │
    │                      │       │                        │
    │  Scores each doc:    │       │  Scores each doc:      │
    │  reliability,        │       │  reliability,          │
    │  recency, bias       │       │  recency, bias         │
    └───────────┬──────────┘       └────────────┬──────────┘
                │                               │
    ┌───────────▼──────────┐       ┌────────────▼──────────┐
    │  AGENT 3             │       │  AGENT 4               │
    │  SUPPORTING AGENT    │       │  OPPOSING AGENT        │
    │                      │       │                        │
    │  Debates FOR the     │       │  Debates AGAINST the   │
    │  claim using         │       │  claim using           │
    │  supporting docs     │       │  contradicting docs    │
    │                      │       │                        │
    │  Produces:           │       │  Produces:             │
    │  • Reasoning chain   │       │  • Reasoning chain     │
    │  • Evidence map      │       │  • Evidence map        │
    │  • Claim strength    │       │  • Counterclaims       │
    └───────────┬──────────┘       └────────────┬──────────┘
                │                               │
                └───────────────┬───────────────┘
                                │
                    ┌───────────▼───────────┐
                    │  AGENT 4.5            │
                    │  TEMPORAL DRIFT AGENT │
                    │                       │
                    │  Maps evidence onto   │
                    │  chronological        │
                    │  timeline → detects   │
                    │  consensus shifts     │
                    │  across eras          │
                    │                       │
                    │  Produces:            │
                    │  • Era-segmented      │
                    │    confidence scores  │
                    │  • Narrative drift    │
                    │    report             │
                    └───────────┬───────────┘
                                │
                    ┌───────────▼───────────┐
                    │  AGENT 5              │
                    │  EVALUATOR AGENT      │
                    │                       │
                    │  Reads both sides +   │
                    │  temporal drift →     │
                    │  Scores confidence    │
                    │  for SUPPORTING or    │
                    │  OPPOSING side        │
                    │                       │
                    │  Confidence ≥ 90%?    │
                    └───────────┬───────────┘
                                │
              ┌─────────────────┼─────────────────┐
              │ YES             │ NO (loop < 3)    │ NO (loop = 3)
              ▼                 ▼                  ▼
        ┌───────────┐   ┌──────────────┐   ┌──────────────────┐
        │  OUTPUT   │   │  Loop back   │   │  AGENT 6         │
        │  Formatted│   │  to Router   │   │  HUMAN EVALUATOR │
        │  Answer + │   │  fetch NEW   │   │  (HIL)           │
        │  Evidence │   │  sources     │   │                  │
        └───────────┘   └──────────────┘   │  Receives full   │
                                           │  reasoning from  │
                                           │  both sides      │
                                           └──────────────────┘
```

---

## 3. INPUT SLOT

```json
## INPUT

{
  "session_id": "uuid-v4",
  "query": "Subhash Chandra Bose died in a plane crash",
  "domain": "history",
  "max_loops": 3,
  "confidence_threshold": 0.90,
  "hil_enabled": true,
  "source_preferences": ["wikipedia", "hotpotqa", "fever"],
  "timestamp": "2024-01-15T10:30:00Z",
  "metadata": {
    "submitted_by": "user_id_or_api_client",
    "priority": "standard"
  }
}
```

**Field Definitions:**

| Field | Type | Required | Description |
|---|---|---|---|
| `session_id` | UUID | Yes | Unique identifier for this query session; used for idempotency and audit |
| `query` | string | Yes | The claim or question to be evaluated (max 512 chars) |
| `domain` | enum | Yes | `history` — determines which corpus to search |
| `max_loops` | int | No | Max adversarial loops before HIL (default: 3) |
| `confidence_threshold` | float | No | Minimum confidence to auto-answer (default: 0.90) |
| `hil_enabled` | bool | No | Whether HIL escalation is allowed (default: true) |
| `source_preferences` | list | No | Preferred corpus sources to prioritize |
| `timestamp` | ISO 8601 | Yes | Request time; used for source recency scoring |

---

## 4. AGENT ROLE DEFINITIONS

---

### AGENT 0 — ROUTER / ORCHESTRATOR

**Responsibility:** The central brain. It receives the user query, manages the entire adversarial loop, and decides when to output an answer or escalate to HIL.

**Inputs:**
- Raw user query
- Session metadata

**Outputs:**
- Normalized query + anti-query to Query Agent and Anti-Query Agent
- Final answer (if confidence met)
- HIL package (if max loops exceeded)

**Authority:**
- Sole authority over loop termination
- Manages `loop_count` state
- Can abort loop early if Evaluator returns `INSUFFICIENT_EVIDENCE` with high confidence

**Per-loop behavior:**
```
loop_count = 0
WHILE loop_count < max_loops:
    1. Generate anti-query from original query
    2. Spawn Query Agent + Anti-Query Agent in PARALLEL
    3. Wait for both to return source bundles
    4. Spawn Supporting Agent + Opposing Agent in PARALLEL
    5. Wait for both reasoning chains
    6. Send both to Evaluator Agent
    7. Receive confidence score
    8. IF confidence >= threshold → BREAK → emit answer
    9. ELSE → loop_count += 1 → continue with new source seeds

IF loop_count == max_loops AND confidence < threshold:
    → ESCALATE to HIL Agent
```

**Anti-Query Generation Logic:**
```
Original:  "Subhash Chandra Bose died in a plane crash"
Anti-query: "Subhash Chandra Bose did NOT die in a plane crash"

Mechanism:
  - Prepend negation ("did NOT", "never", "is false that")
  - For comparative claims: flip the comparison direction
  - For existence claims: negate the existence
```

---

### AGENT 1 — QUERY AGENT

**Responsibility:** Find evidence that **supports** the original claim.

**Inputs:**
- Normalized query
- Loop iteration number (used to diversify sources across loops)
- Excluded source IDs from previous loops (to avoid repetition)

**Process:**
```
1. Decompose query into search terms:
   - Named entities: [Subhash Chandra Bose, plane crash, death]
   - Time markers: [1945, Taipei, Taiwan]
   - Event type: [death, accident, military]

2. Search corpus (BM25 + semantic search):
   - Wikipedia Dump → top-K relevant articles
   - HotpotQA → multi-hop supporting facts
   - FEVER → labelled SUPPORTS evidence
   - Historical QA → specific dated claims

3. For each retrieved document:
   - Extract relevant passages (chunk size: 512 tokens)
   - Tag: source_id, source_type, publication_date, author_type

4. Return: Supporting Source Bundle (top 10 documents)
```

**Outputs:**
```json
{
  "agent": "query_agent",
  "loop": 1,
  "query": "Subhash Chandra Bose died in a plane crash",
  "sources": [
    {
      "source_id": "wiki_bose_001",
      "source_type": "wikipedia",
      "title": "Death of Subhash Chandra Bose",
      "passage": "Bose died on 18 August 1945 from third-degree burns suffered in a plane crash in Taipei...",
      "publication_date": "2023-11-01",
      "author_type": "encyclopedic",
      "raw_credibility_score": null
    }
  ]
}
```

---

### AGENT 2 — ANTI-QUERY AGENT

**Responsibility:** Find evidence that **contradicts** the original claim.

**Inputs:**
- Anti-query (negated version of original claim)
- Loop iteration number
- Excluded source IDs from previous loops

**Process:**
```
1. Decompose anti-query into adversarial search terms:
   - "Bose did not die in crash"
   - "Bose survived", "Bose seen after 1945"
   - "Gumnami Baba", "Netaji alive", "plane crash staged"

2. Search corpus with adversarial framing:
   - FEVER → labelled REFUTES evidence
   - Wikipedia → Controversy/Conspiracy sections
   - HotpotQA → multi-hop contradicting facts
   - Supplementary: Declassified government docs (if available)

3. Extract passages that:
   - Directly contradict the claim
   - Cast doubt on the claim's reliability
   - Present alternative narratives

4. Return: Opposing Source Bundle (top 10 documents)
```

**Outputs:** Same schema as Query Agent, but `"agent": "anti_query_agent"` and passages are contradicting.

---

### SHARED MODULE — SOURCE CREDIBILITY SCORER

**Responsibility:** Score each retrieved document for reliability before it enters the debate. This is a **shared deterministic module** (not an LLM agent) used by both Agent 1 and Agent 2.

**Scoring Dimensions:**

| Dimension | Weight | Scoring Logic |
|---|---|---|
| **Source Type** | 35% | Peer-reviewed=1.0, Encyclopedia=0.85, Govt doc=0.80, News=0.65, Blog=0.30, Undated=0.10 |
| **Recency** | 20% | Score = 1.0 − (years_old / 100), floored at 0.2 |
| **Author Authority** | 25% | Academic/Historian=1.0, Journalist=0.70, Anonymous=0.30, Commercial=0.10 |
| **Citation Density** | 20% | ≥10 citations=1.0, 5–9=0.75, 1–4=0.50, 0=0.10 |

**Final Credibility Score:** Weighted sum of the above four dimensions (0.0–1.0)

**Filtering Rule:**
- Credibility score < 0.25 → **DISCARD** (too unreliable for debate)
- Credibility score 0.25–0.50 → **FLAG as LOW_RELIABILITY** (included but flagged)
- Credibility score > 0.50 → **ACCEPT**

**Bias Detection (Rule-Based):**
```
IF source_url contains [.org/.com selling products] → apply bias penalty −0.20
IF author_type = "partisan_outlet" → apply bias penalty −0.15
IF title contains ["proves", "definitely", "100%"] → flag as OVERCLAIMING
```

---

### AGENT 3 — SUPPORTING AGENT

**Responsibility:** Construct the strongest possible **argument in favor** of the original claim using only the credibility-scored supporting sources.

**Inputs:**
- Scored Supporting Source Bundle from Agent 1
- Original query
- Previous loop's opposing reasoning (for counter-rebuttal in loops 2+)

**Process:**
```
PROMPT TEMPLATE:
"You are an expert historical analyst tasked with building the
strongest evidence-based argument that: [QUERY].

You have access to the following sources (with credibility scores):
[SOURCE_BUNDLE]

Your task:
1. Identify the 3–5 strongest pieces of evidence from these sources
2. For each piece of evidence, explicitly cite the source_id
3. Address the strongest potential counterargument
4. Rate your own argument strength: LOW / MEDIUM / HIGH
5. List any gaps or uncertainties in your case

Do NOT fabricate evidence. If sources are insufficient, say so.
Format your reasoning as structured JSON."
```

**Outputs:**
```json
{
  "agent": "supporting_agent",
  "loop": 1,
  "claim": "Subhash Chandra Bose died in a plane crash",
  "reasoning_chain": [
    {
      "step": 1,
      "argument": "Multiple independent eyewitness accounts from Taipei confirm Bose was aboard the plane",
      "evidence": ["wiki_bose_001", "hotpot_bose_023"],
      "strength": "HIGH",
      "credibility_weighted": 0.84
    },
    {
      "step": 2,
      "argument": "Japanese military records corroborate the crash on 18 August 1945",
      "evidence": ["fever_s003"],
      "strength": "HIGH",
      "credibility_weighted": 0.79
    }
  ],
  "overall_claim_strength": "HIGH",
  "uncertainties": ["No independent Western autopsy was conducted"],
  "evidence_gaps": ["No physical remains were conclusively identified"],
  "self_rated_confidence": 0.82
}
```

---

### AGENT 4 — OPPOSING AGENT

**Responsibility:** Construct the strongest possible **argument against** the original claim using the credibility-scored opposing sources.

**Inputs:**
- Scored Opposing Source Bundle from Agent 2
- Anti-query
- Previous loop's supporting reasoning (for counter-rebuttal in loops 2+)

**Process:** Same structure as Supporting Agent but framed adversarially.

```
PROMPT TEMPLATE:
"You are an expert historical skeptic tasked with challenging the
claim: [QUERY].

You have access to the following sources (with credibility scores):
[OPPOSING_SOURCE_BUNDLE]

Your task:
1. Identify the 3–5 strongest pieces of evidence that cast doubt on the claim
2. For each, explicitly cite the source_id
3. Identify specific weaknesses in the pro-claim evidence if known
4. Rate your argument strength: LOW / MEDIUM / HIGH
5. List what evidence would be needed to conclusively disprove the claim

Do NOT fabricate evidence. If sources are insufficient, say so."
```

**Outputs:** Same schema as Supporting Agent, but represents the opposing perspective.

---

### AGENT 4.5 — TEMPORAL DRIFT AGENT

**Responsibility:** In history, narratives change over time as new files are declassified. A major flaw in generic RAG (Retrieval-Augmented Generation) systems is that they treat a document written in 1950 and a document written in 2020 as equal points of data.

This agent maps the retrieved data points onto a chronological timeline and looks for shifts in consensus. For example:

- 1945–1950: High consensus on the plane crash (initial official reports).
- 1970s–1990s: Rising counter-narratives and dissent due to regional political movements and fresh witness testimonies.
- 2010s: Declassification of files by the Indian government adding new layers of nuance.

**Why this gives you an edge:** Your Evaluator agent won't just output a static confidence score. It can say: "The supporting side has a 95% confidence score based on official documents up to 1970, but the anti-query side gains a strong evidentiary foothold post-2016 declassifications." This makes the system incredibly smart.

---

### AGENT 5 — EVALUATOR AGENT

**Responsibility:** The most critical agent. It reads both sides' reasoning and assigns a calibrated confidence score to determine if one side has won the debate.

**Inputs:**
- Full reasoning chain from Supporting Agent
- Full reasoning chain from Opposing Agent
- Loop number
- Original query

**Evaluation Criteria:**

```
1. EVIDENCE QUALITY DELTA
   Compare the average credibility-weighted score of supporting vs opposing evidence.
   Delta > 0.3 in favor of one side → strong indicator

2. ARGUMENT COVERAGE
   Does the winning side address the other side's strongest point?
   YES → +0.10 to confidence
   NO  → −0.15 to confidence

3. SOURCE COUNT ASYMMETRY
   If one side has ≥ 3x more credible sources → apply asymmetry bonus

4. CONTRADICTION DETECTION
   Are there direct factual contradictions between sources?
   NONE    → normal scoring
   PARTIAL → confidence capped at 0.85
   SEVERE  → confidence capped at 0.70, flag CONTRADICTORY_SOURCES

5. UNCERTAINTY PENALTY
   Each acknowledged uncertainty from Supporting Agent → −0.03
   Each acknowledged uncertainty from Opposing Agent  → −0.03

6. OVERCLAIMING PENALTY
   If either agent makes claims not traceable to a source_id → −0.10
```

**Confidence Calculation:**
```
base_score = (supporting_strength_score − opposing_strength_score + 1.0) / 2.0

adjusted_score = base_score
  + coverage_bonus
  + asymmetry_bonus
  − contradiction_cap_adjustment
  − uncertainty_penalty
  − overclaiming_penalty

final_confidence = clamp(adjusted_score, 0.0, 1.0)
winner = "SUPPORTING" if adjusted_score > 0.5 else "OPPOSING"
```

**Special Verdicts:**
- If both sides score within ±0.05 of each other → `"verdict": "INSUFFICIENT_EVIDENCE"`
- If both agents flagged evidence gaps → `"verdict": "GENUINELY_AMBIGUOUS"`

**Outputs:**
```json
{
  "agent": "evaluator_agent",
  "loop": 1,
  "session_id": "uuid-v4",
  "winner": "SUPPORTING",
  "confidence": 0.87,
  "threshold_met": false,
  "verdict": "LEANING_SUPPORTING",
  "supporting_score": 0.82,
  "opposing_score": 0.61,
  "delta": 0.21,
  "contradiction_flags": ["Source fever_s007 contradicts wiki_bose_001 on crash location"],
  "uncertainty_summary": "No independent Western autopsy exists; Gumnami Baba theory not conclusively disproven",
  "recommendation": "LOOP — fetch additional sources on Japanese military records and Nehru Commission findings"
}
```

---

### AGENT 6 — HUMAN EVALUATOR (HIL)

**Responsibility:** When the system cannot reach confidence ≥ 90% after `max_loops` iterations, the full debate package is handed to a human expert who makes the final call.

**Triggered When:**
- `loop_count == max_loops` AND `confidence < threshold`
- OR `verdict == "GENUINELY_AMBIGUOUS"` on any loop (optional fast-escalation)

**HIL Package Contents:**
```json
{
  "escalation_type": "HIL",
  "session_id": "uuid-v4",
  "query": "Subhash Chandra Bose died in a plane crash",
  "total_loops_completed": 3,
  "best_confidence_achieved": 0.86,
  "best_winner": "SUPPORTING",
  "all_loop_summaries": [
    { "loop": 1, "confidence": 0.72, "winner": "SUPPORTING" },
    { "loop": 2, "confidence": 0.81, "winner": "SUPPORTING" },
    { "loop": 3, "confidence": 0.86, "winner": "SUPPORTING" }
  ],
  "full_supporting_reasoning": { ... },
  "full_opposing_reasoning": { ... },
  "all_sources_used": [ ... ],
  "contradiction_flags": [ ... ],
  "evaluator_uncertainty_notes": "...",
  "recommended_additional_sources": ["Nehru Commission Report", "Shah Nawaz Committee Report"],
  "hil_instructions": "Please review the above reasoning from both sides and provide your verdict."
}
```

**HIL Interface:** A structured form/API where the human evaluator can:
- Select `SUPPORTING` / `OPPOSING` / `INSUFFICIENT_EVIDENCE`
- Add written justification
- Override confidence score
- Request re-analysis with new sources

---

## 5. DATA SOURCES & CORPUS

### Historical Domain Corpus

| Source | Type | Coverage | Retrieval Method | Credibility Tier |
|---|---|---|---|---|
| **Wikipedia Dump** | Encyclopedia | Broad historical events | BM25 + Vector search | HIGH (0.80–0.90) |
| **HotpotQA** | Multi-hop QA dataset | Complex historical facts requiring multi-step reasoning | BM25 | HIGH (0.75–0.85) |
| **FEVER** | Fact verification dataset | Claims labeled SUPPORTS / REFUTES / NOT ENOUGH INFO | Direct label lookup | HIGH (0.80–0.90) |
| **TriviaQA** | QA dataset | Historical trivia with document context | BM25 | MEDIUM (0.60–0.75) |
| **HistoricalQA** | Domain QA | Specific dated historical claims | BM25 + Vector search | HIGH (0.75–0.85) |

### Why These Sources Work for Adversarial Design

- **FEVER** is uniquely valuable: it already labels documents as either `SUPPORTS` or `REFUTES` a claim. Query Agent prefers `SUPPORTS`-labeled documents; Anti-Query Agent prefers `REFUTES`-labeled documents.
- **HotpotQA** contains multi-hop reasoning chains — ideal for complex historical causality.
- **Wikipedia Dump** is the broadest but must be credibility-scored carefully (vandalism, recency).

### Source Indexing (Local, No Cloud Required)

```
Indexing Stack:
  • Vector Store: ChromaDB (local, persistent)
  • BM25 Engine: BM25Okapi (rank_bm25 Python library)
  • Embedding Model: sentence-transformers (all-MiniLM-L6-v2, runs locally)
  
Document Schema in Index:
{
  "doc_id": "wiki_bose_001",
  "source": "wikipedia",
  "title": "Death of Subhash Chandra Bose",
  "text": "...",
  "date": "2023-11",
  "author_type": "encyclopedic",
  "fever_label": null,
  "embedding": [...]
}
```

---

## 6. ORCHESTRATOR & CONTROL FLOW

### Complete Loop Sequence Diagram

```
SESSION START
     │
     ▼
[Router] Validate + Normalize Query
     │
     ├─ Generate: anti_query = negate(query)
     ├─ Initialize: loop_count = 0, session_log = []
     └─ Initialize: excluded_source_ids = []
     │
     ▼
┌─────────────────── ADVERSARIAL LOOP ───────────────────────┐
│                                                             │
│  [PARALLEL — both spawn simultaneously]                    │
│  ┌──────────────────┐       ┌──────────────────────┐       │
│  │  Query Agent     │       │  Anti-Query Agent    │       │
│  │  search(query,   │       │  search(anti_query,  │       │
│  │  exclude=used)   │       │  exclude=used)       │       │
│  └────────┬─────────┘       └──────────┬───────────┘       │
│           │                            │                    │
│  [Source Credibility Scorer — shared]  │                    │
│  ┌────────▼─────────┐       ┌──────────▼───────────┐       │
│  │  Score + Filter  │       │  Score + Filter      │       │
│  │  Supporting Docs │       │  Opposing Docs       │       │
│  └────────┬─────────┘       └──────────┬───────────┘       │
│           │                            │                    │
│  [PARALLEL — both spawn simultaneously]                    │
│  ┌────────▼─────────┐       ┌──────────▼───────────┐       │
│  │  Supporting      │       │  Opposing Agent      │       │
│  │  Agent           │       │                      │       │
│  │  Build FOR case  │       │  Build AGAINST case  │       │
│  └────────┬─────────┘       └──────────┬───────────┘       │
│           │                            │                    │
│           └──────────────┬─────────────┘                    │
│                          │                                  │
│               ┌──────────▼──────────┐                      │
│               │ Temporal Drift Agent│                      │
│               │ Map evidence to     │                      │
│               │ timeline → detect   │                      │
│               │ consensus shifts    │                      │
│               └──────────┬──────────┘                      │
│                          │                                  │
│               ┌──────────▼──────────┐                      │
│               │   Evaluator Agent   │                      │
│               │   Score confidence  │                      │
│               └──────────┬──────────┘                      │
│                          │                                  │
│          ┌───────────────┼───────────────┐                  │
│          │               │               │                  │
│    conf ≥ 0.90    conf < 0.90      GENUINELY               │
│          │          loop < 3        AMBIGUOUS               │
│          │               │               │                  │
│       OUTPUT          loop++        → HIL (fast)            │
│                    add used srcs                            │
│                    to excluded                              │
│                          │                                  │
│            [loop_count == max_loops?]                       │
│              YES → HIL                                      │
│              NO  → back to top                              │
└─────────────────────────────────────────────────────────────┘
```

### State Managed by Orchestrator

```python
class SessionState:
    session_id: str
    query: str
    anti_query: str
    loop_count: int = 0
    max_loops: int = 3
    confidence_threshold: float = 0.90
    
    # Loop history
    loop_logs: List[LoopLog] = []
    
    # Source tracking (avoid re-fetching same docs)
    used_source_ids: Set[str] = set()
    
    # Best result so far
    best_confidence: float = 0.0
    best_winner: str = None
    best_reasoning: dict = None
    
    # Termination
    status: str = "IN_PROGRESS"  # IN_PROGRESS | ANSWERED | HIL_ESCALATED
```

### Loop Log (per iteration)

```python
class LoopLog:
    loop_number: int
    supporting_sources: List[Source]
    opposing_sources: List[Source]
    supporting_reasoning: ReasoningChain
    opposing_reasoning: ReasoningChain
    evaluator_result: EvaluatorResult
    timestamp: datetime
    duration_ms: int
```

---

## 7. COMMUNICATION MODEL (MESSAGE SCHEMAS)

All agents communicate via **typed Python dataclasses** passed directly (no message queue — simple function calls in the orchestrator, optionally async).

### Core Message Types

```python
@dataclass
class QueryResult:
    agent: str                    # "query_agent" | "anti_query_agent"
    session_id: str
    loop: int
    query: str
    sources: List[Source]

@dataclass
class Source:
    source_id: str
    source_type: str              # "wikipedia" | "hotpotqa" | "fever" | ...
    title: str
    passage: str
    publication_date: str
    author_type: str
    credibility_score: float      # 0.0–1.0, assigned by Scorer
    credibility_tier: str         # "ACCEPT" | "FLAG" | "DISCARD"
    fever_label: Optional[str]    # "SUPPORTS" | "REFUTES" | None

@dataclass
class ReasoningChain:
    agent: str                    # "supporting_agent" | "opposing_agent"
    session_id: str
    loop: int
    claim: str
    steps: List[ReasoningStep]
    overall_strength: str         # "LOW" | "MEDIUM" | "HIGH"
    self_confidence: float        # 0.0–1.0
    uncertainties: List[str]
    evidence_gaps: List[str]

@dataclass
class ReasoningStep:
    step_number: int
    argument: str
    evidence: List[str]           # List of source_ids
    strength: str
    credibility_weighted_score: float

@dataclass
class EvaluatorResult:
    session_id: str
    loop: int
    winner: str                   # "SUPPORTING" | "OPPOSING" | "NONE"
    confidence: float             # 0.0–1.0
    threshold_met: bool
    verdict: str                  # "CONFIDENT" | "LEANING_SUPPORTING" | "LEANING_OPPOSING" 
                                  # | "INSUFFICIENT_EVIDENCE" | "GENUINELY_AMBIGUOUS"
    supporting_score: float
    opposing_score: float
    contradiction_flags: List[str]
    uncertainty_summary: str
    recommendation: str           # Guidance for next loop

@dataclass
class FinalAnswer:
    session_id: str
    query: str
    answer: str                   # "SUPPORTED" | "REFUTED" | "INSUFFICIENT_EVIDENCE"
    confidence: float
    winner: str
    conclusion: str               # Human-readable summary
    evidence_map: List[EvidenceMapEntry]
    contradictions: List[str]
    uncertainties: List[str]
    loops_completed: int
    answered_by: str              # "SYSTEM" | "HIL"

@dataclass
class EvidenceMapEntry:
    claim: str
    source_id: str
    source_title: str
    passage: str
    credibility_score: float
    side: str                     # "SUPPORTING" | "OPPOSING"
```

---

## 8. CONFIDENCE LOOP & TERMINATION CRITERIA

### Loop Termination Decision Tree

```
After each Evaluator run:

IF confidence >= 0.90:
    → TERMINATE → emit FinalAnswer (SYSTEM)
    
ELSE IF verdict == "GENUINELY_AMBIGUOUS" AND hil_enabled:
    → FAST-ESCALATE to HIL (don't waste loops on genuinely ambiguous cases)
    
ELSE IF loop_count < max_loops:
    → CONTINUE LOOP
    → Guidance: Evaluator's `recommendation` field tells next agents what to look for
    → Source diversification: exclude already-used source_ids
    → Anti-query may be refined: if opposing lost badly, tighten the anti-query
    
ELSE:  # loop_count == max_loops AND confidence < threshold
    → ESCALATE to HIL
    → Package best reasoning achieved so far
```

### Source Diversification Across Loops

```
Loop 1: Default BM25 + Vector search
Loop 2: Expand search terms, use Evaluator's `recommendation` as query hint
         Example: If evaluator says "lacking Japanese military records",
                  re-query with "Japanese military Taipei 1945 crash records"
Loop 3: Broaden to all corpus sources, lower minimum credibility threshold
         from 0.25 to 0.15 (accept more sources when desperate)
```

### Budget Control

| Resource | Limit | Action on Breach |
|---|---|---|
| Max loops per session | 3 | Escalate to HIL |
| Max sources per agent per loop | 10 | Truncate to top-10 by credibility |
| Max reasoning tokens per agent | 2000 | Truncate and flag |
| Max total session duration | 120 seconds | Return best result so far + warning |
| LLM calls per session | 15 (2 agents × 2 sides + 1 temporal drift × 3 loops) | Hard cap; HIL if not resolved |

---

## 9. HUMAN-IN-THE-LOOP (HIL)

### When HIL is Triggered

1. **Loop exhaustion:** After 3 loops, confidence still < 90%
2. **Fast escalation:** `verdict == "GENUINELY_AMBIGUOUS"` at any loop (both sides equally strong)
3. **Safety override:** If any source is flagged as potentially fabricated or dangerous misinformation

### What the Human Receives

The HIL package is a self-contained document containing:

```
┌─────────────────────────────────────────────────────────┐
│  SESSION: [session_id]                                   │
│  QUERY: "Subhash Chandra Bose died in a plane crash"    │
│  LOOPS COMPLETED: 3                                      │
│  BEST SYSTEM CONFIDENCE: 86% (leaning SUPPORTING)       │
├─────────────────────────────────────────────────────────┤
│  LOOP 1 SUMMARY                                          │
│    Confidence: 72% → Winner: SUPPORTING                 │
│    Key contradiction: Crash location disputed           │
│                                                          │
│  LOOP 2 SUMMARY                                          │
│    Confidence: 81% → Winner: SUPPORTING                 │
│    New evidence: Japanese military records added         │
│                                                          │
│  LOOP 3 SUMMARY                                          │
│    Confidence: 86% → Winner: SUPPORTING                 │
│    Remaining gap: No Western autopsy; Gumnami Baba      │
├─────────────────────────────────────────────────────────┤
│  SUPPORTING CASE (condensed)                             │
│    • Eyewitness accounts from Taipei (HIGH credibility)  │
│    • Japanese military crash records (HIGH)              │
│    • Indian government commission findings (HIGH)        │
├─────────────────────────────────────────────────────────┤
│  OPPOSING CASE (condensed)                               │
│    • Gumnami Baba identity never conclusively ruled out  │
│    • No independent Western autopsy (MEDIUM weight)     │
│    • Some Indian historians dispute official narrative   │
├─────────────────────────────────────────────────────────┤
│  CONTRADICTIONS DETECTED                                 │
│    1. Source A says crash in Taipei; Source B says       │
│       Taihoku (different names for same city — resolved) │
│    2. Ashes claimed to be Bose's disputed by family     │
├─────────────────────────────────────────────────────────┤
│  HUMAN EVALUATOR ACTION REQUIRED:                        │
│  [ ] SUPPORT THE CLAIM (confidence ___%)                 │
│  [ ] REFUTE THE CLAIM (confidence ___%)                  │
│  [ ] INSUFFICIENT EVIDENCE                               │
│  [ ] REQUEST RE-ANALYSIS WITH SOURCES: ___________       │
│  Written justification: ________________________________  │
└─────────────────────────────────────────────────────────┘
```

### HIL Response Schema

```json
{
  "hil_decision": "SUPPORTED",
  "hil_confidence": 0.88,
  "hil_justification": "Multiple corroborating official sources. Gumnami Baba theory lacks sufficient evidence.",
  "evaluated_by": "historian_evaluator_id",
  "evaluated_at": "2024-01-15T12:00:00Z",
  "additional_sources_requested": false
}
```

---

## 10. PRODUCTION-GRADE REQUIREMENTS

### Latency

| Component | Target | Degraded Mode |
|---|---|---|
| Router + query normalization | < 500ms | — |
| Query + Anti-Query Agent (parallel) | < 5s per loop | Return top-5 instead of top-10 |
| Supporting + Opposing Agent (parallel) | < 15s per loop | Truncate reasoning to 3 steps |
| Evaluator Agent | < 5s | Return best-effort score |
| **Total per loop** | **< 25s** | **< 45s** |
| **Full session (3 loops)** | **< 75s** | **< 135s** |

### Reliability

- If Query Agent returns 0 sources → Evaluator returns `INSUFFICIENT_EVIDENCE` immediately
- If Supporting or Opposing Agent fails → retry once; if still fails, use partial reasoning
- If Evaluator Agent fails → skip loop, increment count, retry at next loop
- If ALL agents fail in one loop → log error, move to HIL immediately

### Idempotency

```
Same session_id → same answer (given same corpus state)

Mechanism:
  - All inputs are hashed (SHA256 of session_id + query + loop_count + source_ids_used)
  - Results cached in session_log
  - On duplicate session_id: return cached result immediately
```

### Configurability

```yaml
# config.yaml — all thresholds externally configurable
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

### Observability

Every agent emits structured logs:
```json
{
  "timestamp": "2024-01-15T10:30:15Z",
  "session_id": "uuid-v4",
  "agent": "evaluator_agent",
  "loop": 2,
  "event": "EVALUATION_COMPLETE",
  "confidence": 0.81,
  "duration_ms": 3420,
  "sources_evaluated": 18,
  "contradictions_found": 2
}
```

**Key Metrics to Track:**
- `confidence_by_loop` — improvement curve per session
- `hil_escalation_rate` — % of sessions needing human intervention
- `avg_loops_to_confidence` — system efficiency
- `source_credibility_distribution` — corpus quality monitor
- `contradiction_detection_rate` — adversarial system effectiveness

### Auditability & Replay

Every session produces an **Audit Record**:
```json
{
  "audit_id": "uuid-v4",
  "session_id": "uuid-v4",
  "query": "...",
  "all_loops": [
    {
      "loop": 1,
      "supporting_sources": [...],
      "opposing_sources": [...],
      "supporting_reasoning": {...},
      "opposing_reasoning": {...},
      "evaluator_result": {...}
    }
  ],
  "final_answer": {...},
  "answered_by": "SYSTEM",
  "total_duration_ms": 67430
}
```

Stored in: Local JSON files or SQLite DB (no cloud needed)  
Replay: Feed same `session_id` → system re-runs from audit record

### Explainability

Every output claim is traceable to a specific `source_id` with the exact passage used.  
The `evidence_map` in the output explicitly links each claim → source → credibility score.

### Safety Controls

1. **Hallucination guard:** Supporting/Opposing Agents required to cite `source_id` for every claim. Uncited claims → `−0.10` evaluator penalty and flagged in output.
2. **Overclaiming guard:** Evaluator detects claims that go beyond what sources state.
3. **Bias detection:** Source Credibility Scorer applies penalty for commercial/partisan sources.
4. **Misinformation shield:** If a source is labeled `REFUTES` in FEVER but the agent uses it to support the claim → flag and penalize.
5. **Loop bomb prevention:** Hard cap at `max_loops = 3` regardless of confidence trajectory.

---

## 11. OUTPUT CONTRACT

```json
## OUTPUT CONTRACT

{
  "session_id": "uuid-v4",
  "query": "Subhash Chandra Bose died in a plane crash",
  "answer": "SUPPORTED",
  "confidence": 0.91,
  "confidence_label": "HIGH",
  "answered_by": "SYSTEM",
  "loops_completed": 2,
  "conclusion": "The available historical evidence strongly supports that Subhash Chandra Bose died in a plane crash in Taipei on 18 August 1945. Multiple corroborating sources including Japanese military records, eyewitness testimony, and Indian government commission findings align on this account. The opposing narrative (Gumnami Baba theory) could not be supported by credible sources.",
  
  "evidence_map": [
    {
      "claim": "Bose was on a Japanese military plane on 18 August 1945",
      "source_id": "wiki_bose_001",
      "source_title": "Death of Subhash Chandra Bose - Wikipedia",
      "passage": "Bose boarded a Japanese military aircraft...",
      "credibility_score": 0.85,
      "side": "SUPPORTING"
    },
    {
      "claim": "Japanese military records corroborate the crash",
      "source_id": "fever_s003",
      "source_title": "FEVER Dataset — Japanese Records Taipei 1945",
      "passage": "The Japanese military log entry for 18 August...",
      "credibility_score": 0.80,
      "side": "SUPPORTING"
    }
  ],
  
  "contradictions": [
    "Bose's ashes were disputed by his family",
    "No independent Western autopsy was conducted"
  ],
  
  "uncertainties": [
    "Gumnami Baba identity was never conclusively ruled out by DNA testing",
    "Some classified Indian government files remain undisclosed"
  ],
  
  "discarded_sources": [
    {
      "source_id": "blog_001",
      "reason": "Credibility score 0.15 (below threshold) — anonymous blog, no citations"
    }
  ],
  
  "metadata": {
    "total_sources_evaluated": 22,
    "accepted_sources": 18,
    "discarded_sources": 4,
    "contradiction_count": 2,
    "total_duration_ms": 52300,
    "timestamp": "2024-01-15T10:31:55Z"
  }
}
```

### Answer Value Definitions

| `answer` | Meaning |
|---|---|
| `SUPPORTED` | Evidence strongly favors the claim (confidence ≥ threshold, winner = SUPPORTING) |
| `REFUTED` | Evidence strongly contradicts the claim (confidence ≥ threshold, winner = OPPOSING) |
| `INSUFFICIENT_EVIDENCE` | System cannot determine either way — not enough credible sources |
| `GENUINELY_AMBIGUOUS` | Sufficient evidence exists on both sides; cannot be resolved automatically |
| `HIL_PENDING` | Escalated to human; awaiting response |
| `HIL_RESOLVED` | Human evaluator has made the final call |

---

## 12. FUNCTIONAL BEHAVIOR MATRIX

| Scenario | System Behavior |
|---|---|
| Clearly consistent evidence (all sources agree) | Loop 1: confidence ≥ 90% → immediate answer |
| Partially contradictory sources | Loop 1–2: contradiction detected, penalized; resolves if one side dominates |
| Key sources are unreliable/biased | Source Credibility Scorer discards/flags them; they carry low weight |
| Relevant evidence exists but is incomplete | Uncertainty penalty applied; may not reach threshold; loops for more sources |
| Sources appear relevant but wrong population/time | Credibility scorer penalizes; Evaluator flags as non-applicable |
| Evidence supports multiple interpretations | Verdict: `GENUINELY_AMBIGUOUS`; fast-escalate to HIL |
| Confidence must be reduced due to uncertainty | Uncertainty penalty in Evaluator reduces score automatically |
| Correct outcome is `INSUFFICIENT_EVIDENCE` | Evaluator explicitly returns this verdict; not forced into a conclusion |
| Duplicate/repeated analysis request | Cached result returned from session log immediately |
| Re-analysis with additional sources | New session_id with added sources; previous session archived |

---

## 13. FAILURE ISOLATION & SAFETY CONTROLS

### Per-Agent Failure Handling

```
Query Agent fails:
  → Retry once with relaxed search parameters
  → If still fails: use Anti-Query Agent sources only (one-sided; flagged in output)

Anti-Query Agent fails:
  → Retry once
  → If still fails: skip opposing side; output one-sided result with WARNING flag

Supporting Agent fails:
  → Retry once with truncated source bundle
  → If still fails: Evaluator receives "EMPTY_REASONING" for supporting side

Opposing Agent fails:
  → Same as above for opposing side

Evaluator Agent fails:
  → Retry once
  → If still fails: increment loop, try again
  → If fails 3× in a row: HIL escalation

Source Credibility Scorer fails:
  → Fall back to source_type-based default scores (no ML scoring)
  → Flag all scores as "ESTIMATED" in output
```

### Circuit Breaker Pattern

```python
# Prevents cascading failures across loops
class AgentCircuitBreaker:
    max_failures = 2
    reset_after_seconds = 60
    
    # If agent fails > max_failures in a session:
    #   → Mark agent as OPEN (bypassed)
    #   → Use degraded mode (skip that agent's contribution)
    #   → Log and alert
```

### Determinism Guarantee

Given the same:
- `query`
- `corpus state` (same indexed documents)
- `config version`
- `random_seed` (set for LLM sampling)

The system produces the **same output** on every run. This enables auditability and reproducibility.

---

## 14. AUDIT, OBSERVABILITY & REPLAY

### Audit Record Storage

```
/audit/
  └── {session_id}/
        ├── session_metadata.json     # Query, config, timestamps
        ├── loop_1/
        │     ├── query_agent_sources.json
        │     ├── anti_query_agent_sources.json
        │     ├── supporting_reasoning.json
        │     ├── opposing_reasoning.json
        │     └── evaluator_result.json
        ├── loop_2/
        │     └── ...
        ├── loop_3/
        │     └── ...
        └── final_answer.json
```

### Replay

To replay a session:
```python
replay_session(session_id="uuid-v4")
# → Loads all inputs from audit record
# → Re-runs through all agents with same sources
# → Compares output to stored result
# → Any divergence → flag for investigation
```

### Feedback Loop

After HIL decisions are made:
```
HIL decision → stored in feedback_store.json
  { session_id, query, hil_decision, hil_confidence, system_best_confidence }

Periodic review:
  - If system was at 86% and HIL confirmed SUPPORTED → system was correct
  - Track: avg confidence gap between system and HIL
  - If gap consistently < 5% → consider lowering threshold
  - If gap consistently > 15% → investigate source quality or agent prompts
```

---

## APPENDIX A: AGENT CONCURRENCY MODEL

```
SEQUENTIAL:
  Router → (normalize, generate anti-query) → spawn parallel agents

PARALLEL PHASE 1 (simultaneous):
  Query Agent ‖ Anti-Query Agent
  Both run simultaneously, each searches independently

PARALLEL PHASE 2 (simultaneous, after Phase 1 completes):
  Supporting Agent ‖ Opposing Agent
  Both receive their respective source bundles simultaneously

SEQUENTIAL:
  Temporal Drift Agent (receives both reasoning chains, maps evidence to timeline)

SEQUENTIAL:
  Evaluator (waits for Temporal Drift Agent to complete)
  Router (reads Evaluator result, decides to loop or terminate)
```

### Implementation (Python async):

```python
async def run_loop(session: SessionState) -> EvaluatorResult:
    # Phase 1: Parallel retrieval
    supporting_sources, opposing_sources = await asyncio.gather(
        query_agent.search(session.query, session.used_source_ids),
        anti_query_agent.search(session.anti_query, session.used_source_ids)
    )
    
    # Score credibility (shared module, sync)
    scored_supporting = credibility_scorer.score(supporting_sources)
    scored_opposing   = credibility_scorer.score(opposing_sources)
    
    # Phase 2: Parallel debate
    supporting_reasoning, opposing_reasoning = await asyncio.gather(
        supporting_agent.reason(session.query, scored_supporting),
        opposing_agent.reason(session.anti_query, scored_opposing)
    )
    
    # Phase 3: Temporal drift analysis
    temporal_drift = await temporal_drift_agent.analyze(
        supporting_reasoning, opposing_reasoning, session
    )
    
    # Evaluate
    result = await evaluator_agent.evaluate(
        supporting_reasoning, opposing_reasoning, temporal_drift, session
    )
    
    return result
```

---

## APPENDIX B: EXAMPLE — END-TO-END TRACE

**Query:** `"Subhash Chandra Bose died in a plane crash"`

```
LOOP 1 (t=0s):
  Query Agent fetches:
    wiki_bose_001 (credibility: 0.85), hotpot_bose_023 (0.78), fever_s003 (0.82)
  
  Anti-Query Agent fetches:
    wiki_gumnami_001 (credibility: 0.72), fever_refute_007 (0.65)
  
  Supporting Agent argues:
    "3 high-credibility sources confirm crash on 18 Aug 1945"
    Self-confidence: 0.80
  
  Opposing Agent argues:
    "Gumnami Baba theory unresolved; no Western autopsy"
    Self-confidence: 0.65
  
  Temporal Drift Agent analyzes:
    1945–1950: Strong consensus (official reports, eyewitnesses) → SUPPORTING dominant
    1970s–1990s: Counter-narratives emerge (political movements, fresh testimony) → OPPOSING gains ground
    2010s: Declassifications add nuance → MIXED
    Drift Report: "Supporting confidence holds at 95% for pre-1970 evidence, but anti-query side
                   gains strong foothold post-2016 declassifications"
  
  Evaluator scores:
    Supporting: 0.80, Opposing: 0.61, Delta: 0.19
    Temporal drift adjustment: +0.03 (early consensus is strong)
    Confidence: 0.72 ← BELOW THRESHOLD
    Recommendation: "Fetch Japanese military records and Shah Nawaz Committee report"

LOOP 2 (t=27s):
  Query Agent fetches NEW sources:
    japan_mil_001 (0.88), nehru_comm_001 (0.84), indian_govt_002 (0.79)
  
  Anti-Query Agent fetches NEW sources:
    independent_historian_001 (0.70), alt_theory_blog_001 (0.12 → DISCARDED)
  
  Supporting Agent argues:
    "Japanese military log + Indian commission align perfectly"
    Self-confidence: 0.87
  
  Opposing Agent argues:
    "Historians dispute; but primary evidence from one side only"
    Self-confidence: 0.58
  
  Temporal Drift Agent analyzes:
    1945–1950: Official records remain strong → SUPPORTING
    1970s–1990s: Counter-narratives weaken under new primary sources → SUPPORTING
    2010s: Declassifications now corroborate official account → SUPPORTING
    Drift Report: "Post-2016 declassifications resolve prior ambiguity; consensus restored"
  
  Evaluator scores:
    Supporting: 0.87, Opposing: 0.58, Delta: 0.29
    Temporal drift adjustment: +0.04 (declassifications resolve ambiguity)
    Confidence: 0.91 ← THRESHOLD MET ✓

OUTPUT:
  Answer: SUPPORTED
  Confidence: 91%
  Loops: 2
  Conclusion: "Evidence strongly supports the plane crash narrative..."
```

---

*Architecture Version: 1.0*  
*Domain: Historical Event Verification*  
*Pattern: Adversarial Dual-Agent with Confidence Loop + HIL*  
*Authors: Team submission for "The Skeptic's Brief" — Adversarial Verification*
