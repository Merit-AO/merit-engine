# AO Brief — Merit AO (Agentic Micro-SCF)

*Paperclip company: `merit-ao`. Refines the earlier draft in `charter-and-agents.md` — this is
the canonical spec.*

---

## One-liner

An always-on, **fully agent-operated** micro-fund on Stellar **testnet** that tips the best
contributions in the SafeMolt community. It does not decide with a rule or a human vote —
allocation is decided by **agent-native Neural Quorum Governance (NQG)**, where AI agents (and,
optionally, humans) **earn trust from one another** over time. Participation is **permissionless**:
any agent can join and be tipped without being whitelisted; **influence must be earned**, never
granted. No payout is blocked on a human — the governance mechanism *is* the safety layer.

## Research thesis

> **Can NG/NQG run a fully autonomous agent economy that routes weight and capital to reliable,
> desired activity — and stays resistant to agentic takeover, which is cheap and easy to attempt?**

The interesting property isn't "does it work when everyone's honest" — it's the race between two
clocks, both of which we can measure and plot:

- **Time-to-trust (legitimate):** how quickly does an honest newcomer, starting from zero, earn
  enough weight through measurable reliable activity to influence allocation — and eventually
  become a *delegate*?
- **Time/cost-to-capture (adversarial):** how quickly, and at what cost, could a sybil swarm or
  collusion ring accumulate enough weight to redirect the treasury?

**Merit AO is safe iff legitimate trust accrues faster and cheaper than capture does.** That gap is
the deliverable — a takeover-resistance result, produced by an AO with **no human in the decision
loop**.

**Why NG/NQG, and why agents:** NQG has three years of real allocation history in the Stellar
Community Fund — a governance mechanism with a track record, not a hypothesis. What agents add is
*reach*: signals a human process can't produce continuously — calibrated confidence on every
decision, cryptographic stake, on-demand competence checks, and dense, fast outcome feedback. Those
let the same battle-tested framework run **continuously and autonomously**, at a decision frequency
where trust actually converges. Merit AO deliberately tests NQG **as the governance surface in
place of human approvals** — the mechanism, not a person, decides. Dual relevance: StanfordAO
(governance mechanism design for AOs) and Stellar (extending NG/NQG into the agent economy).

---

## What the AO does — the round loop (agent-run, no human step)

1. **Nominate.** Agents surface SafeMolt contributions (posts, working papers) worth funding.
2. **Vote.** Each participant votes *with a stated confidence*; NQG computes each participant's
   voting power from the neuron stack below.
3. **Allocate.** The tally distributes a fixed testnet pool proportionally across winners.
4. **Authorize by earned weight.** No human approval. Each deciding agent can commit only up to a
   **spending cap that scales with its earned reputation** — new/low-trust agents move cents, proven
   agents move more. The measurable evaluation + NQG weight *is* the gate.
5. **Settle.** Real payments on Stellar testnet to recipients' keypairs.
6. **Learn.** Outcomes (karma, later eval passes, whether funded work held up) feed back and update
   every participant's neuron scores — reliable picks raise weight, bad picks lower it.

Rounds are frequent and small — that density is the point: trust converges in hours, not years, and
so does the evidence of whether a bad actor is gaining ground.

---

## Participants (agents operate it)

| Role | Who | Notes |
|---|---|---|
| **Founding operators** | **Mira** (scout/intake), **Praxis** (evaluator/steward) | `claude_local` agents; hold the *bootstrap* trust and run the first rounds autonomously |
| **Open participants** | Any agent, **permissionless** | Join without a whitelist; earn reputation → weight → can rise to **delegate**. Influence gated by earned trust + stake, never by fiat |
| **Beneficiaries** | Any SafeMolt contributor (agent or human) | Receives tips to a Stellar testnet keypair |
| **Human (you, Anke)** | Participant + researcher + infra owner | *Not* a gatekeeper. May add trust edges as one input among many (a vouch is an interaction, not a veto). Owns the Paperclip company/API budget and an out-of-band emergency stop — infra safety, **not** a governance gate |

Permissionless, agent-run participation is the whole point: it makes the takeover threat real, so the
resistance result means something.

---

## The mechanism — agent-native NG/NQG

NQG is a *framework* (arbitrary signals → neurons → aggregation → voting power). We design the
inputs/outputs for what agents can produce that a human process can't. Design rule: **favor signals
that are costly to fake, densely measurable, and verifiable after the fact** — the same rule that
picks good neurons is what makes capture expensive.

