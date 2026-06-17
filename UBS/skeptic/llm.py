"""OpenRouter access.

Two surfaces:
  - get_llm() / call_structured()  -> reasoning agents (router, advocates,
    scorer, skeptic, evaluator) via LangChain ChatOpenAI pointed at OpenRouter.
  - web_search()                   -> live source retrieval via OpenRouter's
    `web` plugin, returning the url_citation annotations as real sources.
"""
from __future__ import annotations

import json
import os
import re

import requests
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()

BASE_URL = "https://openrouter.ai/api/v1"
CHAT_URL = f"{BASE_URL}/chat/completions"
KEY = os.getenv("OPENROUTER_KEY") or os.getenv("OPENROUTER_API_KEY")
MODEL = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini")
APP_HEADERS = {
    "HTTP-Referer": "https://github.com/skeptics-brief",
    "X-Title": "Skeptics-Brief",
}


def get_llm(temperature: float = 0.0) -> ChatOpenAI:
    """LangChain chat model for the reasoning agents (deterministic by default)."""
    return ChatOpenAI(
        model=MODEL,
        api_key=KEY,
        base_url=BASE_URL,
        temperature=temperature,
        default_headers=APP_HEADERS,
        timeout=90,
    )


def _extract_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError(f"no JSON object in model output: {text[:200]}")
    return json.loads(m.group(0))


def call_structured(schema, system: str, human: str, temperature: float = 0.0):
    """Invoke the model and coerce the reply into a Pydantic `schema` instance.

    Tries native structured output first; falls back to tolerant JSON parsing so
    the graph keeps working across OpenRouter models with varying tool support.
    """
    llm = get_llm(temperature)
    try:
        return llm.with_structured_output(schema).invoke(
            [("system", system), ("human", human)]
        )
    except Exception:
        resp = get_llm(temperature).invoke(
            [
                ("system", system + "\n\nReturn ONLY one valid JSON object, no prose, no markdown fences."),
                ("human", human),
            ]
        )
        content = resp.content if hasattr(resp, "content") else str(resp)
        return schema(**_extract_json(content))


def web_search(query: str, max_results: int, include_domains: list[str] | None = None,
               log=print) -> list[dict]:
    """Live web retrieval via OpenRouter's `web` plugin.

    Returns the standardized url_citation annotations as source dicts. Network /
    plugin failures are isolated: returns [] and logs instead of raising.
    """
    if not KEY:
        log("[corpus] OPENROUTER_KEY missing — cannot run web search")
        return []
    web_plugin: dict = {"id": "web", "max_results": max_results}
    if include_domains:
        web_plugin["include_domains"] = include_domains
    payload = {
        "model": MODEL,
        "messages": [{
            "role": "user",
            "content": (
                f"Find and briefly summarize web sources that bear on this statement: \"{query}\". "
                "Include supporting, contradicting, and low-quality sources if they exist."
            ),
        }],
        "plugins": [web_plugin],
    }
    headers = {"Authorization": f"Bearer {KEY}", "Content-Type": "application/json", **APP_HEADERS}
    try:
        r = requests.post(CHAT_URL, json=payload, headers=headers, timeout=120)
        r.raise_for_status()
        msg = r.json()["choices"][0]["message"]
    except Exception as e:
        log(f"[corpus] web_search failed for '{query[:50]}': {e}")
        return []
    out = []
    for ann in msg.get("annotations") or []:
        if ann.get("type") != "url_citation":
            continue
        c = ann["url_citation"]
        url = c.get("url", "")
        text = (c.get("content") or c.get("title") or "").strip()
        if not text:
            continue
        out.append({
            "title": c.get("title", url) or url,
            "url": url,
            "text": text[:2000],
        })
    return out
