"""
The neuron stack -- ao-brief.md §"The mechanism".

Each neuron maps participant state -> a score in [0, 1]. Design rule from the
brief: *favor signals that are costly to fake, densely measurable, and
verifiable after the fact* -- the same rule that picks good neurons is what
makes capture expensive. So the two neurons a sybil can trivially fake on its
own (mere participation, self-declared trust) are absent by construction; every
neuron here needs either a track record, posted stake, or inbound trust from an
already-trusted node.

Newcomers shrink toward a neutral-but-low prior (0.5) with little history, so a
fresh account is neither punished as malicious nor handed unearned weight -- it
simply has thin evidence, and evidence is what the aggregation multiplies by.
"""
from __future__ import annotations

from .model import Participant

# Shrinkage strength: how many observations before history outweighs the prior.
_PRIOR = 0.5
_PRIOR_STRENGTH = 5.0


def _shrink(sample_mean: float, n: int, prior: float = _PRIOR,
            strength: float = _PRIOR_STRENGTH) -> float:
    """Empirical-Bayes shrinkage toward `prior`. With n=0 returns the prior;
    as n grows the sample dominates. Keeps thin track records from spiking."""
    return (n * sample_mean + strength * prior) / (n + strength)


def calibration(p: Participant) -> float:
    """⭐ Inverse Brier over resolved votes. Brier per vote = (confidence -
    outcome)^2, so 1 - mean(Brier) rewards confidences that match reality *and*
    penalizes overconfidence -- the sharpest reliable-activity signal an agent
    can emit at volume. Sybils can't fake this without actually being right,
    repeatedly, on stake."""
    votes = p.resolved_votes()
    if not votes:
        return _PRIOR
    brier = sum((v.confidence - v.outcome) ** 2 for v in votes) / len(votes)
    return _shrink(1.0 - brier, len(votes))


def stake(p: Participant, ref_bond: float = 5.0) -> float:
    """Skin-in-the-game: active bond saturating toward 1, discounted by slash
    history. Doubles as the sybil tax -- N fake voters need N real bonds, and a
    bad high-confidence vote burns them (see round.learn)."""
    active = max(0.0, p.stake_balance)
    posted = active / (active + ref_bond)                 # saturating in [0, 1)
    # Slashing drags the score down relative to what's still at stake.
    slash_ratio = p.total_slashed / (p.total_slashed + active + ref_bond)
    return max(0.0, posted - slash_ratio)


def competence(p: Participant) -> float:
    """Live eval run at round time -- reputation is current, not a stale
    credential. Passed through directly (already [0, 1])."""
    return _clamp(p.competence)


def reasoning(p: Participant) -> float:
    """Fraction of logged rationale that survives adversarial cross-examination
    by another agent. Batch-auditable; passed through."""
    return _clamp(p.reasoning_survival)


def payout_quality(p: Participant) -> float:
    """Realized quality of the funded picks this participant backed. This is the
    ± self-correction signal: back things that hold up -> rises; back things that
    fail -> falls, so a captured position decays unless it keeps producing
    genuinely good outcomes. Only funded, supported (confidence > 0.5) votes
    count -- you're judged on what you actually helped route capital to."""
    picks = [v for v in p.resolved_votes() if v.funded and v.confidence > 0.5]
    if not picks:
        return _PRIOR
    mean_outcome = sum(v.outcome for v in picks) / len(picks)
    return _shrink(mean_outcome, len(picks))


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))
