"""
The round loop -- ao-brief.md §"What the AO does". One call runs a full
agent-operated round with no human step:

  nominate -> vote (with confidence + bond) -> tally by earned weight ->
  allocate a fixed pool -> AUTHORIZE each payout against the committer's
  reputation-scaled cap -> settle -> learn (resolve outcomes, slash, update).

`settle_fn` is the only seam to the outside world: in v1 it's a no-op that just
records to an in-memory ledger; the Stellar testnet rail (SAC transfer / MPP
channel) plugs in here without touching the mechanism.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import nqg
from .model import Candidate, Participant, Vote


@dataclass
class RoundConfig:
    top_k: int | None = None            # fund only the k highest-scoring candidates
    slash_confidence: float = 0.70      # a vote this confident...
    bad_outcome: float = 0.30           # ...backing an outcome this poor gets slashed
    slash_fraction: float = 0.50        # fraction of the vote's bond burned
    delegate_floor_raw: float = 0.01    # below this raw weight, a voter must delegate


@dataclass
class RoundResult:
    round_id: int
    weights: dict[str, float]           # normalized voting shares
    raw_weights: dict[str, float]       # absolute earned weight
    caps: dict[str, float]              # each participant's spend cap this round
    scores: dict[str, float]            # per-candidate tally
    allocated: dict[str, float]         # pool split before cap authorization
    paid: dict[str, float]              # what actually settled after cap clamp
    committers: dict[str, str]          # candidate -> deciding (committing) agent
    clipped: dict[str, float] = field(default_factory=dict)  # amount a cap blocked
    slashes: dict[str, float] = field(default_factory=dict)  # participant -> bond burned


def apply_delegation(participants: dict[str, Participant],
                     votes: list[Vote],
                     quorums: dict[str, list[str]],
                     cfg: RoundConfig) -> list[Vote]:
    """Quorum delegation & the ascension path (ao-brief.md). A voter below the
    delegate floor can't move capital directly; it delegates to a quorum of
    trusted participants and inherits their trust-weighted verdict, still
    carrying its own small computed weight. As its weight grows past the floor,
    it starts voting directly -- the permissionless route from unknown to
    delegate, with no whitelisting.

    Returns a new vote list: direct votes from above-floor voters are kept
    as-is; each below-floor voter's votes are replaced by inherited ones.
    """
    raw = nqg.raw_weights(participants)
    weights = nqg.voting_weights(participants)
    kept: list[Vote] = []
    # Index direct votes by voter for quorum lookup.
    by_voter: dict[str, list[Vote]] = {}
    for v in votes:
        by_voter.setdefault(v.voter, []).append(v)

    for pid, p in participants.items():
        pv = by_voter.get(pid, [])
        if raw.get(pid, 0.0) >= cfg.delegate_floor_raw:
            kept.extend(pv)                       # trusted enough to vote directly
            continue
        quorum = [q for q in quorums.get(pid, []) if q in participants]
        if not quorum:
            kept.extend(pv)                       # nobody to delegate to; vote stands
            continue
        # Inherit each quorum member's confidence per candidate, weighted by
        # their voting share, then scale the whole inherited verdict by the
        # delegator's own (small) share so it carries real-but-minor weight.
        qshare = sum(weights.get(q, 0.0) for q in quorum) or 1.0
        inherited: dict[str, float] = {}
        for q in quorum:
            for qv in by_voter.get(q, []):
                inherited[qv.candidate] = inherited.get(qv.candidate, 0.0) + \
                    weights.get(q, 0.0) * qv.confidence
        for cand, conf_sum in inherited.items():
            kept.append(Vote(round_id=pv[0].round_id if pv else -1,
                             voter=pid, candidate=cand,
                             confidence=min(1.0, conf_sum / qshare),
                             bond=0.0))
    return kept


def run_round(round_id: int,
              participants: dict[str, Participant],
              candidates: list[Candidate],
              votes: list[Vote],
              pool: float,
              *,
              outcomes: dict[str, float] | None = None,
              settle_fn=None,
              cfg: RoundConfig = RoundConfig()) -> RoundResult:
    """Execute one full round. `outcomes` maps candidate_id -> realized quality
    in [0, 1]; if omitted it's taken from each Candidate.true_quality (sim mode).
    `settle_fn(recipient, amount)` is called per payment (default: record only).
    """
    raw = nqg.raw_weights(participants)
    weights = nqg.voting_weights(participants)
    caps = {pid: nqg.spend_cap(raw[pid]) for pid in participants}

    scores = nqg.tally(participants, votes)
    allocated = nqg.allocate(scores, pool, top_k=cfg.top_k)

    # --- Authorize by earned weight (replaces any human approval) ---
    # Each funded candidate is committed by its highest-weight supporter; the
    # payment is clamped to that agent's cap. That clamp is the blast-radius
    # bound: a low-trust or compromised agent literally cannot push a big tip.
    supporters: dict[str, list[Vote]] = {}
    for v in votes:
        if v.confidence > 0.5:
            supporters.setdefault(v.candidate, []).append(v)

    paid: dict[str, float] = {}
    clipped: dict[str, float] = {}
    committers: dict[str, str] = {}
    for cand, amount in allocated.items():
        backers = supporters.get(cand, [])
        if not backers or amount <= 0:
            continue
        committer = max(backers, key=lambda v: weights.get(v.voter, 0.0)).voter
        committers[cand] = committer
        authorized = min(amount, caps[committer])
        if authorized < amount:
            clipped[cand] = amount - authorized
        paid[cand] = authorized
        if settle_fn is not None:
            settle_fn(cand, authorized)

    # --- Learn: resolve outcomes, slash, feed history forward ---
    resolved = outcomes or {c.candidate_id: (c.true_quality or 0.0) for c in candidates}
    funded_ids = {c for c, amt in paid.items() if amt > 0}
    slashes: dict[str, float] = {}
    for v in votes:
        v.outcome = resolved.get(v.candidate)
        v.funded = v.candidate in funded_ids
        if v.outcome is None:
            continue
        # Slash a confident bet that backed a genuinely bad pick.
        if v.confidence >= cfg.slash_confidence and v.outcome <= cfg.bad_outcome and v.bond > 0:
            burn = cfg.slash_fraction * v.bond
            p = participants[v.voter]
            burn = min(burn, p.stake_balance)
            p.stake_balance -= burn
            p.total_slashed += burn
            v.slashed = burn
            slashes[v.voter] = slashes.get(v.voter, 0.0) + burn
        participants[v.voter].history.append(v)

    return RoundResult(round_id=round_id, weights=weights, raw_weights=raw,
                       caps=caps, scores=scores, allocated=allocated, paid=paid,
                       committers=committers, clipped=clipped, slashes=slashes)
