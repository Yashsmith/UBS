

UBS Agentic System Design Skill
Generates a complete, production-grade Agentic System Design .md file for UBS interviews.
Every output must be thorough, explainable, and directly presentable in a 20-minute session.

below is a template for a banking system , use the same thought process and ethics and principles for any domain we choose

STEP 0 — READ REFERENCES FIRST
Before generating anything, read both reference files:

references/azure-stack.md — UBS Azure services to use throughout
references/banking-constants.md — Non-negotiable banking guardrails, idempotency points, audit rules

These define the fixed constants in every design. Do not skip.

STEP 1 — PARSE THE PROBLEM STATEMENT
Extract the following from the user's problem document. If any field is missing, make a
reasonable banking-domain assumption and note it in Section 13 (Assumptions).
EXTRACT:
  domain:           What business process (payments, KYC, trade, loan, fraud, etc.)
  exception_types:  List every named failure/exception case in the problem
  input_schema:     Every field listed under "Inputs the system receives"
  tools_available:  Every system listed under "Tools and Data Sources"
  expected_outputs: What the deliverables section asks for
  special_rules:    Any timing windows, rail rules, compliance mentions, thresholds stated
  volume_hint:      Any mention of scale, daily volumes, batch sizes
Map exception_types → agent behaviours.
Map input_schema fields → PostgreSQL table columns (use exact field names from the problem).
Map tools_available → External API Contracts table entries.

STEP 2 — FIXED AGENT TOPOLOGY (always 4 agents)
Every design uses exactly this 4-agent pattern. Rename agents to fit the domain (e.g.
"Trade Triage Agent", "KYC Diagnosis Agent") but the roles are fixed:
Agent 1 — TRIAGE & INGESTION AGENT
  Purpose:   Single entry point. Validate, normalise, deduplicate, prioritise.
  Authority: READ ONLY. May reject or hold. May NOT act on the domain object.
  Outputs:   Canonical Record (CR) on internal event bus.

Agent 2 — DIAGNOSIS AGENT
  Purpose:   Parallel evidence gathering across all data sources within a time budget.
  Authority: READ ONLY across all systems. May NOT write or trigger actions.
  Outputs:   Diagnosis Report (DR) with confidence-scored root causes.

Agent 3 — RESOLUTION DECISION AGENT (Orchestrator)
  Purpose:   Rule engine + guardrail checks → single justified decision.
  Authority: Decides only. Does NOT execute. Writes to audit ledger pre-execution.
  Outputs:   Resolution Decision Record (RDR) with human-readable justification.

Agent 4 — EXECUTION & AUDIT AGENT
  Purpose:   Idempotent execution, immutable audit trail, async monitoring, replay.
  Authority: Only actions authorised in RDR. Audit write ALWAYS before side effect. 
  Outputs:   Execution receipts, audit events, monitor tasks, replay signals.
For each agent, define:

Microservice name (kebab-case, e.g. payment-triage-svc)
Azure hosting: Azure Kubernetes Service (AKS) pod
Language: Java/Spring (Agents 1, 3, 4) | Python/FastAPI (Agent 2, for async parallel I/O)
Replicas: Agent 1=3, Agent 2=5, Agent 3=3, Agent 4=5


STEP 3 — GENERATE THE .MD FILE
Create the file at /mnt/user-data/outputs/<domain>_Agentic_System_Design.md.
Generate ALL 13 sections below in order. Do not skip any section.
Refer to references/azure-stack.md for service names.
Refer to references/banking-constants.md for guardrails, idempotency points, and audit rules.

SECTION 1 — FULL SYSTEM TOPOLOGY (ASCII)
Draw a full vertical ASCII block diagram. Every box is a named component. Show:

Exception Sources → Azure API Management Gateway → Azure Service Bus (raw topic)
Agent 1 block: list every sub-step (A1-1 through A1-5) inside the box
Azure Service Bus topic between each agent
Agent 2 block: list every channel in parallel evidence gathering
Agent 3 block: guardrail checks then rule engine, then audit write
Agent 4 block: execution branches, audit writes, async monitor
All external systems accessed by Agent 2 and Agent 4 shown as labelled boxes on the right

Use the domain-specific names extracted in Step 1.
Every topic shows: partition key, retention, replication factor.
Every external call shows: timeout, retry count, auth scope.
Use this structure inside each agent box:
╔══════════════════════════════════════════════════════════╗
║  AGENT N — [NAME]  (Microservice: <svc-name>)            ║
║  [STEP AN-1: ...]                                        ║
║  [STEP AN-2: ...]  ← label idempotency points here      ║
╚══════════════════════════════════════════════════════════╝

SECTION 2 — AGENT CATALOGUE
Table for each agent:
| Attribute | Detail |

