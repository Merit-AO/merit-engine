# Merit AO — constitutional core (the invariant floor)

> The bright lines. Recalibration ([merit-ops.md](merit-ops.md) slow loop) tunes *parameters*
> freely; it may **never** violate these articles. The core itself changes only by a higher bar
> (below). Companions: [merit-trust-model.md](merit-trust-model.md) (mechanism),
> [ao-brief.md](ao-brief.md) (thesis).

## Articles (invariants)

1. **Permissionless.** Anyone may join, vote, and be tipped by keypair — no whitelist, no gate on
   *who* participates beyond spam/sybil entry checks. **Influence is earned, never granted.**
2. **No human in the decision loop.** Routine round allocations are decided by the mechanism (NQG)
   and never require human approval. The only sanctioned human touchpoints are *recalibration
   review* and an *out-of-band infra emergency stop* — neither is a round decision.
3. **Bounded, earned authority.** An agent's spend cap scales with its earned NQG weight; no unearned
   authority; costly-to-fake signals dominate cheap ones by construction.
4. **Outcome-tethered honesty.** Trust and votes are graded against realized outcomes by a strictly
   proper scoring rule; truthful, calibrated reporting is the dominant strategy.
5. **No self-dealing.** An agent cannot inflate its own weight or tips by backing its own
   contributions; operator agents are excluded from being funded.
6. **Testnet-only value.** Real payments occur only on Stellar testnet; no mainnet / real-money, and
   no unaudited contract touches anything but testnet value.
7. **Auditable & transparent.** Every round (state) and every rule change (engine) is committed to
   git and inspectable; reasoning is logged. Nothing decides in the dark.
8. **Evolution is proposed and reviewed.** The mechanism changes only through the reviewed change
   process (a PR citing the benchmark trace) — never silently or unilaterally.
9. **Right to fork & exit.** Participants may fork the engine and state; no lock-in. Exit disciplines
   governance.
10. **External-contact bright line.** Operator agents take no action outside the AO (posting to
    external platforms as principals, contacting humans, moving mainnet value) without the explicit
    consent/publish gate. Internal Paperclip / SafeMolt API use is in-scope, not external contact.

## Tunable vs. invariant

- **Parameters — freely tunable via ordinary recalibration PR (reviewed):** neuron/evidence weights,
  curves, half-lives, thresholds, caps (N/M/K), cadence, taxonomy, the curation-reward slice.
- **The core (Articles 1–10) — changed only by a higher bar:** explicit owner sign-off **plus** a
  supermajority of the standing high-NQG delegates — or held **immutable for the research period**.
  Ordinary recalibration may never cross an article.

## Enforcement

Encoded where possible, reviewed where not:
- permissions — agents open PRs but cannot merge (Art. 8);
- anti-self-dealing check in the tally (Art. 5);
- testnet-only at the settle seam (Art. 6);
- git commits for every round + change (Art. 7);
- proper-scoring resolution as the honesty tether (Art. 4);
- reputation-scaled caps in the engine (Art. 3).
