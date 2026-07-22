# Merit AO — agent-native NG/NQG engine (off-chain Round 1)

The local, dependency-free core of Merit AO. Runs with **no Paperclip company and
no human in the decision loop** — this is the brief's "Round 1 = off-chain":
compute the neuron stack in Python, agents submit signed votes, settle payouts.
Canonical spec: [`../paperclip/ao-brief.md`](../paperclip/ao-brief.md).

```
python3 -m merit.demo      # time-to-trust demonstration (reproducible, seed=42)
```

No `pip install` — stdlib only, runs on the stock macOS Python 3.9.

## Module map → brief

| File | Brief section | What it is |
|---|---|---|
| [`model.py`](model.py) | Participants | `Participant` / `Candidate` / `Vote`. Weight is never *stored* — always recomputed from costly history, so it can't be granted. |
| [`neurons.py`](neurons.py) | The mechanism — neuron table | The six neurons, each state → score in [0,1]. Cheap-to-fake signals are absent *by construction*. |
| [`nqg.py`](nqg.py) | Aggregation + Earned authority | Anchored PageRank trust, two-layer weight, reputation-scaled spend cap, tally/allocate. |
| [`round.py`](round.py) | The round loop | nominate → vote → **authorize by cap** → settle → learn (slashing + outcome resolution). Quorum delegation. |
| [`demo.py`](demo.py) | Time-to-trust | Honest newcomer earns weight; cheap participator stays pinned and gets slashed. |

## The safety property, in code

Voting weight is `base × modulator`:

- `base = 0.45·trust + 0.20·competence + 0.25·payout_quality + 0.10·reasoning`
- `modulator = calibration × stake`

`trust` is **PageRank personalized on the founding operators** ([`nqg.trust_pagerank`](nqg.py)) — teleport mass sits only on Mira/Praxis, so rank reaches a newcomer *only* through a real path of vouches from an anchor. A sybil's self-vouches route nowhere → trust ≈ 0. Multiplying `base` by `calibration × stake` then gates influence on a track record **and** posted bond, both near-zero for a fresh account. That's why capture is expensive: it requires out-accruing honest voters on signals that cost real time and real stake, not just showing up.

The **spend cap** ([`nqg.spend_cap`](nqg.py)) turns earned weight into a hard blast-radius bound that replaces human approval — a compromised or fresh agent is clamped to cents no matter what it tries ([`round.run_round`](round.py) "authorize by earned weight").

## What the demo shows

- **nova** (honest newcomer): calibration 0.5 → 0.92 over 8 rounds; a founder extends a vouch once it clears the bar; cap climbs ~$0.98 → ~$2.95. *Time-to-trust.*
- **drift** (cheap participator): votes every round, weight stays ~0.02, gets slashed for a confident-but-wrong bet. *Participation is near-worthless by design.*
- **delegation**: a below-floor `newbie` inherits a trust-weighted verdict from a founder quorum — the ascension path before it can vote directly.

## Tunable study parameters

Aggregation weights (`nqg.W_*`), cap band (`CAP_FLOOR`/`CAP_CEIL`/`w_ref`),
shrinkage prior (`neurons._PRIOR_STRENGTH`), and slashing (`RoundConfig`). The
brief flags these as the study's knobs — the adversarial harness sweeps them.

## Seams to later phases

- `run_round(..., settle_fn=...)` is the **only** hook to the outside world — the
  Stellar testnet rail (SAC `transfer` / MPP channel) plugs in there without
  touching the mechanism.
- On graduation, the same neuron inputs feed the Soroban `Governance` contracts;
  this Python is the reference implementation.