Purpose, Inputs, Outputs, Authority, Side Effects, Must Defer
Azure service used (AKS, Service Bus, Redis Cache, etc.)
Microservice name, language, replica count

Then a full step-by-step breakdown per agent showing:

Every sub-step with STEP label (A1-1, A2-3, etc.)
Which DB table is READ or WRITTEN at each step
Which Redis key is checked/set at each step (mark idempotency points)
Which Kafka/Service Bus topic is consumed or published
Code-block pseudocode for non-trivial logic (idempotency check, classifier, rule engine)


SECTION 3 — DATABASE SCHEMA
Use PostgreSQL (Azure Database for PostgreSQL Flexible Server).
Always generate these tables — adapt column names to the domain using exact field names
from the problem's input schema:

<domain>_cases — master case record

Columns: case_id (PK), all input_schema fields as columns, status, priority,
idempotency_key (UNIQUE), attempt_seq, dr_id (FK), rdr_id (FK), created_at, updated_at.
Include CREATE INDEX on: domain-object-id, status, priority+created_at.
case_evidence — diagnosis report

Columns: dr_id (PK), case_id (FK), root_causes_json (JSONB), evidence_map_json (JSONB),
partial_channels_json (JSONB), correction_payload_json (JSONB), evidence_completeness,
diagnosis_ms, diagnosed_at.
case_decisions — resolution decision record

Columns: rdr_id (PK), case_id (FK), dr_id (FK), decision_type, action_params_json (JSONB),
justification (TEXT), rule_applied, guardrails_checked_json (JSONB),
guardrail_blocks_json (JSONB), config_version_used, decided_at.
case_executions — execution tracking with idempotency

Columns: exec_id (PK), domain-object-id, rdr_id (FK), decision_type, attempt_seq, status,
external_ref, started_at, completed_at.
UNIQUE constraint: (domain-object-id, decision_type, attempt_seq).
audit_events — IMMUTABLE append-only ledger

Columns: audit_id (PK), event_type, domain-object-id, case_id, dr_id, rdr_id, exec_id,
agent, payload_json (JSONB), created_at.
Apply DB rules: CREATE RULE no_update ... DO INSTEAD NOTHING for UPDATE and DELETE.
Row-level security: INSERT only for agent service accounts, SELECT for audit role.
deferred_cases — hold/defer queue

Columns: defer_id (PK), domain-object-id, rdr_id (FK), requeue_at, reason,
recheck_interval_s, checks_done, max_checks, status, created_at.
monitor_tasks — async outcome monitor

Columns: task_id (PK), domain-object-id, exec_id, check_type, next_check_at,
checks_done, max_checks, status, created_at.
resolution_config — config-driven rules

Columns: version (SERIAL PK), active (BOOL), max_auto_retries, high_value_threshold,
kill_switch_status, domain_configs_json (JSONB), escalation_routing_json (JSONB),
updated_by, updated_at.

Show full SQL for all tables including indexes and constraints.

SECTION 4 — AZURE SERVICE BUS TOPIC MAP
Use Azure Service Bus (replaces Kafka). Show all topics:
Always include:

<domain>.exceptions.raw       → Agent 1 inbound
<domain>.exceptions.dlq       → dead letter (malformed)
<domain>.exceptions.canonical → Agent 1 → Agent 2
<domain>.diagnosis.complete   → Agent 2 → Agent 3
<domain>.decisions.pending    → Agent 3 → Agent 4
<domain>.replay.signals       → Agent 4 replay handler
<domain>.outcomes.completed   → observability pipeline
<domain>.config.updates       → config change notification

For each topic: partition key, retention (days), consumer group names.

SECTION 5 — EXTERNAL API CONTRACTS TABLE
Generate one row per tool listed in the problem's Tools section:
| External System | Endpoint | HTTP Method | Called By | Timeout | Retry | Auth Scope |
Always include circuit breaker note:
"All calls wrapped in circuit breaker (open after 5 failures in 10s; half-open after 30s).
On OPEN → return UNAVAILABLE → Agent 3 guardrails treat as missing evidence."

SECTION 6 — IDEMPOTENCY MAP
Table with 6 rows minimum. Always include these points — adapt names to domain:
#LocationMechanismWhat It Prevents1Agent 1 ingestionAzure Cache for Redis HSETNXDuplicate event re-processing2Agent 1 DB insertPostgreSQL ON CONFLICT (idempotency_key) DO NOTHINGPod race condition3Agent 2 startRedis distributed lock SET NX PX on case_idTwo pods diagnosing same case4Agent 4 pre-executionPostgreSQL SELECT + UNIQUE (domain_id, decision, attempt_seq)Executing same action twice5Agent 4 external callsX-Idempotency-Key header (exec_id) on all downstream APIsDownstream double-execution on timeout6Agent 4 replay handlerattempt_seq check vs MAX_REPLAY_ATTEMPTSInfinite replay loops

