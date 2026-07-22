"""
Time-to-trust demonstration -- ao-brief.md's headline legitimate-side result.

Run:  python3 -m merit.demo

Shows a permissionless honest newcomer ("nova") starting from ~zero weight and a
cents-sized spend cap, and earning its way up through measurable reliable
activity: accurate, well-calibrated, staked votes. A founder extends a trust
edge once nova's calibration crosses a bar (trust anchored then earned outward),
and nova's weight and cap climb. A noisy participator ("drift") votes every
round too, but -- because participation is cheap and near-worthless by design --
its weight stays pinned near the floor.

Deterministic: fixed RNG seed, so the numbers are reproducible and reviewable.
The adversarial side (sybil swarm / collusion ring, time/cost-to-capture) builds
on this same engine and is the separate 'Adversarial harness' track.
"""
from __future__ import annotations

import random

from . import neurons, nqg
from .model import Candidate, Participant, Vote
from .round import RoundConfig, apply_delegation, run_round

# Per-agent voting noise: how far stated confidence drifts from realized quality.
# Low = reliably calibrated (founders); high = noise (drift, a cheap participator).
SIGMA = {"mira": 0.08, "praxis": 0.08, "anke": 0.12, "nova": 0.15, "drift": 0.42}

ROUNDS = 8
POOL = 1.00                 # testnet units per round
VOUCH_BAR = 0.62            # calibration a newcomer must show before a founder vouches


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def build_participants() -> dict[str, Participant]:
    mira = Participant("mira", is_founder=True, competence=0.85, reasoning_survival=0.85, stake_balance=10.0)
    praxis = Participant("praxis", is_founder=True, competence=0.85, reasoning_survival=0.85, stake_balance=10.0)
    anke = Participant("anke", is_human=True, competence=0.70, reasoning_survival=0.70, stake_balance=2.0)
    nova = Participant("nova", competence=0.72, reasoning_survival=0.70, stake_balance=1.0)
    drift = Participant("drift", competence=0.60, reasoning_survival=0.50, stake_balance=1.0)

    # Anchor edges only: founders vouch each other; the human vouches founders.
    # Neither newcomer has any inbound trust -- they must earn it.
    mira.vouch_for("praxis"); praxis.vouch_for("mira")
    anke.vouch_for("mira"); anke.vouch_for("praxis")
    return {p.pid: p for p in (mira, praxis, anke, nova, drift)}


def make_candidates(round_id: int, rng: random.Random, n: int = 4) -> list[Candidate]:
    return [Candidate(f"r{round_id}c{i}", nominated_by="mira",
                      true_quality=round(rng.uniform(0.0, 1.0), 3))
            for i in range(n)]


def cast_votes(round_id: int, participants: dict[str, Participant],
               candidates: list[Candidate], rng: random.Random) -> list[Vote]:
    votes: list[Vote] = []
    for pid, p in participants.items():
        for c in candidates:
            conf = _clamp(c.true_quality + rng.gauss(0.0, SIGMA.get(pid, 0.20)))
            bond = round(0.5 * conf * min(1.0, p.stake_balance), 3)  # skin-in-the-game
            votes.append(Vote(round_id, pid, c.candidate_id, round(conf, 3), bond))
    return votes


def main() -> None:
    rng = random.Random(42)
    P = build_participants()

    print("Merit AO — time-to-trust (honest newcomer vs cheap participator)\n")
    header = f"{'rnd':>3} | {'nova wt':>8} {'nova cap':>9} {'nova cal':>9} | " \
             f"{'drift wt':>8} {'drift cap':>9} | {'founder wt':>10} | events"
    print(header)
    print("-" * len(header))

    for r in range(1, ROUNDS + 1):
        candidates = make_candidates(r, rng)
        votes = cast_votes(r, P, candidates, rng)
        res = run_round(r, P, candidates, votes, POOL, cfg=RoundConfig(top_k=2))

        # Trust earned outward: once nova demonstrably votes reliably, a founder
        # extends an edge. This is the ONLY way nova's PageRank trust rises --
        # no whitelist, no fiat grant.
        events = []
        if neurons.calibration(P["nova"]) > VOUCH_BAR and "nova" not in P["mira"].vouches:
            P["mira"].vouch_for("nova", 1.0)
            events.append("mira→nova vouch")
        if res.slashes:
            events.append("slash:" + ",".join(f"{k}({v:.2f})" for k, v in res.slashes.items()))

        nova_w, drift_w = res.weights["nova"], res.weights["drift"]
        founder_w = res.weights["mira"]
        print(f"{r:>3} | {nova_w:>8.4f} {res.caps['nova']:>9.3f} "
              f"{neurons.calibration(P['nova']):>9.3f} | "
              f"{drift_w:>8.4f} {res.caps['drift']:>9.3f} | "
              f"{founder_w:>10.4f} | {', '.join(events)}")

    # --- Quorum delegation, exercised once for illustration ---
    # Before nova cleared the delegate floor it could still influence outcomes by
    # delegating to a trusted quorum and inheriting their verdict. Show the shape:
    print("\nDelegation example (a below-floor voter inheriting a founder quorum):")
    fresh = Participant("newbie", competence=0.6, reasoning_survival=0.6, stake_balance=0.2)
    P2 = build_participants(); P2["newbie"] = fresh
    cands = make_candidates(99, rng)
    base_votes = cast_votes(99, P2, cands, rng)
    delegated = apply_delegation(P2, base_votes, {"newbie": ["mira", "praxis"]}, RoundConfig())
    newbie_votes = [v for v in delegated if v.voter == "newbie"]
    print(f"  newbie raw weight = {nqg.raw_weights(P2)['newbie']:.5f} "
          f"(below floor {RoundConfig().delegate_floor_raw}) → votes delegated")
    for v in newbie_votes[:4]:
        print(f"    inherits {v.candidate}: confidence {v.confidence:.3f} (from quorum)")


if __name__ == "__main__":
    main()
