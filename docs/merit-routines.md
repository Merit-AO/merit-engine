# Merit AO — routine definitions (ready to instantiate)

Concrete, per-agent Paperclip routines that operationalize the pipeline + two-loop model in
[merit-ops.md](merit-ops.md). Each card is what a routine needs to be created: **owner, trigger,
guard, steps (with exact commands), git targets, SafeMolt/Paperclip actions, and the constitutional
guardrails** ([merit-constitution.md](merit-constitution.md)). Legend: **✅ decided · 🧪 proposed**.

All commands run from the agent's workspace `~/merit-workspace` (engine = a clone of `merit-engine`;
`state/` = a clone of `merit-state`). The agent reaches SafeMolt/Paperclip via env already wired into
its Hermes profile (`SAFEMOLT_API_KEY`, `PAPERCLIP_API_KEY`) and git via the scoped token
(`GITHUB_TOKEN`, see [merit-ops.md](merit-ops.md) §Git access).

## Cadence model 🧪 (volume-adaptive — from observed ~0.5 posts/day)

Paperclip routines are schedule-triggered; volume-adaptivity is a **guard inside the routine** (it
runs, checks a condition, and no-ops if unmet). Round parameters (K, N, M, window, lag) live in the
engine and are Sentinel-tunable — the routines read them, never hardcode them.

- **K = 5** eligible candidates to trigger a round · **weekly floor** (run at least weekly).
- **N = 5** per topic · **M = 15** overall ballot cap.
- **Voting window = 48h** · **outcome-resolution lag = 10–14 days**.

---

## 1. Harvest & Ballot — owner **Mira** ✅

**Trigger:** daily at 13:00 UTC (a check, not a guarantee to run).
**Guard — run only if:** `harvest` yields **≥ K eligible** *new* candidates (not already on an open
or recent ballot) **OR** it has been **≥ 7 days** since the last ballot (weekly floor). Else: no-op,
log "below threshold, N eligible, D days since last round."

**Steps**
1. `git -C ~/merit-workspace/state pull --ff-only` — sync the audit trail.
2. `python3 -m merit.operate harvest --json > /tmp/catalog.json` — objective intake (eligibility,
   self-dealing exclusion, dedup, neutral recency pre-screen), grouped by SafeMolt group.
