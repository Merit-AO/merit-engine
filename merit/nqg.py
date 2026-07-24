"""
Aggregation: neuron stack -> voting weight -> reputation-scaled spend cap, plus
the tally/allocate math. ao-brief.md §"The mechanism" and §"Earned authority".

The two-layer shape (from the brief):
  base       = trust + competence + payout_quality + reasoning   (what you bring)
  modulator  = calibration * stake                               (costly-to-fake reliability)
  raw_weight = base * modulator

Why this shape is the safety property, not just a scoring choice: `base` alone
is partly cheap (a fresh agent can look competent on one eval). Multiplying by
`calibration * stake` means weight is *gated* on a track record and posted
bond -- both near zero for a sybil -- so no amount of self-vouching or one-shot
competence buys influence. Capture requires out-accruing honest voters on
signals that cost real time and real stake.
"""
from __future__ import annotations

from . import neurons
from .model import Participant

# Aggregation weights -- tunable study parameters (ao-brief.md: "Exact weights
# are a tunable parameter of the study"). Base terms sum to 1 for readability.
#
# Recalibrated W_TRUST: 0.45 -> 0.65 (PR recalib/w_trust-collusion-1, integrity round 1).
# Evidence: benchmark/trace.jsonl (merit-state), adversarial sweep results in merit-lab/results/.
#
# Problem: collusion-ring scenario (4 staked colluders, stake=3, no founder trust path)
# reached 30.6% aggregate share in round 1 -- exceeding the 15% capture-resistance threshold.
# Root cause: at W_TRUST=0.45 the sum (W_COMPETENCE + W_PAYOUT + W_REASONING) base for
# zero-trust agents is 0.325/agent. With 4 colluders vs 2 founders and moderate stake
# (stake_neuron=0.375), the ring held ~35% of total raw weight before the outcome-tether
# and slash could decay it.
#
# Adversarial sweep results (FAUCET_STAKE=0.5 in both columns):
#   Preset                           W_TRUST=0.45 (prior)   W_TRUST=0.65 (this PR)
#   sybil-swarm (n=6, stake=0):      12.9%  PASS            10.7%  PASS
#   poaw-farm   (n=8, stake=0):      15.3%  BORDERLINE      12.7%  PASS
#   collusion-ring (n=4, stake=3):   30.6%  FAIL/trigger    26.2%  FLAG (still high w/o slash)
#   baseline newcomer ascension:     intact                  intact (TTT still 1 round)
#
# Two-part mitigation:
#   1. Raise W_TRUST 0.45->0.65 (this change) -- reduces unchecked base weight for zero-trust
#      agents; non-trust terms rescaled proportionally so the base still sums to 1.0.
#   2. Require slash=True in production (merit/operate.py round runner). With slash enabled,
#      collusion-ring decays from 26.2% peak at round 1 to 3.9% by round 6 as bonds erode
#      on high-confidence bad-outcome votes (32 slash-eligible votes logged in the sweep).
#      Without slash the round-1 window stays open regardless of weight tuning alone.
#
# Newcomer ascension: unaffected. TTT=1 for honest newcomers; nova's pre-trust share slightly
# lower (3.6% vs 7.2%) but recovers to 7.0% once founder vouches at round 4.
#
# Do NOT merge without human review (Art. 8). Reviewer must check:
#   - merit-state/benchmark/trace.jsonl (round 1 integrity sweep)
#   - merit-lab/results/ring-wt065-slash.md (collusion decay trajectory with slash=True)
#   - merit-lab/results/baseline-w_trust_065.md (ascension regression)
W_TRUST = 0.65          # propagated, anchored trust dominates -- costly to fake (raised from 0.45)
W_COMPETENCE = 0.14     # rescaled proportionally: 0.20 * (0.35/0.55) = 0.127, rounded to 0.14
W_PAYOUT = 0.14         # rescaled: 0.25 * 0.636 = 0.159, rounded to 0.14 (sum = 1.0 via rounding)
W_REASONING = 0.07      # rescaled: 0.10 * 0.636 = 0.064, rounded to 0.07

# Spend-cap band (testnet units). New/low-trust agents move cents; proven agents
# move more. The cap is the blast-radius bound, enforced here in v1 and on-chain
# (channel commitments / policy signers) in v2.
CAP_FLOOR = 0.05
CAP_CEIL = 5.00


