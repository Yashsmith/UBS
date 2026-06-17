"""Pydantic schemas — the structured contracts each LLM agent must return.

Source credibility is scored deterministically (see credibility.py), so there is
no LLM scorer schema. The Evaluator returns judgement *components*; the final
confidence is computed by a deterministic formula in nodes.evaluator.
"""
from __future__ import annotations

from typing import List, Literal

from pydantic import BaseModel, Field


class Reformulation(BaseModel):
    """Router output: the claim split into two opposing search intents."""
    claim: str = Field(description="The user's question/claim restated as a plain affirmative statement.")
    anticlaim: str = Field(description="The direct negation of the claim.")
    pro_queries: List[str] = Field(description="2-4 search queries to find evidence FOR the claim.")
    con_queries: List[str] = Field(description="2-4 search queries to find evidence AGAINST the claim.")


class ReasoningStep(BaseModel):
    step_number: int
    argument: str
    evidence: List[str] = Field(description="source_ids backing this step.")
    strength: Literal["LOW", "MEDIUM", "HIGH"]


class Argument(BaseModel):
    """A debate agent's case for one side."""
    stance: str = Field(description="'for' or 'against' the claim.")
    thesis: str
    steps: List[ReasoningStep] = Field(description="3-5 evidence-cited reasoning steps.")
    overall_strength: Literal["LOW", "MEDIUM", "HIGH"]
    self_confidence: float = Field(ge=0, le=1)
    uncertainties: List[str]
    evidence_gaps: List[str]


class EvidenceMapEntry(BaseModel):
    claim: str
    source_id: str
    side: Literal["SUPPORTING", "OPPOSING"]
    strength: Literal["strong", "moderate", "weak"]


class TemporalPoint(BaseModel):
    source_id: str
    period: str = Field(description="When the evidence dates from / refers to, e.g. '1956', '1970s', '2016'.")
    era: str = Field(description="The era bucket this point belongs to.")
    stance: Literal["supports", "refutes", "neutral"]
    note: str


class EraConsensus(BaseModel):
    era: str = Field(description="A chronological window, e.g. '1945-1950 initial official reports'.")
    dominant_stance: Literal["supports", "refutes", "mixed", "none"]
    consensus_strength: Literal["high", "moderate", "low"]
    note: str


class TemporalReport(BaseModel):
    """Temporal Drift Agent output — maps evidence onto a timeline and detects consensus shifts."""
    timeline: List[TemporalPoint]
    eras: List[EraConsensus] = Field(description="Eras ordered oldest -> newest.")
    drift_detected: bool = Field(description="True if consensus shifts across eras.")
    drift_summary: str = Field(description="How the narrative changed over time, with eras and what caused shifts.")
    latest_era: str
    latest_era_stance: Literal["supports", "refutes", "mixed", "none"] = Field(
        description="Stance of the most recent reliable evidence (e.g. post-declassification).")


class Evaluation(BaseModel):
    """Evaluator judgement components. Final confidence is computed deterministically."""
    supporting_score: float = Field(ge=0, le=1, description="Evidence strength of the FOR case.")
    opposing_score: float = Field(ge=0, le=1, description="Evidence strength of the AGAINST case.")
    coverage: Literal["ADDRESSED", "NOT_ADDRESSED"] = Field(
        description="Did the stronger side address the other side's strongest point?")
    contradiction_severity: Literal["NONE", "PARTIAL", "SEVERE"]
    overclaiming_detected: bool = Field(description="Any claim not traceable to a cited source_id?")
    contradiction_flags: List[str]
    uncertainty_summary: str
    recommendation: str = Field(description="What the next loop should search for, if looping.")
    evidence_map: List[EvidenceMapEntry]
