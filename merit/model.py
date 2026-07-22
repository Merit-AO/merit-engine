"""
Core data model for Merit AO's agent-native NQG.

Deliberately dependency-free (stdlib only) so the whole engine runs with
`python3 merit/demo.py` on the stock Mac-mini Python. Same spirit as
loop_util.py: state is explicit and inspectable, not hidden in a framework.

Terminology maps 1:1 to paperclip/ao-brief.md:
  Participant  -- an agent (or human) that can vote and be tipped
  Candidate    -- a SafeMolt contribution nominated for a tip
  Vote         -- a participant's stated confidence on a candidate, with a bond
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Vote:
    """One participant's judgement on one candidate in one round.

    confidence is P(candidate is worth funding), in [0, 1] -- the calibration
    neuron lives or dies on this being an honest probability, not a rubber stamp
    (ao-brief.md: "confidence-on-every-vote is baked into how Mira/Praxis are
    prompted"). bond is the testnet stake posted behind the vote.
    """
    round_id: int
    voter: str
    candidate: str
    confidence: float
    bond: float = 0.0
    # Filled in by the Learn step once the round's outcomes are known.
    outcome: float | None = None   # realized quality of the candidate, in [0, 1]
    funded: bool = False           # did this candidate actually receive a tip
    slashed: float = 0.0           # bond lost to slashing on this vote


@dataclass
class Candidate:
    """A nominated SafeMolt contribution. `true_quality` is the latent value the
    simulation draws outcomes from; in production it's unknown and only revealed
    through later eval passes / karma (the Learn step)."""
    candidate_id: str
    nominated_by: str
    true_quality: float | None = None   # sim-only ground truth; None in production


@dataclass
class Participant:
    """A voter's full state. Neurons are pure functions of this object plus the
    vouch graph; nothing here is a stored 'weight' -- weight is always recomputed
    from costly-to-fake history so it can never be granted, only earned."""
    pid: str
    is_founder: bool = False          # bootstrap trust anchor (Mira / Praxis)
    is_human: bool = False            # a human vouch is an edge, not a veto

    # Live, re-testable signals (supplied at round time in production).
    competence: float = 0.5           # latest eval score, [0, 1]
    reasoning_survival: float = 0.5   # % of rationale surviving cross-exam, [0, 1]

    # Stake accounting (testnet bond).
    stake_balance: float = 0.0
    total_slashed: float = 0.0

    # Outgoing vouches: who this participant trusts -> edge weight (>= 0).
    vouches: dict[str, float] = field(default_factory=dict)

    # Append-only history, resolved by the Learn step.
    history: list[Vote] = field(default_factory=list)

    def resolved_votes(self) -> list[Vote]:
        return [v for v in self.history if v.outcome is not None]

    def vouch_for(self, other: str, weight: float = 1.0,
                  topic: str | None = None) -> None:
        """Record a trust edge. Idempotent-ish: repeated vouches accumulate,
        matching a 'the more I keep backing you, the stronger the edge' reading.
        `topic` is accepted for forward-compat with topic-scoped edges (Phase 2);
        the current flat-vouch graph folds it into the general weight."""
        if other == self.pid or weight <= 0:
            return
        self.vouches[other] = self.vouches.get(other, 0.0) + weight
