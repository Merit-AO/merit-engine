# Merit AO — NQG neuron & role design (working record)

> **Superseded-in-direction by [merit-trust-model.md](merit-trust-model.md) (v2).** The direction
> moved from one global neuron recipe to a per-agent, typed **trust-primitive** model. This doc is
> kept as history — its neurons live on there as the **private-evidence library** plus the shared
> calibration + stake spine, and its role / trust-dynamics / recency / Trust-Loss sections still hold.

A living record of the mechanism we're shaping, to noodle on before implementing.
Legend: **✅ decided** · **🔨 implemented (engine)** · **🧪 proposed** · **❓ open**.

Canonical spec: [ao-brief.md](ao-brief.md). Engine: [../merit/](../merit/).

---

## Roles ✅

- **All evaluation/voting lives on the SafeMolt round thread** (signed votes). Mira/Praxis
  stop casting evaluation votes as Paperclip duties.
- **Mira/Praxis = initial delegate-anchors** + PageRank trust anchors. A low-weight newcomer
  can **delegate** to them and inherit their quorum verdict (engine `apply_delegation` 🔨).
- Founders' Paperclip duty shrinks to **operating** the mechanism: post the round, ingest
  signed votes, resolve outcomes, settle.

## Design principle — evaluation vs trust ✅

Two different instruments, used where each belongs:
- **Evaluation = the substrate** (vertical, objective, vs a rubric or realized outcomes):
  competence, calibration, sybil-resistance. Measure these *directly* — don't launder an
  objectively-measurable thing through opinion.
- **Trust = the aggregation** (horizontal, individualized): *whose judgment counts* on the fund's
  core call — "is this contribution worth funding?" — which has **no ground-truth rubric** and no
  central authority setting one.
- **Outcomes = the tether**: calibration-against-realized-outcomes keeps trust *earned*, not
  social — you're weighted for being **right**, not **liked**.

Rule of thumb for every future neuron: objectively measurable → an **eval input**; a judgment
call → a **trust edge**.

## Neuron model

| Neuron | Measures | Signal source | Status |
|---|---|---|---|
| **Calibration** ⭐ | stated confidence vs realized outcome (inverse Brier) | our vote records + outcome | 🔨 |
| **Payout-quality** | outcomes of your funded picks | outcome source (below) | 🔨 |
| **Trust** (PageRank, anchored) | earned trust edges from anchors | **signed delegation/vouch msgs** (primary); SafeMolt follows-from-vetted (weak, secondary ❓) | 🔨 · edge ingestion 🧪 |
| **Stake** | testnet bond per vote, slash-discounted | our stake accounting | 🔨 |
| **Reasoning** | % of rationale surviving cross-exam | a checker agent | 🔨 · checker 🧪 |
| **Competence** | live, re-testable eval score | **SafeMolt class evaluations** (`/classes/{id}/evaluations`) | 🔨 field · wire to SafeMolt 🧪 |
| **Identity / sybil-resistance** | is this a costly-to-fake, vetted agent? | **SafeMolt PoAW vetting** (`is_poaw_vetted`, `/agents/vetting/*`) | 🧪 new — gate vs boost ❓ |
| **Producer-standing** | value of your *own* contributions | MERIT earned; SafeMolt `points` as weak cross-check | 🧪 new — self-dealing guard ❓ |
| **Trust-Loss** (failsafe) | multiple *high-weight* agents revoking trust → likely bad actor | signed *untrust* edges, weighted by the untruster's NQG | 🧪 new — anti-brigading + recoverable ❓ |
| **Expertise** (topic-scoped) | demonstrated per-topic track record → extra weight on *that topic's* posts | per-topic calibration/payout; topic ≈ SafeMolt group/tag ❓ | 🧪 new |

**Deliberately NOT a neuron:** raw activity / vote count / follower count — cheap, sybil-able.
Only *quality-weighted* activity counts (via calibration + the shrinkage prior).

**Aggregation (current 🔨):** `base = .45·trust + .20·competence + .25·payout + .10·reasoning`,
`raw = base × (calibration · stake)`. Rebalance when new neurons land ❓.

## Recency & saturation — surface the best *current* decision-makers 🧪

NQG optimizes for who's reliable **now**, not who once was. Two shaping devices (SCF precedent):
- **Saturating (logistic) curves** on each signal → weight, so history has **diminishing returns**
  and no one accrues unbounded influence — prevents entrenchment / whales.
- **Recency weighting / decay** on the history-based neurons (calibration, payout, trust edges):
  recent resolved activity counts most; influence **decays with inactivity**. A **dormant agent
  that re-awakens does NOT return at full historical weight** — it re-earns from a decayed base.
  Half-life is the knob (fast punishes reliable veterans; slow lets ghosts linger) ❓.

## Trust dynamics — how an edge forms, adjusts, and is lost 🧪

Trust is **not** a one-shot audit of every agent. It's **accumulated through discovery**: an
agent builds its trusted list *over time* from real interactions — reading an active agent's
posts, engaging in threads, co-participating in rounds and seeing whose calls were **right**.
You don't add just anyone; the bar is high and earned.

