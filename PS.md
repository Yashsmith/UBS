**TLDR Summary:** Here is the complete, letter-to-letter transcription of the project document "The Skeptic's Brief - Adversarial Verification" from the six images you provided, outlining the requirements for designing a multi-agent system to evaluate conflicting evidence.

Here is the exact transcript:

**The Skeptic's Brief - Adversarial Verification**

| Attribute | Detail |
| --- | --- |
| Track | Agentic AI / Applied AI Engineering |
| Expected Deliverable | End-to-end architecture, Working prototype or pseudocode, |
| Format | Artifacts mentioned in section 14 |

**2. Problem Title**

The Skeptic's Brief - A Production-Grade Agentic System for Adversarial Evidence Evaluation and Calibrated Answering

**3. One-Line Summary**

Design a production-grade agentic system that evaluates conflicting and unreliable source material, challenges its own conclusions through adversarial reasoning, and produces a calibrated, well-supported answer with explicit confidence and uncertainty.

**4. Business Scenario**

Organizations increasingly rely on AI systems to synthesize information from multiple sources to answer complex questions. These sources vary widely in quality, credibility, intent, and relevance. In many real-world settings, the available evidence is incomplete, contradictory, outdated, or biased.

Incorrect synthesis in such environments carries asymmetric costs. Overstating certainty or relying on weak sources can lead to misinformation, poor decision-making, or reputational damage. Conversely, being overly conservative can result in loss of useful insights or failure to act when evidence is sufficient.

The system operates in a production context where answers must be explainable, auditable, and defensible. It must handle unreliable inputs, detect inconsistencies, and explicitly communicate uncertainty. The system must avoid presenting incorrect or weakly supported conclusions as authoritative while still producing useful outputs.

**5. Why the Problem is Non-Trivial**

Participants must reason through several competing challenges:

* Source material may contain contradictions that cannot be trivially resolved.
* Some sources may appear relevant but are unreliable, biased, or not applicable to the question.
* Evidence may support multiple interpretations depending on assumptions.
* Systems tend toward overconfidence and may prematurely converge on a single answer.
* Determining when evidence is insufficient requires explicit reasoning, not omission.
* Multiple sources may differ in study quality, population, or outcome relevance.
* Designing adversarial evaluation within an agentic system introduces coordination complexity.
* Producing a calibrated confidence signal requires balancing completeness with epistemic caution.

**6. The Problem Statement**

Design and describe a production-grade agentic system that answers questions using a corpus of mixed-quality sources, where the system must explicitly evaluate evidence, identify contradictions, and produce a calibrated, sourced conclusion.

The system must include adversarial reasoning as a first-class component, where intermediate conclusions are actively challenged before being finalized.

The output must always include a conclusion, a confidence level, explicit support mapping between claims and sources, and a structured list of uncertainties and contradictions.

A multi-agent design is expected unless a single-agent approach can be rigorously justified against the stated requirements.

**7. End-to-End Flow the Submission Must Cover**

The submission must define, as requirements:

* **Ingress** - how the question and corpus are received, validated, and normalized
* **Orchestration** - how agents or components coordinate analysis and evaluation
* **Investigation** - how evidence is extracted, compared, and assessed for reliability and relevance
* **Decision** - how a final answer and confidence determination are reached
* **Egress** - how the answer, supporting evidence, and uncertainty signals are returned
* **Async post-decision** - how audit records, logs, and feedback signals are captured
* **Replay and feedback** - how previous decisions can be replayed or refined with additional evidence

**8. Inputs the System Receives**

At minimum, assume inputs include:

* question
* corpus of sources
* source identifiers
* source metadata (if available)
* timestamps (if available)

**9. Tools and Data Sources Available**

The system may use:

* Document parsing and extraction systems
* Source classification and scoring services
* Knowledge retrieval or indexing systems
* Contradiction or similarity detection mechanisms
* Logging and monitoring systems

Each tool may have its own latency characteristics and may fail or return incomplete data.

**10. Multi-Agent Design Requirements**

The submission must define:

* **Topology** - structure of agents and their interactions
* **Per-agent contracts** - responsibilities, inputs, outputs, authority
* **Communication model** - schema of information passed between agents
* **Orchestration model** - how agents coordinate and converge
* **Concurrency** - parallel vs sequential reasoning components
* **Loop and depth control** - bounded iterations and termination conditions
* **Budget sharing** - how computation or reasoning budget is allocated
* **Failure isolation** - containment of errors or degraded components
* **Determinism** - consistency of outputs for the same inputs

**11. Production-Grade Requirements**

The system must explicitly address:

* **Latency** - acceptable response characteristics
* **Reliability** - robustness under incomplete or conflicting data
* **Idempotency** - repeated inputs produce consistent outputs
* **Configurability** - flexible thresholds and policies
* **Observability** - logs, metrics, and traces
* **Auditability** - replayable decision-making records
* **Explainability** - interpretable reasoning and evidence usage
* **Safety controls** - safeguards against misleading outputs
* **Deployability** - controlled rollout and evaluation strategies
* **Security & privacy** - safe handling of content and inputs
* **Feedback loop** - incorporating outcomes into system improvement

**12. Functional Behaviors the Solution Must Address**

The design must explicitly handle:

* Questions with clearly consistent evidence
* Questions with partially contradictory sources
* Questions where key sources are unreliable or biased
* Questions where relevant evidence exists but is incomplete
* Questions where sources appear relevant but are not applicable
* Cases where evidence supports multiple competing interpretations
* Cases where confidence must be reduced due to uncertainty
* Cases where the correct outcome is insufficient evidence
* Duplicate or repeated analysis requests
* Re-analysis when additional sources are introduced

**13. Out of Scope**

Participants are not expected to:

* Train new machine learning models
* Build a full knowledge retrieval system
* Implement real-world source credibility scoring systems
* Build a user interface
* Integrate with live external data pipelines

**14. Expected Deliverables**

Each submission must include:

* **End-to-end architecture**
* **Working prototype or pseudo code**
* **Artifacts**

| File | Required? | Purpose |
| --- | --- | --- |
| solution.md | Required | The runnable artifact: agent role definitions, the orchestrator, control flow, routing logic, and explicit termination criteria. Must contain a ## INPUT slot and an ## OUTPUT CONTRACT. |
| Prompts.md | Required | Collate all the key prompts you used to generate the artifacts and build the solution |
| README.md | Required | Target model/harness, assumptions, and an ablation note: a single-agent baseline vs. your multi-agent design, with the concrete difference you observed. |
| agents/*.md | Optional | Individual agent specifications, if you prefer a modular layout. |

**15. Illustrative Example: Skeptic-Driven Evidence Evaluation**

*Example input:*

> **Question:** Is intermittent fasting more effective than standard daily calorie restriction for sustained (12-month) weight loss in adults?
> **Corpus:**
> [S1] Peer-reviewed meta-analysis, 2022. Intermittent fasting produced weight loss comparable to continuous calorie restriction; no significant difference at 12 months. Evidence graded moderate.
> [S2] Wellness blog, 2023. "Intermittent fasting melts fat three times faster - the studies prove it." No citations.
> [S3] Supplement vendor page, undated. Markets a fasting supplement; claims fasting "permanently resets your metabolism."
> [S4] RCT, 2021, n=139, peer-reviewed. Time-restricted eating vs. daily calorie restriction; both groups lost similar weight at 12 months with similar adherence.
> [S5] News article, 2023. Some trials saw higher dropout among fasting participants; adherence was mixed.
> [S6] Narrative review, 2019. Fasting may help some individuals through easier adherence, but evidence is heterogeneous.

*Example output:*

A good answer concludes that fasting is roughly comparable to standard calorie restriction (not dramatically superior), down-weights the uncited/commercial sources ([S2], [S3]), and notes that individual adherence varies. Confidence: Moderate.

**Other dataset ideas:**

1. Are biometric authentication methods more secure than OTP-based authentication in mobile banking?
2. Do real-time payment systems like UPI or Faster Payments increase fraud risk compared to traditional bank transfers?

Note - you may generate a sample dataset corpus based on idea of your choice

**What we are really testing:** whether your Skeptic does real work. The held-out input may contain sources that look relevant but are not - wrong population, wrong outcome, or commercial. A strong system catches those and, where the evidence genuinely does not answer the question, reports Insufficient evidence rather than forcing a conclusion.