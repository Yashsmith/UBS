"""Prompt loader.

All prompt TEXT lives in the top-level `prompts/` folder (one file per prompt).
This module just loads them and exposes the same constant names the nodes use,
so prompts can be edited without touching any Python.
"""
from __future__ import annotations

import os

PROMPTS_DIR = os.path.join(os.path.dirname(__file__), "..", "prompts")


def load(name: str) -> str:
    with open(os.path.join(PROMPTS_DIR, name), encoding="utf-8") as f:
        return f.read()


ROUTER_SYS = load("router.system.txt")
ROUTER_HUMAN = load("router.human.txt")
ADVOCATE_SYS = load("advocate.system.txt")
ADVOCATE_HUMAN = load("advocate.human.txt")
TEMPORAL_SYS = load("temporal.system.txt")
TEMPORAL_HUMAN = load("temporal.human.txt")
EVALUATOR_SYS = load("evaluator.system.txt")
EVALUATOR_HUMAN = load("evaluator.human.txt")