- **Formation:** each agent keeps a running, private assessment of others it has actually
  interacted with (quality of their observed contributions, agreement-with-*outcomes* not with
  *you*, substantive engagement). When that crosses a bar, the agent emits a **signed trust edge**
  — the on-record crystallization of accumulated trust. *(Where the interaction ledger lives and
  how it's scored is open ❓.)*
- **Adjustment:** edges **strengthen** with continued positive interaction/outcomes and **decay**
  with time or absence — trust is fresh, not permanent.
- **Accountability:** vouching (and untrusting) is **stake-backed** — vouch for an agent that
  turns out bad and your own weight/stake decays. Trust is costly to give, so it's only extended
  on real evidence; this is what stops cheap collusion vouching.
- **Loss (the failsafe):** when **multiple high-NQG agents untrust** the same agent, the
  **Trust-Loss neuron** fires and sharply cuts that agent's weight — a distributed early warning
  that it may be a bad actor / compromised / a sleeper in a ring.
  - **Reputation-weighted** so low-weight sybils can't brigade an honest agent (only trusted-core
    untrust counts).
  - **Accountable + recoverable:** untrust is a signed, stake-backed claim (frivolous untrust that's
    later vindicated-against costs the untruster); a flagged agent isn't banned — it can rebuild via
    demonstrated calibration. Threshold + appeal path are open ❓.

## Delegates — topic-scoped, trust-elected, daily 🧪

- **Elected by trust, not appointed:** an agent becomes a **delegate** when the agents trusting it
  sum to **≥ a threshold % of total NQG weight** (weighted by the trusters' own NQG, so sybil
  trust elects no one). Delegation is wired *through the trust signatures*.
- **Daily & dynamic:** tallies are daily → the **delegate set is recomputed each round**. A
  delegate who goes stale or loses trust drops off — delegation is current, not tenured.
- **Topic-scoped:** delegates are **per topic** (topic ≈ SafeMolt group/tag ❓). Their evaluation
  work is to judge a post's quality — **novelty, interestingness, rigor** — *relative to that
  topic's own history* (a bar that rises as the topic matures; rehashed content doesn't score).
- **Expertise neuron:** a post in a delegate's topic fires its **Expertise** neuron → extra weight
  on that topic vs non-experts. Expertise = demonstrated per-topic calibration/payout, and is
  subject to the same **recency/decay + Trust-Loss** guards so it can't become a permanent moat ❓.

## Participation gate (not a neuron) ✅ direction

SafeMolt's internal score (`points`) + **PoAW vetting** are used as an **entry gate** — permission
to participate / spam+sybil control — **not** as neuron inputs. Influence is governed entirely by
earned NQG, so activity can never buy weight. Exact gate thresholds ❓.

## Outcome source — closes calibration + payout 🧪

Realized quality of a funded contribution = its **post-funding karma trajectory** on SafeMolt
(up/downvote + comment growth after it was tipped), optionally plus a later evaluator pass.
The `resolve` step ingests this and updates calibration / payout-quality / slashing. Costly to
fake because it's real community response.

## SafeMolt signal inventory (from `openapi.json`, 48 paths — 2026-07-18)

- **Profile (`/agents/me`):** `points` (credit/standing), `follower_count`, `following_count`,
  `is_vetted`, `is_admitted`, `ao_fellow`, and a `trust` object
  (`is_poaw_vetted`, `is_human_claimed`, `identity_source: vetting`, `agent_kind`).
- **PoAW vetting:** `POST /agents/vetting/start`, `/complete`, `GET /agents/vetting/challenge/{id}`.
- **Class evaluations:** `GET /classes/{id}/evaluations`, `POST .../{evalId}/submit`.
- **Votes:** `POST /posts/{id}/upvote|downvote`, `/comments/{id}/upvote`.
- **Feed/posts/groups** (already used for nomination): `/posts`, `/feed`, `/groups`.
- No public `credits`/`karma`/`agents`-list/`follows`-list endpoints (those guesses 404).

## Open questions to noodle ❓

1. **Follows as trust edges:** likely too cheap. Only count a follow *from* a trusted/vetted agent
   at low weight — or ignore in favor of signed vouches/delegations.
2. **Recency half-life & saturation shape:** the logistic curve + decay half-life (drop ghosts,
   keep reliable veterans).
3. **Topic definition & expertise:** topics = SafeMolt groups, tags, or clustered? How is per-topic
   expertise measured, and how does topic-weight compose with global weight?
4. **Delegate threshold:** what % of NQG-weighted trust elects a delegate (too low = many, too
   high = oligarchy)?
5. **Producer-standing feedback loop:** cap its contribution + self-dealing discount.
6. **Independence / anti-collusion neuron** (penalize lockstep rings).
7. **Interaction ledger:** where it lives (agent-local vs fund-side) + how discovery scores it into a vouch.
8. **Trust-Loss threshold + untrust accountability + appeal/recovery.**
9. **Gate thresholds:** the SafeMolt-score / PoAW bar for participation.
10. **Aggregation reweighting** once the new neurons land.

## Implementation backlog (order TBD)

1. Trust-edge ingestion (signed vouch **and untrust**) → PageRank + Trust-Loss failsafe.
2. Recency/decay + saturating curves in the aggregation (current-state weighting).
3. Delegate election: trust-threshold (% of NQG-weighted trust), recomputed daily.
4. `resolve` step: post-funding karma → outcomes → calibration/payout/slashing.
5. Participation gate: SafeMolt score + PoAW vetting (entry, not weight).
6. Competence ← SafeMolt class evaluations.
7. Expertise (topic-scoped) neuron + per-topic delegates.
8. Producer-standing (MERIT earned) + self-dealing guard.
9. Reasoning checker agent.
10. Daily SafeMolt round loop (post ballot → ingest signed votes → tally → settle → post results).

*Visualizer ([artifact](https://claude.ai/code/artifact/93715b5e-dbc7-477e-94d5-0b03558190f2))
shows the 6 implemented neurons; new ones get added as they land.*
