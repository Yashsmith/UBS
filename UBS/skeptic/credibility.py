"""Source Credibility Scorer — a SHARED, DETERMINISTIC module (not an LLM agent).

Scores every retrieved document before it enters the debate, on four weighted
dimensions (source type, recency, citation density), applies
rule-based bias / overclaiming penalties, assigns a tier (ACCEPT / FLAG /
DISCARD), and computes a deterministic relevance signal (keyword overlap with
the query) so topically-irrelevant look-alikes get down-weighted.

Deterministic => same source + same query => same score (auditability).
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

# domain class -> (source_type_score, author_authority_score, label)
_PEER = ("doi.org", "jstor.org", "nature.com", "sciencedirect.com", "springer.com",
         "cambridge.org", "tandfonline.com", "academic.oup.com", "ncbi.nlm.nih.gov")
_GOV = (".gov", ".gov.in", ".gov.uk", ".mil", "mha.gov", "nic.in")
_NEWS = ("reuters.com", "bbc.com", "bbc.co.uk", "apnews.com", "nytimes.com",
         "theguardian.com", "thehindu.com", "indianexpress.com", "economictimes.indiatimes.com",
         "scroll.in", "aljazeera.com", "washingtonpost.com", "ft.com")
_BLOG = ("blogspot.", "wordpress.", "medium.com", "substack.com", "dailyo.in",
         "quora.com", "reddit.com")
_COMMERCIAL_MARK = ("shop", "buy", "/product", "store.", "tour", "/cart", "checkout",
                    "amazon.", "supplement")
_OVERCLAIM = ("proves", "definitely", "100%", "miracle", "melts", "guaranteed",
              "shocking truth", "they don't want you to know")


def _domain_scores(url: str, source_type: str) -> tuple[float, float, str]:
    """Return (source_type_score, author_authority_score, type_label)."""
    host = (urlparse(url).netloc or "").lower()
    full = (url or "").lower()
    if any(p in host for p in _PEER):
        return 1.0, 1.0, "peer-reviewed"
    if any(g in host for g in _GOV):
        return 0.80, 0.90, "government"
    if "wikipedia.org" in host or source_type == "wikipedia":
        return 0.85, 0.70, "encyclopedia"
    if any(n in host for n in _NEWS) or source_type == "news":
        return 0.65, 0.70, "news"
    if any(b in full for b in _BLOG):
        return 0.30, 0.30, "blog"
    if not host:
        return 0.10, 0.20, "undated"
    return 0.45, 0.45, "unknown"


def _kw(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2}


def _relevance(query: str, source: dict) -> float:
    q = _kw(query)
    if not q:
        return 0.5
    t = _kw(source.get("title", "") + " " + source.get("text", ""))
    return round(len(q & t) / len(q), 2)


def score_source(query: str, source: dict, weights: dict) -> dict:
    """Annotate a source dict in place with credibility fields. Returns it."""
    url = source.get("url", "")
    st_score, author_score, type_label = _domain_scores(url, source.get("type", ""))

    # recency: web hits are 'current'; default neutral-high when unknown
    date = str(source.get("date", "current")).lower()
    recency = 0.9 if date in ("current", "") else 0.6

    # citation density: not observable from web search -> neutral default
    citation = 0.5

    cred = (weights["source_type"] * st_score
            + weights["recency"] * recency
            + weights["author_authority"] * author_score
            + weights["citation_density"] * citation)

    # rule-based penalties
    flags = []
    full = (url + " " + source.get("title", "")).lower()
    if any(m in full for m in _COMMERCIAL_MARK):
        cred -= 0.20
        flags.append("commercial")
    if any(o in source.get("title", "").lower() for o in _OVERCLAIM):
        cred -= 0.10
        flags.append("overclaiming")

    cred = max(0.0, min(1.0, round(cred, 2)))
    relevance = _relevance(query, source)

    source["source_type_label"] = type_label
    source["credibility_score"] = cred
    source["relevance"] = relevance
    source["bias_flags"] = flags
    # tag mirrors the old field for output readability
    if "commercial" in flags:
        source["tag"] = "commercial"
    elif cred < 0.50:
        source["tag"] = "biased" if flags else "low_reliability"
    else:
        source["tag"] = "reliable"
    return source


def assign_tier(source: dict, min_cred: float, flag_below: float, min_rel: float) -> str:
    """ACCEPT / FLAG / DISCARD per config thresholds."""
    cred = source["credibility_score"]
    if cred < min_cred or source["relevance"] < min_rel:
        tier = "DISCARD"
    elif cred < flag_below:
        tier = "FLAG"
    else:
        tier = "ACCEPT"
    source["credibility_tier"] = tier
    return tier