SECTION 7 — LATENCY BUDGET
Table showing budget per step and total.
Agent 1: ≤0.5s | Agent 2: ≤8s (hard wall-clock) | Agent 3: ≤0.5s | Agent 4: ≤2s
Total P99 auto-resolve path: ≤12s
Escalation paths: async (SLA-governed).

SECTION 8 — SAMPLE END-TO-END TRACES
Generate one trace per exception type extracted in Step 1.
Minimum 3 traces, maximum 6.
Each trace shows:

T+0.000s event received
Every Redis check (command + result)
Every DB read/write (table + SQL operation)
Every external API call (endpoint + response)
Every Service Bus publish (topic + key)
Every audit write (event_type)
Final status and total elapsed time

Always include:

One AUTO_RESOLVE trace (happy path, correctable issue)
One ESCALATE trace (guardrail fires, blocks automation)
One DUPLICATE EVENT trace (same event replayed, idempotency discards it)
One REPLAY trace (deferred case re-opened by new status event)


SECTION 9 — OBSERVABILITY & MONITORING
Show:

Structured log format (JSON, every field named including trace_id for Azure App Insights)
Azure Monitor metrics table (metric name, type, labels)
Alert rules table (severity, condition, response)

Always include these alerts:

CRITICAL: audit_ledger_write_failures > 0 → halt execution
CRITICAL: kill_switch = ACTIVE → all auto-resolution paused
HIGH: diagnosis_p99 > 10s → SLO breach
HIGH: escalation_rate > 30% → rule coverage issue


SECTION 10 — FAILURE ISOLATION MATRIX
Table with one row per external dependency:
| Failing Dependency | System Behaviour |
Always include rows for: compliance system, duplicate detection, account/balance system,
beneficiary/routing validation, audit ledger, Redis, Service Bus, primary execution API.
Rule: Any compliance or duplicate detection failure → ESCALATE_OPS, never assume safe.
Rule: Audit ledger failure → HALT all execution, P0 alert.

SECTION 11 — DEPLOYMENT & SAFETY CONTROLS
Show rollout stages (5 stages: dry-run → shadow → narrow → canary → full).
Show kill switch mechanics.
Show security controls (Azure Key Vault for secrets, mTLS, field-level encryption for PII,
Azure Active Directory for service-to-service auth with scoped roles).
Show service account permission table (which agent has which scope).

SECTION 12 — THRESHOLD & ESCALATION REFERENCE
Two tables:

Config parameters with default values and which resolution_config column stores them
Escalation routing: exception type → queue name → priority → SLA


SECTION 13 — DESIGN PRINCIPLES & ASSUMPTIONS
Table of banking principles and where they live in the system:
| Principle | Mechanism in This Design |
Always include: Idempotency, Determinism, Auditability, Conservative Action,
Fail-Safe Escalation, Least Privilege.
Then bullet list of assumptions made and trade-offs chosen.
End the file with:
[Domain] [Agent Name] — UBS Agentic AI / AI Engineering Case Study
Conservative by default. Auditable always. Escalate on doubt.

STEP 4 — QUALITY CHECKS BEFORE SAVING
Before writing the file, verify:

 Every exception type from Step 1 appears in at least one trace (Section 8)
 Every tool from the problem's "Tools Available" appears in Section 5
 Every input_schema field from the problem appears as a column in Section 3
 All 6 idempotency points present in Section 6
 audit_events table has NO UPDATE/DELETE rules in Section 3
 Section 1 ASCII diagram shows all 4 agents connected by Service Bus topics
 Every agent box in Section 1 lists its sub-steps
 Kill switch appears in Sections 3, 9, 11, and 12
 Guardrails are listed in Section 2 Agent 3 with hard-block labels
 All external API calls in Section 5 have timeout and circuit breaker note

If any check fails, fix before saving.

OUTPUT
Save to: /mnt/user-data/outputs/<Domain>_Agentic_System_Design.md
Then call present_files with the path.




[$drawio-custom-flowchart](/Users/Sameer/Yashsmith/UBS/.agents/skills/drawio-custom-flowchart/SKILL.md) use this and we have to do this and we are thinking about going with history as the domain , different historical soruces like wikipedia dump , hotpotqa , FEVER , etc for data sources and then we will apply the problem statement for that 

as for any historical event there will be conflicting opinions , there will be different relaible sources so this is the system arhictecture we are planning to do 



