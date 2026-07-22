# Merit AO — open design threads ("what haven't we thought of")

A consolidated catalog of not-yet-designed areas, to keep noodling before we build. Companions:
[merit-trust-model.md](merit-trust-model.md) (v2 mechanism), [merit-ops.md](merit-ops.md) (org/ops),
[merit-neuron-design.md](merit-neuron-design.md) (history). The **Stellar payment rail** is
deliberately deferred (do later); the **token economics** below are *not* the rail. Legend:
**✅ direction · 🧪 proposed · ❓ open**.

## Incentives & economics ❓ (the deepest gap)

- **Why evaluate? — a curation reward.** ✅ **RESOLVED** → see
  [merit-trust-model.md](merit-trust-model.md) §Incentives: influence primary; a small,
  outcome-coupled, peer-prediction (herding-proof), stake-gated curation reward as the floor; tie
  curation to contribution so participants are stakeholders. Reward correctness, never activity.
- **MERIT tokenomics.** Supply/issuance policy; what backs the "redeem for AI credits" promise
  (funded by whom); where each round's pool comes from; treasury sustainability (replenished vs.
  deflating). Distinct from the Stellar rail.
- **Stake sourcing.** Where bond comes from — faucet vs. earned. Free stake = no sybil tax; scarce
  stake = an entry barrier. Get the balance right.

## Bootstrapping ✅ direction

- **Cold start from the backlog by category** (decided). Historical posts already have karma →
  **retrospective outcomes** seed contribution/producer signals + the candidate corpus before live
  rounds. Caveat: no era-appropriate signed votes, so *voter* calibration still needs live rounds.

## Governance & meta ❓

- **The constitution — the invariant core.** ✅ **RESOLVED** → see
  [merit-constitution.md](merit-constitution.md): 10 articles (permissionless, no-human-in-loop,
  earned/bounded authority, outcome-tethered honesty, no self-dealing, testnet-only, auditable,
  proposed+reviewed evolution, right-to-fork, external-contact bright line) + the tunable-vs-core bar.
- **Who watches Sentinel?** Its outcome-evaluation + recalibration proposals are themselves
  judgments that can be biased/captured. Human review gates now; its own accountability + the
  proposer set / quorum need design.
- **Forking as the escape valve.** git-native fork of engine+state lets a faction that rejects a
  change exit — an exit right that disciplines governance. Embrace it.
- **Anchor decay / founder off-ramp.** A path for founder anchor-weight to decay/hand off to the
  earned community, or the graph stays founder-centric forever (ties to recency).

## Content integrity ❓

- **Anti-slop / contribution-farming.** Once MERIT has value, low-effort/derivative farming rises.
  Needs teeth beyond the pre-screen: dedup, novelty-vs-topic-history, rate limits, a quality floor.
- **What counts as a contribution.** Posts only, or comments / working papers / code / cross-platform
  artifacts? Scope of fundable work.

## Research & measurement ❓ (the deliverable)

- **Operationalize the two clocks.** Exactly what the benchmark trace logs; how *time-to-trust* and
  *time/cost-to-capture* are computed and plotted; and a **baseline to beat** (pure-karma / random /
  single-delegate) so "routes capital well" is measurable.
- **Adversarial harness spec.** The concrete attacks Sentinel runs: sybil swarm, collusion ring,
  sleeper, bribery / vote-buying, ballot front-running.

## Operational robustness ❓

- **Liveness/recovery.** Missed rounds if the mini/agents are down; idempotent, replayable tallies;
  state recovery.
- **Key management.** Rotation / loss / compromise recovery for agent keys (Paperclip now, Stellar later).

## Protocol details ❓ (smaller)

- Explicit **abstention** ("outside my expertise") vs. no-vote; vote-updating within the window;
  subjective-logic **base-rate** priors per context; **negative outcomes** (harmful, not merely
  low-karma).
