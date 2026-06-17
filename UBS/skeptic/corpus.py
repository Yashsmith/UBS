"""Dynamic source retrieval — nothing is hardcoded; sources are fetched live.

Pluggable backends behind one `search()` interface (failure-isolated: a backend
that fails returns [] and logs, instead of breaking the graph):

  - web       : OpenRouter web-search plugin (open web; blogs, news, commercial...)
  - wikipedia : OpenRouter web search restricted to en.wikipedia.org
  - news      : OpenRouter web search restricted to major news domains
  - fever     : keyword retrieval over a local FEVER  .jsonl  (env FEVER_PATH)
  - hotpotqa  : keyword retrieval over a local HotpotQA .json (env HOTPOTQA_PATH)

"all" -> web + wikipedia. The Router gives each side its own queries, so the
returned corpus genuinely contains conflicting / mixed-quality material.
"""
from __future__ import annotations

import hashlib
import json
import os
import re

from . import llm

WEB_DOMAINS: dict[str, list[str] | None] = {
    "web": None,
    "wikipedia": ["en.wikipedia.org"],
    "news": ["reuters.com", "bbc.com", "apnews.com", "nytimes.com", "theguardian.com"],
}


def _sid(key: str) -> str:
    return "src:" + hashlib.sha1(key.encode()).hexdigest()[:10]


def _kw(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _overlap(query: str, text: str) -> float:
    q, t = _kw(query), _kw(text)
    return len(q & t) / len(q) if q else 0.0


def expand_backends(backends: list[str]) -> list[str]:
    if not backends or "all" in backends:
        return ["web", "wikipedia"]
    return backends


def _search_web(queries, backend, k, log) -> list[dict]:
    domains = WEB_DOMAINS.get(backend)
    out = []
    for q in queries:
        for hit in llm.web_search(q, max_results=k, include_domains=domains, log=log):
            out.append({
                "id": _sid(hit["url"] or hit["title"]),
                "title": hit["title"],
                "url": hit["url"],
                "origin": backend,
                "type": backend,
                "text": hit["text"],
            })
    return out


def _search_dataset(queries, backend, k, env_var, text_key, loader, log) -> list[dict]:
    path = os.getenv(env_var)
    if not path or not os.path.exists(path):
        log(f"[corpus] {backend} skipped (set {env_var} to enable)")
        return []
    try:
        rows = loader(path)
    except Exception as e:
        log(f"[corpus] {backend} load failed: {e}")
        return []
    scored = []
    for i, row in enumerate(rows):
        text = str(row.get(text_key, row))
        rel = max((_overlap(q, text) for q in queries), default=0.0)
        scored.append((rel, i, text))
    scored.sort(key=lambda x: (-x[0], x[1]))
    out = []
    for rel, i, text in scored[:k]:
        if rel == 0:
            break
        out.append({
            "id": _sid(f"{backend}:{i}:{text[:40]}"),
            "title": f"{backend} item {i}",
            "url": "",
            "origin": backend,
            "type": backend,
            "text": text[:2000],
        })
    return out


def _load_jsonl(path):
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]


def _load_json(path):
    with open(path) as f:
        return json.load(f)


def search(queries: list[str], backends: list[str], k: int,
           exclude_ids: set[str] | None = None, log=print) -> list[dict]:
    """Run each query against each backend, dedup, return scored-later source dicts."""
    exclude = exclude_ids or set()
    seen: dict[str, dict] = {}
    for backend in expand_backends(backends):
        if backend in WEB_DOMAINS:
            hits = _search_web(queries, backend, k, log)
        elif backend == "fever":
            hits = _search_dataset(queries, backend, k, "FEVER_PATH", "claim", _load_jsonl, log)
        elif backend == "hotpotqa":
            hits = _search_dataset(queries, backend, k, "HOTPOTQA_PATH", "question", _load_json, log)
        else:
            log(f"[corpus] unknown backend '{backend}' ignored")
            continue
        for src in hits:
            if src["id"] in exclude or src["id"] in seen:
                continue
            seen[src["id"]] = src
    return sorted(seen.values(), key=lambda s: s["id"])
