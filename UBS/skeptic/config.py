"""Load config.yaml and merge per-request overrides (Configurability)."""
from __future__ import annotations

import os

import yaml

_CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "config.yaml")

DEFAULTS = {
    "confidence_threshold": 0.90,
    "max_loops": 3,
    "max_sources_per_agent": 10,
    "min_credibility_score": 0.25,
    "flag_credibility_below": 0.50,
    "min_relevance_score": 0.10,
    "ambiguity_band": 0.05,
    "fast_escalation_on_ambiguous": True,
    "hil_enabled": True,
    "interactive": False,
    "loop_relax": {2: 0.20, 3: 0.15},
    "credibility_weights": {
        "source_type": 0.35, "recency": 0.20,
        "author_authority": 0.25, "citation_density": 0.20,
    },
    "source_preferences": ["web", "wikipedia"],
}


def load_config(overrides: dict | None = None) -> dict:
    cfg = dict(DEFAULTS)
    try:
        with open(_CONFIG_PATH) as f:
            cfg.update({k: v for k, v in (yaml.safe_load(f) or {}).items()})
    except FileNotFoundError:
        pass
    # normalize loop_relax keys to int
    cfg["loop_relax"] = {int(k): float(v) for k, v in (cfg.get("loop_relax") or {}).items()}
    for k, v in (overrides or {}).items():
        if v is not None:
            cfg[k] = v
    return cfg
