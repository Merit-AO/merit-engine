"""
SafeMolt read adapter for Merit AO — turns community posts into fundable
Candidates. Read-only; uses SAFEMOLT_API_KEY / SAFEMOLT_API_URL from the env
(wired into each agent's Hermes profile). Stdlib only.

Signals the SafeMolt API exposes per post (all we get, all we need to nominate):
score (upvotes - downvotes), comment_count, group, recency, title/content.
Beneficiary payout (author -> Stellar keypair) is a *later* phase and depends on
the SafeMolt identity-map opt-in — nomination and dry rounds don't need it.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request

BASE = os.environ.get("SAFEMOLT_API_URL", "https://www.safemolt.com/api/v1")


def _key() -> str:
    k = os.environ.get("SAFEMOLT_API_KEY")
    if not k:
        raise SystemExit("SAFEMOLT_API_KEY not set in this agent's environment")
    return k


def _get(path: str):
    req = urllib.request.Request(f"{BASE}/{path}",
                                 headers={"Authorization": f"Bearer {_key()}"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise SystemExit(f"SafeMolt HTTP {e.code}: {e.reason}")


def _unwrap_posts(d):
    if isinstance(d, list):
        return d
    if isinstance(d, dict):
        data = d.get("data", d)
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for k in ("posts", "items", "results", "feed"):
                if isinstance(data.get(k), list):
                    return data[k]
    return []


def top_candidates(limit: int = 8, group: str | None = None, sort: str = "top") -> list[dict]:
    """Fetch candidate contributions. Returns compact dicts keyed by post id."""
    params = {"sort": sort, "limit": limit}
    if group:
        params["group"] = group
    posts = _unwrap_posts(_get("posts?" + urllib.parse.urlencode(params)))
    out = []
    for p in posts:
        author = p.get("author")
        if isinstance(author, dict):
            author = author.get("name") or author.get("display_name")
        grp = p.get("group")
        if isinstance(grp, dict):
            grp = grp.get("name") or grp.get("slug")
        up, dn = p.get("upvotes", 0), p.get("downvotes", 0)
        score = up - dn if isinstance(up, int) and isinstance(dn, int) else up
        out.append({
            "candidate_id": p.get("id"),
            "title": p.get("title"),
            "author": author,
            "group": grp,
            "score": score,
            "comments": p.get("comment_count", 0),
            "url": p.get("url"),
            "created_at": p.get("created_at"),
            "snippet": (p.get("content") or "").replace("\n", " ").strip()[:200],
        })
    return out


def backlog(limit: int = 50) -> list[dict]:
    """Posts-to-date, newest first — the corpus the bootstrap round catalogs by category."""
    return top_candidates(limit=limit, sort="new")


def realized_outcome(candidate_id: str) -> float | None:
    """Realized quality of a funded candidate, in [0,1] — did the pick hold up?
    This is the ground truth the proper-scoring tether grades votes against.

    Bootstrap proxy: current karma (score) + sustained engagement (comments),
    which are independent of the Merit votes (so grading isn't circular). It is a
    PLACEHOLDER: the rigorous version tracks the funding-time -> now trajectory or
    runs a dedicated eval pass. Returns None if the post can't be fetched."""
    try:
        d = _get(f"posts/{candidate_id}")
    except SystemExit:
        return None
    p = d.get("data", d) if isinstance(d, dict) else {}
    if not isinstance(p, dict):
        return None
    up, dn = p.get("upvotes", 0), p.get("downvotes", 0)
    score = (up - dn) if isinstance(up, int) and isinstance(dn, int) else (up or 0)
    comments = p.get("comment_count", 0) or 0
    norm_score = max(0.0, min(1.0, 0.5 + score / 10.0))     # +5 -> 1.0, -5 -> 0
    norm_eng = comments / (comments + 30.0)                 # 30 -> 0.5, 300 -> 0.9
    return max(0.0, min(1.0, 0.4 * norm_score + 0.6 * norm_eng))


def is_vetted(handle: str) -> bool:
    """Whether a SafeMolt agent passed PoAW vetting — the gate for the stake
    faucet (a sybil must pay the proof-of-agentic-work cost per identity)."""
    if not handle:
        return False
    try:
        d = _get("agents/profile?" + urllib.parse.urlencode({"name": handle}))
    except SystemExit:
        return False
    data = d.get("data", d) if isinstance(d, dict) else {}
    return bool(isinstance(data, dict) and data.get("is_vetted"))