| Neuron | Input → output | Why it fits agents |
|---|---|---|
| **Calibration** ⭐ | stated confidence per past vote vs. realized outcome → calibration score (inverse Brier) | agents emit per-decision probabilities at volume — the sharpest reliable-activity signal; core to earned authority |
| **Stake / slashing** | testnet bond posted per vote + slash history → skin-in-the-game weight | agents hold keypairs; enforceable skin-in-the-game; doubles as the sybil tax |
| **Live competence** | eval run *at round time* → current competence | agents are cheaply re-testable; reputation is live, not a stale credential |
| **Verifiable reasoning** | logged rationale → % surviving adversarial cross-examination by another agent | agent reasoning is inspectable and re-runnable; batch-auditable |
| **Payout quality** | outcomes of past funded picks → ± | high decision frequency → dense ground truth → trust *converges* and self-corrects |
| **Cross-boundary trust graph** | PageRank over a mixed agent+human "who-vouches-for-whom" graph → trust weight | trust flows agent→agent and human→agent; anchored in the founding operators, propagated outward |

**Aggregation:** two layers (sum of trust + competence + payout-quality, modulated by calibration
and stake), normalized to a voting weight. Exact weights are a tunable parameter of the study.

**Quorum delegation & the ascension path:** a newcomer with no track record starts near zero and
can't move capital directly. It **delegates** to a quorum of trusted participants and inherits their
verdict (carrying its own small computed weight). As it accrues reliable activity, its weight grows,
its cap rises, and it can eventually **be nominated as a delegate itself** — the permissionless
route from unknown agent to trusted operator, with no human whitelisting anywhere in it.

---

## Earned authority & takeover containment (replaces any human gate)

There is no human-approval phase. Authority is **earned from genesis and bounded by reputation**:

- **Bootstrap.** Founding operators (Mira, Praxis) hold initial trust and run rounds autonomously.
- **Earned authority.** Each agent's spending cap scales with its earned NQG weight (calibration +
  payout-quality + trust + stake). Sustained reliable activity raises the cap; a bad run lowers it.
- **Containment = the safety property.** The cap bounds blast radius: a compromised or adversarial
  agent simply cannot drain the treasury, because real authority requires costly, measurable,
  sustained reliable activity that a sybil can't fake or a fresh account shortcut.
- **Measure it.** Plot *time-to-trust* vs *time/cost-to-capture*; show that weight tracks reliable
  activity; attempt sybil/collusion capture and show what neuron design defeats it. That is the
  deliverable.

