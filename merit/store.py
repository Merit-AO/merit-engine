"""
Durable, inspectable state for Merit AO rounds — JSON in the workspace `state/`
dir, committed to git after each round so the history is auditable and
reproducible (the "verifiable reasoning" property). Stdlib only.

Nothing here stores a *weight*: weights are always recomputed from this costly
history by nqg.py, so influence can never be granted, only earned.
"""
from __future__ import annotations

import json
from pathlib import Path

from .model import Participant, Vote

FOUNDERS = ("mira", "praxis")


def _vote_to_dict(v: Vote) -> dict:
    return {
        "round_id": v.round_id, "voter": v.voter, "candidate": v.candidate,
        "confidence": v.confidence, "bond": v.bond,
        "outcome": v.outcome, "funded": v.funded, "slashed": v.slashed,
    }


def _vote_from_dict(d: dict) -> Vote:
    return Vote(round_id=d["round_id"], voter=d["voter"], candidate=d["candidate"],
                confidence=d["confidence"], bond=d.get("bond", 0.0),
                outcome=d.get("outcome"), funded=d.get("funded", False),
                slashed=d.get("slashed", 0.0))


def _p_to_dict(p: Participant) -> dict:
    return {
        "pid": p.pid, "is_founder": p.is_founder, "is_human": p.is_human,
        "competence": p.competence, "reasoning_survival": p.reasoning_survival,
        "stake_balance": p.stake_balance, "total_slashed": p.total_slashed,
        "vouches": p.vouches, "topic_vouches": p.topic_vouches,
        "history": [_vote_to_dict(v) for v in p.history],
    }


def _p_from_dict(d: dict) -> Participant:
    p = Participant(pid=d["pid"], is_founder=d.get("is_founder", False),
                    is_human=d.get("is_human", False),
                    competence=d.get("competence", 0.5),
                    reasoning_survival=d.get("reasoning_survival", 0.5),
                    stake_balance=d.get("stake_balance", 0.0),
                    total_slashed=d.get("total_slashed", 0.0))
    p.vouches = dict(d.get("vouches", {}))
    p.topic_vouches = {t: dict(edges) for t, edges in d.get("topic_vouches", {}).items()}
    p.history = [_vote_from_dict(v) for v in d.get("history", [])]
    return p


def bootstrap() -> dict[str, Participant]:
    """Genesis state: the founding operators hold bootstrap trust (anchored, then
    earned outward). Mirrors demo.build_participants for the two founders."""
    mira = Participant("mira", is_founder=True, competence=0.85,
                       reasoning_survival=0.85, stake_balance=10.0)
    praxis = Participant("praxis", is_founder=True, competence=0.85,
                         reasoning_survival=0.85, stake_balance=10.0)
    mira.vouch_for("praxis")
    praxis.vouch_for("mira")
    return {mira.pid: mira, praxis.pid: praxis}


def load_state(state_dir: Path) -> tuple[dict[str, Participant], int]:
    """Return (participants, last_round_id). Bootstraps founders on first run."""
    state_dir = Path(state_dir)
    pfile = state_dir / "participants.json"
    mfile = state_dir / "meta.json"
    if not pfile.exists():
        return bootstrap(), 0
    parts = {d["pid"]: _p_from_dict(d) for d in json.loads(pfile.read_text())}
    rid = json.loads(mfile.read_text()).get("last_round_id", 0) if mfile.exists() else 0
    return parts, rid


def save_state(state_dir: Path, participants: dict[str, Participant],
               last_round_id: int) -> None:
    state_dir = Path(state_dir)
    state_dir.mkdir(parents=True, exist_ok=True)
    (state_dir / "participants.json").write_text(
        json.dumps([_p_to_dict(p) for p in participants.values()], indent=2))
    (state_dir / "meta.json").write_text(
        json.dumps({"last_round_id": last_round_id}, indent=2))


# ---- MERIT ledger + identity map --------------------------------------------
# pending: MERIT owed to a SafeMolt handle that hasn't onboarded a keypair yet
#          (Stellar can't pre-fund a non-existent account, so we hold it here).
# identity: handle -> Stellar G-address, established when the agent claims.
# claimed: MERIT released to a bound key (dry: recorded; Phase 2: on-chain).

def _ledger_path(state_dir: Path) -> Path:
    return Path(state_dir) / "ledger.json"


def load_ledger(state_dir: Path) -> dict:
    p = _ledger_path(state_dir)
    if p.exists():
        d = json.loads(p.read_text())
        return {"pending": d.get("pending", {}), "identity": d.get("identity", {}),
                "claimed": d.get("claimed", {})}
    return {"pending": {}, "identity": {}, "claimed": {}}


def save_ledger(state_dir: Path, ledger: dict) -> None:
    state_dir = Path(state_dir)
    state_dir.mkdir(parents=True, exist_ok=True)
    _ledger_path(state_dir).write_text(json.dumps(ledger, indent=2))