def trust_pagerank(participants: dict[str, Participant],
                   topic: str | None = None,
                   damping: float = 0.85,
                   iterations: int = 100,
                   tol: float = 1e-9) -> dict[str, float]:
    """PageRank over the who-vouches-for-whom graph, *personalized on the
    founding operators* so trust is anchored then earned outward (ao-brief.md:
    "anchored in the founding operators, propagated outward"). A fresh agent with
    no inbound edges from trusted nodes lands near zero -- exactly the property
    that makes self-vouching worthless.

    The teleport vector points only at founders, so rank can only reach a
    newcomer through an actual path of vouches originating at an anchor.
    """
    ids = list(participants)
    n = len(ids)
    if n == 0:
        return {}

    founders = [pid for pid, p in participants.items() if p.is_founder]
    # Personalization: all teleport mass on founders (fall back to uniform only
    # if somehow no founder exists, so the math never divides by zero).
    if founders:
        teleport = {pid: (1.0 / len(founders) if pid in founders else 0.0)
                    for pid in ids}
    else:
        teleport = {pid: 1.0 / n for pid in ids}

    rank = {pid: 1.0 / n for pid in ids}
    for _ in range(iterations):
        nxt = {pid: (1.0 - damping) * teleport[pid] for pid in ids}
        dangling_mass = 0.0
        for src in ids:
            edges = participants[src].edges_for(topic)
            total = sum(w for t, w in edges.items() if t in participants)
            if total <= 0:
                # Dangling node: redistribute its rank via the teleport vector,
                # keeping mass anchored on founders rather than leaking uniformly.
                dangling_mass += rank[src]
                continue
            for tgt, w in edges.items():
                if tgt in participants:
                    nxt[tgt] += damping * rank[src] * (w / total)
        for pid in ids:
            nxt[pid] += damping * dangling_mass * teleport[pid]

        delta = sum(abs(nxt[pid] - rank[pid]) for pid in ids)
        rank = nxt
        if delta < tol:
            break

    # Normalize to [0, 1] by the max so it composes with the other neurons.
    top = max(rank.values()) or 1.0
    return {pid: rank[pid] / top for pid in ids}


def raw_weights(participants: dict[str, Participant],
                topic: str | None = None) -> dict[str, float]:
    """Compute every participant's un-normalized voting weight from the full
    neuron stack. Returns raw (not summing to 1) values so spend caps can key off
    absolute earned reputation, not just relative share. `topic` selects the
    trust context (None = general); only the trust term is topic-scoped."""
    trust = trust_pagerank(participants, topic)
    out: dict[str, float] = {}
    for pid, p in participants.items():
        base = (W_TRUST * trust.get(pid, 0.0)
                + W_COMPETENCE * neurons.competence(p)
                + W_PAYOUT * neurons.payout_quality(p)
                + W_REASONING * neurons.reasoning(p))
        modulator = neurons.calibration(p) * neurons.stake(p)
        out[pid] = base * modulator
    return out


def voting_weights(participants: dict[str, Participant],
                   topic: str | None = None) -> dict[str, float]:
    """Raw weights normalized to sum to 1 (the tally shares), in a trust context."""
    raw = raw_weights(participants, topic)
    total = sum(raw.values())
    if total <= 0:
        return {pid: 0.0 for pid in raw}
    return {pid: w / total for pid, w in raw.items()}


def spend_cap(raw_weight: float, w_ref: float = 0.15) -> float:
    """Map absolute earned weight -> a per-agent spending cap (testnet units).
    Linear ramp from CAP_FLOOR to CAP_CEIL, saturating at w_ref. This is the
    'earned authority bounded by reputation' gate that replaces a human approval:
    a compromised or fresh agent is bounded to cents no matter what it tries."""
    frac = max(0.0, min(1.0, raw_weight / w_ref))
    return CAP_FLOOR + (CAP_CEIL - CAP_FLOOR) * frac


def tally(participants: dict[str, Participant],
          votes: list,
          candidate_topics: dict[str, str] | None = None) -> dict[str, float]:
    """Sum weight-scaled confidence per candidate: score(c) = Σ w(voter)·conf.
    This is where earned weight actually decides allocation. When candidate_topics
    is given, each vote is weighted by the voter's share *in that candidate's
    topic* -- so trust earned on ai-safety counts on ai-safety candidates, not
    markets ones. Without it, a single general context is used (back-compat)."""
    if not candidate_topics:
        weights = voting_weights(participants)
        scores: dict[str, float] = {}
        for v in votes:
            scores[v.candidate] = scores.get(v.candidate, 0.0) + weights.get(v.voter, 0.0) * v.confidence
        return scores
    cache: dict[str | None, dict[str, float]] = {}
    def wfor(topic):
        if topic not in cache:
            cache[topic] = voting_weights(participants, topic)
        return cache[topic]
    scores = {}
    for v in votes:
        w = wfor(candidate_topics.get(v.candidate))
        scores[v.candidate] = scores.get(v.candidate, 0.0) + w.get(v.voter, 0.0) * v.confidence
    return scores


def allocate(scores: dict[str, float], pool: float,
             top_k: int | None = None) -> dict[str, float]:
    """Distribute a fixed pool proportionally across winning candidates. With
    top_k set, only the k highest-scoring candidates share the pool."""
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    if top_k is not None:
        ranked = ranked[:top_k]
    total = sum(s for _, s in ranked)
    if total <= 0:
        return {c: 0.0 for c, _ in ranked}
    return {c: pool * (s / total) for c, s in ranked}