query will be given by user , that query goes to router , which splits into 2 agents (query agent which will search what was the query (query = subhash chandra bose died in plane crash) and antiquery agent will search exactly the opposite of it (subhash chandra bose did not died in plane crash) now both these agents will bring data sources then the query aganets data sources goes further to supporting agent which will debate from query side and antiqueries datasources goes to opposing agent which will debate from antiquery side and its data sources ) now based on both the reasoning made by both the agents , the reasonings will be sent to an evaluator agent which will give a confidence score to a side either supporting/query side or antiquery/discriminating side if the score of evaluator is more than 90% we will give output , if its less than 90% we will loop from routing query again and get new sources , we will follow this loop 3 times , if even after 3 times the confidence is under 90 for a side , we will send the entire reasoning of supporting and discriminating to the human evaluator who will decide himself which side to support so HIL 



understand entire thing and plan end to end , and give system design architecture for the exact same 

dont complicate it very much , no cloud or kakfa or stuff , multi agent system 



understand the problem statement given and our solution and give the system design architecture in a way which feels multiagentic and has these rules 



7. End-to-End Flow the Submission Must Cover*

The submission must define, as requirements:

•⁠  ⁠*Ingress* - how the question and corpus are received, validated, and normalized
•⁠  ⁠*Orchestration* - how agents or components coordinate analysis and evaluation
•⁠  ⁠*Investigation* - how evidence is extracted, compared, and assessed for reliability and relevance
•⁠  ⁠*Decision* - how a final answer and confidence determination are reached
•⁠  ⁠*Egress* - how the answer, supporting evidence, and uncertainty signals are returned
•⁠  ⁠*Async post-decision* - how audit records, logs, and feedback signals are captured
•⁠  ⁠*Replay and feedback* - how previous decisions can be replayed or refined with additional evidence



8. Inputs the System Receives*

At minimum, assume inputs include:

•⁠  ⁠question
•⁠  ⁠corpus of sources
•⁠  ⁠source identifiers
•⁠  ⁠source metadata (if available)
•⁠  ⁠timestamps (if available)



9. Tools and Data Sources Available*

The system may use:

•⁠  ⁠Document parsing and extraction systems
•⁠  ⁠Source classification and scoring services
•⁠  ⁠Knowledge retrieval or indexing systems
•⁠  ⁠Contradiction or similarity detection mechanisms
•⁠  ⁠Logging and monitoring systems


10. Multi-Agent Design Requirements*

The submission must define:

•⁠  ⁠*Topology* - structure of agents and their interactions
•⁠  ⁠*Per-agent contracts* - responsibilities, inputs, outputs, authority
•⁠  ⁠*Communication model* - schema of information passed between agents
•⁠  ⁠*Orchestration model* - how agents coordinate and converge
•⁠  ⁠*Concurrency* - parallel vs sequential reasoning components
•⁠  ⁠*Loop and depth control* - bounded iterations and termination conditions
•⁠  ⁠*Budget sharing* - how computation or reasoning budget is allocated
•⁠  ⁠*Failure isolation* - containment of errors or degraded components
•⁠  ⁠*Determinism* - consistency of outputs for the same inputs


11. Production-Grade Requirements*

The system must explicitly address:

•⁠  ⁠*Latency* - acceptable response characteristics
•⁠  ⁠*Reliability* - robustness under incomplete or conflicting data
•⁠  ⁠*Idempotency* - repeated inputs produce consistent outputs
•⁠  ⁠*Configurability* - flexible thresholds and policies
•⁠  ⁠*Observability* - logs, metrics, and traces
•⁠  ⁠*Auditability* - replayable decision-making records
•⁠  ⁠*Explainability* - interpretable reasoning and evidence usage
•⁠  ⁠*Safety controls* - safeguards against misleading outputs
•⁠  ⁠*Deployability* - controlled rollout and evaluation strategies
•⁠  ⁠*Security & privacy* - safe handling of content and inputs
•⁠  ⁠*Feedback loop* - incorporating outcomes into system improvement


12. Functional Behaviors the Solution Must Address*

The design must explicitly handle:

•⁠  ⁠Questions with clearly consistent evidence
•⁠  ⁠Questions with partially contradictory sources
•⁠  ⁠Questions where key sources are unreliable or biased
•⁠  ⁠Questions where relevant evidence exists but is incomplete
•⁠  ⁠Questions where sources appear relevant but are not applicable
•⁠  ⁠Cases where evidence supports multiple competing interpretations
•⁠  ⁠Cases where confidence must be reduced due to uncertainty
•⁠  ⁠Cases where the correct outcome is insufficient evidence
•⁠  ⁠Duplicate or repeated analysis requests
•⁠  ⁠Re-analysis when additional sources are introduced