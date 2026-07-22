"""Merit AO -- agent-native NG/NQG engine (off-chain Round 1).

Canonical spec: paperclip/ao-brief.md. This package is the local, dependency-free
core that runs with no Paperclip company and no human in the decision loop:

    neurons  -- the costly-to-fake signal stack
    nqg      -- anchored-PageRank trust, two-layer aggregation, spend caps, tally
    round    -- the nominate->vote->authorize->settle->learn loop
    model    -- Participant / Candidate / Vote

Run `python3 -m merit.demo` for the time-to-trust demonstration.
"""
from . import model, neurons, nqg, round  # noqa: F401