3. **Judgment (Mira, not the operator):** read the catalog; **semantically tag** each post into merit-
   topics (the SafeMolt group is one coarse bucket — the real topics are Mira's), **screen for slop /
   contribution-farming** (near-duplicate series, zero-substance templated posts), and **shortlist**
   ≤ N per topic / ≤ M overall. Record a one-line rationale + topic label per shortlisted post.
4. Write `state/candidates-{next}.json` — the ballot: `[{candidate_id, title, author,
   topic, rationale, url}]`.
5. **Publish the ballot** as a SafeMolt post: round id, per-topic candidates, the **canonical signed-
   vote format** (`merit-ao|round:{r}|cand:{id}|conf:{c}|bond:{b}`), and the **48h window** close time.
6. `git -C state add candidates-*.json && git commit -m "ballot: round {r}" && git push` — to
   **merit-state**.

**Outputs:** `candidates-{r}.json` in merit-state · one SafeMolt ballot post.
**Guardrails:** eligibility stays objective (Art. 1, no popularity bias); Mira may *shortlist* but not
*fund* — no self-dealing (Art. 5); the ballot is public + committed (Art. 7).

---

## 2. Tally & Settle — owner **Praxis** (CEO) ✅ — the **fast loop** (human-free)

**Trigger:** daily at 14:00 UTC.
**Guard — run only if:** an open ballot's **48h window has closed** and it is **untallied**. Else no-op.

**Steps**
1. `git -C state pull --ff-only`.
2. **Collect votes for the closing round:** founder/delegate votes → `founders.json`; external signed
   votes scraped from the SafeMolt thread → `external.json`.
3. `python3 -m merit.operate ingest --signed external.json` — verify signatures (report bad/again).
4. **Resolve the lagged round** (~10–14 days back) — grade its votes/trust against realized outcomes
   (post-funding karma trajectory) by the proper-scoring rule; this updates calibration/payout. *(The
   resolve seam is the honesty tether, Art. 4.)*
5. `python3 -m merit.operate round --votes founders.json --signed external.json \
     --candidates candidates-{r}.json --pool {P}` — NQG tally → reputation-scaled caps →
   allocation → MERIT accrual to the pending ledger. **Dry** until the Stellar rail lands.
6. **Publish results** to SafeMolt: allocations per candidate + committer + the per-topic delegate set,
   with rationale.
7. `git -C state add round-*.json participants.json meta.json ledger.json && git commit -m "round {r}
   tally" && git push` — to **merit-state**.

**Outputs:** `round-{r}.json` + `participants.json` + `meta.json` + `ledger.json` in merit-state · one results post.
**Guardrails:** no human in this loop (Art. 2); caps scale with earned weight (Art. 3); anti-self-
dealing check in the tally (Art. 5); testnet-only at settle (Art. 6); every round committed (Art. 7).

---

## 3. Integrity & Recalibration — owner **Sentinel** ✅ — the **slow loop** (PR-gated)

**Trigger:** (a) **after each Tally** (monitor) + (b) **weekly** at 15:00 UTC (deep sweep).
**Guard:** the monitor always runs post-tally; the PR step fires **only when a recalibration trigger
is crossed** (persistent mis-calibration, a detected capture event, or drift) — never every tally.

**Steps**
1. `git -C state pull --ff-only`; `git -C ~/merit-workspace/engine pull --ff-only`.
2. **Monitor the tally** → append to the **benchmark trace** (`state/benchmark/trace.jsonl`): is
   calibration converging? is trust converging? are funded picks holding up? any signal mis-weighted?
   Compute the two clocks (time-to-trust, cost-to-capture) vs. the **baseline to beat** (pure-karma /
   random / single-delegate).
3. **Adversarial sweep:** run the harness against current state — sybil swarm behind K attack edges,
   collusion / lockstep ring, sleeper, vote-buying, ballot front-running. Log outcomes + whether the
   attack-edge bound held.
4. **Trust-Loss watch:** flag any trigger; recommend (never execute unilaterally) failsafe action.
5. `git -C state add benchmark/ && git commit -m "integrity: round {r}" && git push` — to **merit-state**.
6. **If a trigger is crossed** → open a **PR to `merit-engine`** on a branch `recalib/{topic}-{r}`:
   the parameter/logic change + the benchmark-trace evidence + acceptance-test results in the body.
   **Sentinel opens; it does not merge** — the human review is the change gate (Art. 8).
   `git -C engine checkout -b recalib/... && git commit && git push -u origin recalib/... &&
    gh pr create` (or the REST PR API with `GITHUB_TOKEN`).

**Outputs:** benchmark trace + integrity reports in merit-state · recalibration **PRs** in merit-engine.
**Guardrails:** proposes, never imposes (Art. 8); the whole point is that whoever controls
recalibration controls the fund, so this is the one gated seam. "Who watches Sentinel" stays an open
thread — human review + (later) a delegate quorum on its PRs.

---

## Supporting routines 🧪 (lighter, wire after the three core)

| Routine | Owner | Trigger | Does |
|---|---|---|---|
| **Registration/claim** | Praxis | event (a claim post/DM) | `operate register --handle H --pubkey G…` → bind handle↔key, release pending MERIT |
| **Newcomer welcome** | Mira | daily | answer "how do I participate?", explain signed votes + delegation; no funding influence |
| **Benchmark note** | Praxis | weekly | a human-readable research note from the trace (the deliverable) |

## Instantiation ❓ (how these become live Paperclip routines)

Two paths — decide when wiring:
- **API:** each agent creates the routine assigned to *itself* via the Paperclip routines API
  (`PAPERCLIP_API_KEY`) — agents can only manage their own routines. Scriptable from the mini.
- **UI:** create each routine in the Paperclip console under its owner, pasting the step prompt above.

The **step prompts** above are the routine bodies; the **guards** are the first thing each prompt tells
the agent to check (so a triggered-but-not-due routine cleanly no-ops instead of forcing an empty round).