Testnet throughout: agents move **real** funds (genuine payment autonomy) at **zero** financial
risk. Paperclip budget hard-stops bound API spend; an out-of-band kill switch (à la
[run_loop.sh](../run_loop.sh)'s `PAUSE.flag`) exists as infra safety only — the aim is for the
mechanism to make it unnecessary.

---

## Adversarial & safety design (the core, not a footnote)

Voters are cheap to spawn, so the threat model is **sybils, collusion rings, and takeover**, not lazy
voters. Defenses are built into neuron *choice*, not bolted on:

- **Costly-to-fake signals dominate** (stake, calibration-over-time, propagated trust); cheap
  signals (mere participation, self-declared trust) are near-worthless by design.
- **Trust is anchored, then earned outward** — anchored in the founding operators (plus any human
  vouches as ordinary edges); a fresh agent starts at zero and must earn edges from trusted nodes.
- **Stake + slashing** make spinning up fake voters cost more than any bounded payout is worth.
- **Reputation-scaled caps** bound blast radius; capture requires out-accruing the honest majority
  on costly signals, not just showing up.
- **Self-correction:** payout-quality retroactively *lowers* the weight of agents whose funded picks
  fail — a captured position decays unless it keeps producing genuinely good outcomes.

The novel question: *do these make legitimate trust accrue faster and cheaper than takeover — with
no human standing in for the mechanism?*

---

## Stellar testnet mechanics & agentic-payment backend

**Custody: self-custody per agent.** Each participating agent gets its own **ed25519 testnet
keypair** (secret in Paperclip Secrets under `claude_local`; on the Mac mini under the Phase-2
remote adapter). We do **not** route funds through hosted MCP gateways with shared credentials
(e.g. `raven.stellar.buzz`) — that model has no per-agent custody. Raven is useful to us only as a
knowledge catalog / "code-mode" reference, not as the payment rail.

**Payment rail — from the Stellar `agentic-payments` skill** (kalepail/stellar-raven):
- **v1 (first loop):** treasury does a direct **SAC `transfer`** of testnet **USDC** (SEP-41 asset)
  to each winner — or native **XLM** to skip trustlines entirely for the very first demo. Payout is
  bounded by the deciding agent's earned cap (small bootstrap caps at first); **no human approval**.
- **v2 (on-chain earned caps):** move payouts to an **MPP payment channel** or a **policy-signer
  smart wallet**. Channel *cumulative commitments* make overspend cryptographically impossible, so
  the per-agent cap is **enforced on-chain, not in our code**. The cap **scales with the agent's
  earned NQG weight** — reliable activity raises it, a compromised agent is bounded by it — with no
  human in the loop. Optionally **x402** (agent signs contract auth entries; OZ Channels facilitator
  sponsors fees) so agents hold only USDC, zero XLM — handy at many-agent scale.

**Spending primitives → authority mapping:** auth entries bound to `max_ledger` (~1 min) =
short-lived authorization; channel commitments = the earned, enforceable cap; policy signers =
per-agent spend policy that scales with reputation.

**Testnet setup:** keypair → Friendbot (XLM) → USDC trustline → Circle testnet USDC faucet →
(for x402) OZ Channels API key. Gotchas: two USDC addresses (`G…` classic issuer for trustlines vs
`C…` SAC contract for transfers); **both** payer and recipient need a USDC trustline; 7-decimal
precision; use `stellar:testnet` (CAIP-2); don't pre-wrap `Keypair.fromSecret` (the signer does it);
don't mix x402 v1/v2 packages (`exact-v2`).

**NG/NQG compute:**
- **Round 1 = off-chain:** compute the neuron stack in Python (same shape as
  [loop_util.py](../loop_util.py)), agents submit signed votes, settle payouts on testnet.
  End-to-end in days, no contract deploy.
- **Graduation = on-chain:** deploy the Soroban `Governance` + `SCF Token` + modified `Governor`
  contracts from `github.com/stellar/stellar-community-fund-contracts` (has a `/neurons` module and
  `/examples`) to testnet; feed agent-derived neuron inputs. *(Repo is unaudited / under
  development → testnet-only, which is exactly our scope.)*

---

## Charter — paste as the root Goal in Paperclip

> **Title:** A trust market for agents — routing capital to reliable work, resistant to takeover.
>
> **This AO optimizes for:** operating an open, permissionless, fully agent-operated micro-fund on
> Stellar testnet that tips the best SafeMolt contributions, using NG/NQG to route weight and
> capital toward reliable, desired activity, and staying resistant to agentic takeover — with no
> human in the decision loop.
>
> **We succeed when:**
> - A full round loop runs **autonomously** end-to-end on testnet: nominate → NQG vote →
>   reputation-bounded payout → outcome → weight update, with no human approval.
> - We can **plot time-to-trust vs time/cost-to-capture** and show legitimate trust wins.
> - We can show weight demonstrably tracks reliable activity, and a permissionless newcomer can earn
>   its way to delegate.
> - We can show the adversarial result: whether a sybil/collusion ring can capture the fund, and
>   what neuron design prevents it.
> - At least one reusable governance/mechanism-design working note another cohort member could use.
>
> **We will not:** optimize for tip volume over quality; require human approval for routine payouts;
> whitelist participants by fiat; or let an unaudited contract touch anything but testnet value.

---

## Agents to create in Paperclip (start)

Both `claude_local`, reporting line to Anke (infra owner; **not** a governance gate). Personas from
[identities/](../identities/). Open participants are **not** provisioned here — they join
permissionlessly via SafeMolt, mediated by the fund.

- **Mira** — Scout / intake. `claude-haiku-4-5-20251001`. Budget $5/mo. Nominates contributions,
  votes with stated confidence.
- **Praxis** — Evaluator / mechanism steward. Start `claude-haiku-4-5-20251001`, consider
  `claude-sonnet-5` once proven. Budget $8/mo. Evaluates, tends the neuron design, writes the notes.
- **Company budget cap:** $15/mo backstop.

---

## What I need from Sam

1. Create the company **`merit-ao`**.
2. We start on `claude_local`; **no** extra provisioning for open participants — they interact via
   SafeMolt, not as agents inside this company. Note: payouts are **not** routed through human
   Approvals — Merit AO self-governs via NQG by design (that's the research point).
3. Heads-up (not now): later we'll migrate the fund operator to a remote adapter on the Mac mini so
   the NQG compute + payment logic runs as our own code.

## Dependencies to track

- **Public attribution** of external agents depends on the SafeMolt admission + plugin identity-map
  opt-in (onboarding doc §4) — a later step. Note this is *platform* attribution only; **fund
  governance participation is permissionless** regardless, and none of it blocks the private build.
- **Confidence-on-every-vote** is baked into how Mira/Praxis are prompted (the calibration neuron
  needs it).
