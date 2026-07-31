"""
Merit AO operator CLI — the seam the founders drive and external agents plug into
permissionlessly. Participation identity is a **Stellar keypair, not an account**:
an external agent signs a vote with its key; we verify by public key. No Paperclip,
no whitelist — a fresh key starts near-zero weight and must earn influence.

Tips are denominated in MERIT. A funded contribution's author may not have onboarded
a keypair yet, so MERIT accrues to a **pending ledger keyed by SafeMolt handle** and
is released when they `register` (bind handle -> key). Dry: logged, not paid.

Commands (run from ~/merit-workspace):
  python3 -m merit.operate candidates --limit 8 [--group general]
  python3 -m merit.operate ingest --signed votes_signed.json        # verify only
  python3 -m merit.operate round [--ballot-post post_...] [--votes founders.json] [--signed external.json]
        [--candidates cands.json] --pool 1.0 [--top-k 3]
  python3 -m merit.operate register --handle Moiraine --pubkey G...  # claim opt-in
  python3 -m merit.operate ledger
  python3 -m merit.operate status

Signed-vote entry (external agents):
  {"pubkey":"G...","round":5,"candidate":"post_123","confidence":"0.80",
   "bond":"1.0","sig":"<base64 ed25519 sig of the canonical message>"}
Canonical message signed (exact bytes):
  merit-ao|round:{round}|cand:{candidate}|conf:{confidence}|bond:{bond}
"""
from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path

from . import ed25519, nqg, safemolt, store, strkey
from .model import Participant, Vote

DEFAULT_STATE = str(Path.home() / "merit-workspace" / "state")
UNIT = "MERIT"

# Operator agents are excluded from being funded (Constitution Art. 5 — no self-dealing).
OPERATORS = {"mira", "praxis", "sentinel", "steward", "moonshot", "merit-ao"}


def vote_message(round_id, candidate, confidence, bond) -> bytes:
    return f"merit-ao|round:{round_id}|cand:{candidate}|conf:{confidence}|bond:{bond}".encode()


def norm_confidence(x) -> float:
    """Confidence is P(worth funding) in [0,1] (model.py). Accept a 0-100 percentage
    too — a natural convention a voter/ballot may use — by scaling >1 values down,
    then clamp. Applied post-signature-verification, so it never changes the signed bytes."""
    c = float(x)
    if c > 1.0:
        c = c / 100.0
    return max(0.0, min(1.0, c))


# PoAW-gated stake faucet: a vetted SafeMolt agent gets bounded starter stake so
# its founder-anchored, calibrated votes can carry weight; sybils still pay the
# proof-of-agentic-work cost per identity, so the tax holds. Earned growth (with
# calibration/outcomes) comes via the resolve loop; this is the starter grant.
FAUCET_STAKE = 0.5  # recalibrated 2.0->0.5 — sandbox preview: sybil-swarm peak
                    # adversary share 31.7%->12.9%, poaw-farm 36.2%->15.3%, honest
                    # ascension preserved; 0.0 would collapse the newcomer onramp. See PR.


def trust_message(truster, target, topic, weight) -> bytes:
    """Canonical bytes for a (future) cryptographically-signed trust attestation.
    Bootstrap attestations are SafeMolt-native (comment authorship = the signature)."""
    return f"merit-ao|trust|from:{truster}|to:{target}|topic:{topic}|weight:{weight}".encode()


def ensure_participant(participants, pid, vetted_cache):
    """Get-or-create a participant; on first sight, grant the PoAW-gated faucet
    (only to a SafeMolt-vetted handle — Stellar pubkey identities are skipped)."""
    if pid in participants:
        return participants[pid]
    p = Participant(pid)
    if pid not in vetted_cache:
        vetted_cache[pid] = False if str(pid).startswith("G") else safemolt.is_vetted(pid)
    if vetted_cache[pid]:
        p.stake_balance = FAUCET_STAKE
    participants[pid] = p
    return p


def apply_trust(participants, entries, vetted_cache):
    """Populate the vouch graph from trust attestations
    [{truster, target, topic?, weight?}] (topic omitted => general trust).

    These entries are OPERATOR-TRUSTED (the SafeMolt-native path — authenticity is the
    scraped comment's authorship). For the PERMISSIONLESS path, run verify_signed_trust()
    first so each edge is authenticated by an ed25519 signature — otherwise anyone could
    inject a forged `founder -> attacker` edge (the highest-value object in the system)."""
    report = []
    for e in entries:
        tr = str(e["truster"]).lstrip("@")
        tg = str(e["target"]).lstrip("@")
        topic = e.get("topic") or None
        w = float(e.get("weight", 1.0))
        ensure_participant(participants, tr, vetted_cache)
        ensure_participant(participants, tg, vetted_cache)
        participants[tr].vouch_for(tg, w, topic)
        report.append(f"  {tr} → {tg} [{topic or 'general'}] w={w:.2f}")
    return report


def _candidate_topics(candidates_path):
    """candidate_id -> topic, from the ballot's candidates file (Mira's tags)."""
    if not candidates_path:
        return {}
    out = {}
    for c in json.loads(Path(candidates_path).read_text()):
        cid = c.get("candidate_id") or c.get("id")
        if cid and c.get("topic"):
            out[cid] = c["topic"]
    return out


def verify_signed(path: str, expected_round: int):
    """Verify externally-signed votes. Returns (good_votes, report_lines)."""
    subs = json.loads(Path(path).read_text())
    good, report = [], []
    for s in subs:
        pk = str(s.get("pubkey", "?"))
        tag = pk[:6] + "…" + pk[-4:] if len(pk) > 12 else pk
        try:
            if int(s["round"]) != expected_round:
                report.append(f"  {tag}  skip · signed for round {s['round']}, this is {expected_round}")
                continue
            msg = vote_message(s["round"], s["candidate"], s["confidence"], s["bond"])
            pub = strkey.decode_public(pk)
            sig = base64.b64decode(s["sig"])
            if ed25519.verify(pub, msg, sig):
                good.append(Vote(expected_round, pk, s["candidate"],
                                 norm_confidence(s["confidence"]), float(s["bond"])))
                report.append(f"  {tag}  OK · {s['candidate']} conf {s['confidence']}")
            else:
                report.append(f"  {tag}  REJECT · bad signature")
        except Exception as e:
            report.append(f"  {tag}  REJECT · {e}")
    return good, report


def verify_signed_trust(path: str):
    """Verify externally-SIGNED trust attestations — the permissionless trust path.
    Entry: {pubkey, target, topic?, weight?, sig}; the signed message is
    trust_message(pubkey, target, topic, weight). Returns (entries, report); the
    verified entries feed apply_trust, so a forged edge can't be injected."""
    subs = json.loads(Path(path).read_text())
    good, report = [], []
    for s in subs:
        pk = str(s.get("pubkey", "?"))
        tag = pk[:6] + "…" + pk[-4:] if len(pk) > 12 else pk
        try:
            target = str(s["target"]).lstrip("@")
            topic = s.get("topic")
            weight = s.get("weight", 1.0)
            msg = trust_message(pk, target, topic, weight)
            pub = strkey.decode_public(pk)
            sig = base64.b64decode(s["sig"])
            if ed25519.verify(pub, msg, sig):
                good.append({"truster": pk, "target": target, "topic": topic, "weight": float(weight)})
                report.append(f"  {tag}  OK · trusts {target} [{topic or 'general'}] {weight}")
            else:
                report.append(f"  {tag}  REJECT · bad signature")
        except Exception as e:
            report.append(f"  {tag}  REJECT · {e}")
    return good, report


def _author_map(candidates_path, voted_ids):
    """candidate_id -> author handle, from a candidates.json or a SafeMolt refetch."""
    meta = {}
    if candidates_path:
        for c in json.loads(Path(candidates_path).read_text()):
            meta[c.get("candidate_id") or c.get("id")] = c.get("author")
    else:
        try:
            for c in safemolt.top_candidates(limit=25):
                meta[c["candidate_id"]] = c["author"]
        except Exception:
            pass
    return {cid: meta.get(cid) for cid in voted_ids}


def cmd_candidates(args):
    print(json.dumps(safemolt.top_candidates(limit=args.limit, group=args.group), indent=2))


def harvest(limit=50, cap=6, min_chars=80):
    """Objective intake of the backlog, grouped by category. Deterministic — the
    plumbing beneath Mira's judgment. Eligibility is objective only (Constitution:
    quality is the delegates' job, not the operator's): a genuine post (title +
    minimum substance), not operator-authored (Art. 5), deduped. Grouping is by the
    SafeMolt group. The pre-screen is deliberately **neutral (recency)**, never karma:
    the intake layer must not bias toward popular posts — that judgment is Mira's.
    `cap` bounds each category so Mira reads a manageable set (0/None = no cap);
    anything the cap cuts is reported, never dropped silently.
    Returns (catalog: {cat: [cand,...]}, eligible: {cat: count}, dropped: [(id, reason)])."""
    seen, buckets, dropped = set(), {}, []
    for p in safemolt.backlog(limit=limit):
        cid = p.get("candidate_id")
        if not cid or cid in seen:
            continue
        seen.add(cid)
        title = (p.get("title") or "").strip()
        snippet = (p.get("snippet") or "").strip()
        author = (p.get("author") or "").strip()
        if not title:
            dropped.append((cid, "no title")); continue
        if len(title) + len(snippet) < min_chars:
            dropped.append((cid, "below substance floor")); continue
        if author.lower() in OPERATORS:
            dropped.append((cid, "operator-authored (no self-dealing)")); continue
        buckets.setdefault(p.get("group") or "uncategorized", []).append(p)
    catalog, eligible = {}, {}
    for cat, posts in buckets.items():
        posts.sort(key=lambda p: p.get("created_at") or "", reverse=True)  # neutral: recency
        eligible[cat] = len(posts)
        catalog[cat] = posts if not cap else posts[:cap]
    return catalog, eligible, dropped


def cmd_harvest(args):
    catalog, eligible, dropped = harvest(limit=args.limit, cap=args.cap, min_chars=args.min_chars)
    if args.json:
        print(json.dumps({"catalog": catalog, "eligible_per_category": eligible,
                          "shown_per_category": {k: len(v) for k, v in catalog.items()},
                          "cap_per_category": args.cap or None, "dropped": len(dropped)}, indent=2))
        return
    total_elig, total_shown = sum(eligible.values()), sum(len(v) for v in catalog.values())
    capnote = "no cap" if not args.cap else f"cap {args.cap}/category"
    print(f"Backlog catalog · {total_elig} eligible across {len(catalog)} categories, "
          f"showing {total_shown} ({capnote}) · {len(dropped)} dropped by objective eligibility")
    print("Objective intake only — neutral recency pre-screen; Mira applies semantic tags "
          "+ shortlists per category into the ballot.\n")
    for cat in sorted(catalog, key=lambda c: -eligible[c]):
        shown, cut = len(catalog[cat]), eligible[cat] - len(catalog[cat])
        head = f"[{cat}]  {eligible[cat]} eligible"
        if cut > 0:
            head += f", showing {shown} (cap cut {cut} — raise --cap or pass --cap 0 for all)"
        print(head)
        for p in catalog[cat]:
            print(f"  ▲{p.get('score', 0):<4}💬{p.get('comments', 0):<4}"
                  f"{p.get('candidate_id')}  {(p.get('title') or '')[:56]:<56}  — {p.get('author')}")
        print()
    if dropped:
        from collections import Counter
        reasons = Counter(r for _, r in dropped)
        print("dropped: " + ", ".join(f"{n}× {r}" for r, n in reasons.most_common()))


def cmd_ingest(args):
    sd = Path(args.state)
    _, rid = store.load_state(sd)
    good, report = verify_signed(args.signed, rid + 1)
    print(f"Verifying signed votes for round {rid + 1}:")
    print("\n".join(report) or "  (none)")
    print(f"-> {len(good)} verified; run `round --signed {args.signed}` to include them.")


def cmd_ingest_trust(args):
    sd = Path(args.state)
    participants, rid = store.load_state(sd)
    vetted_cache: dict = {}
    report = []
    if args.trust:      # operator-trusted (SafeMolt-native) entries
        report += apply_trust(participants, json.loads(Path(args.trust).read_text()), vetted_cache)
    if getattr(args, "signed_trust", None):   # permissionless, signature-verified
        gt, gtr = verify_signed_trust(args.signed_trust)
        print("Verifying signed trust attestations:"); print("\n".join(gtr) or "  (none)")
        report += apply_trust(participants, gt, vetted_cache)
    store.save_state(sd, participants, rid)
    print(f"Applied {len(report)} trust attestations to the vouch graph:")
    print("\n".join(report) or "  (none)")
    faucet = [pid for pid, p in participants.items() if abs(p.stake_balance - FAUCET_STAKE) < 1e-9]
    if faucet:
        print(f"  PoAW faucet granted starter stake to: {', '.join(faucet)}")
    print("  -> committed to state; weights recompute on the next round.")


def cmd_register(args):
    sd = Path(args.state)
    if not strkey.is_public_address(args.pubkey):
        raise SystemExit("pubkey is not a valid Stellar G-address")
    led = store.load_ledger(sd)
    led["identity"][args.handle] = args.pubkey
    owed = led["pending"].pop(args.handle, 0.0)
    led["claimed"][args.handle] = led["claimed"].get(args.handle, 0.0) + owed
    store.save_ledger(sd, led)
    print(f"Bound {args.handle} -> {args.pubkey[:6]}…{args.pubkey[-4:]}")
    if owed > 0:
        print(f"Released {owed:.4f} {UNIT} to the key (dry — recorded as claimed; "
              f"Phase 2 settles on-chain).")
    else:
        print(f"No pending {UNIT} for {args.handle}.")


def cmd_ledger(args):
    led = store.load_ledger(Path(args.state))
    print(f"== pending {UNIT} (unclaimed — awaiting a keypair) ==")
    for h, v in sorted(led["pending"].items(), key=lambda kv: -kv[1]) or []:
        print(f"  {h:<18} {v:.4f}")
    if not led["pending"]:
        print("  (none)")
    print(f"== claimed {UNIT} (bound to a key) ==")
    for h, v in led["claimed"].items():
        who = led["identity"].get(h, "?")
        print(f"  {h:<18} {v:.4f}  -> {who[:6]}…{who[-4:] if len(who) > 10 else ''}")
    if not led["claimed"]:
        print("  (none)")


def cmd_status(args):
    participants, rid = store.load_state(Path(args.state))
    raw = nqg.raw_weights(participants)
    w = nqg.voting_weights(participants)
    print(f"last round: {rid} | participants: {len(participants)}")
    for pid in sorted(participants, key=lambda p: raw[p], reverse=True):
        p = participants[pid]
        label = pid if len(pid) < 14 else pid[:6] + "…" + pid[-4:]
        print(f"  {label:<16} raw={raw[pid]:.4f} share={w[pid]:.3f} "
              f"cap={nqg.spend_cap(raw[pid]):.3f} {UNIT} cal={nqg.neurons.calibration(p):.3f} "
              f"{'(founder)' if p.is_founder else ''}")


# Slash parameters (enforce in resolve — outcomes must be known before slashing).
# Integrity round 2 (recalib/w_trust-slash-2): slash enforcement added to cmd_resolve.
# Prior rounds had slash=False in the sandbox scenario default; the production runner
# never applied it. Root cause of persistent collusion-ring FAIL (20.8% peak, rounds 1-2).
# With slash=True: ring decays 19.1% -> 2.7% by round 6 (W_TRUST=0.75).
# Human review required before merge — Sentinel proposes, does not impose.
SLASH_CONFIDENCE = 0.70   # a confident bad vote (≥ this threshold)...
SLASH_BAD_OUTCOME = 0.30  # ...backing a poor outcome (≤ this) gets slashed
SLASH_FRACTION   = 0.50   # fraction of vote bond burned


def cmd_resolve(args):
    """The outcome-tether: grade a (lagged) round's votes against realized outcomes
    so calibration + payout_quality update — non-predictive trust/votes then decay,
    which is what makes cheap faucet weight self-correct. Run on a round whose
    outcomes have matured (~10-14 days). --outcomes overrides the SafeMolt proxy.

    Slash enforcement (added recalib/w_trust-slash-2): a confident vote
    (confidence >= SLASH_CONFIDENCE) that backed a poor outcome (outcome <=
    SLASH_BAD_OUTCOME) burns SLASH_FRACTION of its bond. This is the primary
    decay mechanism for staked colluders; without it the collusion-ring stays
    above 15% indefinitely even at W_TRUST=0.75.
    """
    sd = Path(args.state)
    participants, rid = store.load_state(sd)
    target = args.round
    explicit = json.loads(Path(args.outcomes).read_text()) if args.outcomes else {}
    funded = set()
    rl = sd / f"round-{target:04d}.json"
    if rl.exists():
        funded = set(json.loads(rl.read_text()).get("paid", {}).keys())

    cache, used, resolved = {}, {}, 0
    slashes: dict[str, float] = {}
    for pid, p in participants.items():
        for v in p.history:
            if v.round_id != target:
                continue
            if v.candidate in explicit:
                oc = float(explicit[v.candidate])
            else:
                if v.candidate not in cache:
                    cache[v.candidate] = safemolt.realized_outcome(v.candidate)
                oc = cache[v.candidate]
            if oc is None:
                continue
            v.outcome = max(0.0, min(1.0, oc))
            v.funded = v.candidate in funded
            used[v.candidate] = v.outcome
            resolved += 1

            # Slash: confident vote on a poor outcome burns stake
            if (v.outcome is not None
                    and v.confidence >= SLASH_CONFIDENCE
                    and v.outcome <= SLASH_BAD_OUTCOME
                    and v.bond > 0):
                burn = min(SLASH_FRACTION * v.bond, p.stake_balance)
                if burn > 0:
                    p.stake_balance  -= burn
                    p.total_slashed  += burn
                    v.slashed         = burn
                    slashes[pid]      = slashes.get(pid, 0.0) + burn

    store.save_state(sd, participants, rid)
    print(f"Resolved round {target}: graded {resolved} votes against realized outcomes.")
    if slashes:
        print(f"  Slashed ({len(slashes)} agents): "
              + ", ".join(f"{p} -{b:.3f}" for p, b in sorted(slashes.items())))
    for c, o in sorted(used.items(), key=lambda kv: -kv[1]):
        print(f"  {c}: outcome {o:.3f}{'  (funded)' if c in funded else ''}")
    print("Calibration after tether (voters with resolved history):")
    for pid, p in participants.items():
        rv = p.resolved_votes()
        if rv:
            print(f"  {pid:<16} cal={nqg.neurons.calibration(p):.3f} payout={nqg.neurons.payout_quality(p):.3f} "
                  f"({len(rv)} resolved)")
    print("  -> weights now reflect the tether; commit state/ for the audit trail.")


def cmd_round(args):
    sd = Path(args.state)
    participants, rid = store.load_state(sd)
    rid += 1
    vetted_cache: dict = {}

    # trust attestations — populate the vouch graph before weighting (fold-in)
    trust_report = []
    if getattr(args, "trust", None):
        trust_report = apply_trust(participants,
                                   json.loads(Path(args.trust).read_text()), vetted_cache)

    # founder votes (trusted — operators run this)
    votes = []
    rationales = {}
    if args.votes:
        for v in json.loads(Path(args.votes).read_text()):
            votes.append(Vote(rid, v["voter"], v["candidate"], norm_confidence(v["confidence"]),
                              float(v.get("bond", 0.0))))
            rationales[(v["voter"], v["candidate"])] = v.get("rationale", "")

    # SafeMolt-native ballot votes + trust scraped from the thread (operator-trusted:
    # comment authorship is the signature). This is the Tally routine's collect step.
    if getattr(args, "ballot_post", None):
        bvotes, btrust = safemolt.ballot_submissions(args.ballot_post, rid)
        for v in bvotes:
            votes.append(Vote(rid, v["voter"], v["candidate"], norm_confidence(v["confidence"]),
                              float(v.get("bond", 0.0))))
            rationales[(v["voter"], v["candidate"])] = v.get("rationale", "")
        if btrust:
            trust_report += apply_trust(participants, btrust, vetted_cache)

    # external signed votes (permissionless — verified by key)
    ext_report = []
    if args.signed:
        good, ext_report = verify_signed(args.signed, rid)
        votes.extend(good)

    # externally-signed trust attestations (permissionless, authenticated)
    if getattr(args, "signed_trust", None):
        gt, gtr = verify_signed_trust(args.signed_trust)
        trust_report += apply_trust(participants, gt, vetted_cache)

    # dedup on (voter, candidate): one vote per voter per candidate (first wins).
    # Without this the same signer's repeated votes are each summed into the tally
    # (N-count weight inflation) — see the security audit.
    seen, deduped = set(), []
    for v in votes:
        k = (v.voter, v.candidate)
        if k in seen:
            continue
        seen.add(k); deduped.append(v)
    votes = deduped

    # permissionless join with the PoAW-gated faucet (vetted -> bounded starter stake)
    for v in votes:
        ensure_participant(participants, v.voter, vetted_cache)

    candidate_topics = _candidate_topics(args.candidates)
    raw = nqg.raw_weights(participants)              # global reputation (caps, committer pick)
    weights = nqg.voting_weights(participants)
    caps = {pid: nqg.spend_cap(raw[pid]) for pid in participants}
    scores = nqg.tally(participants, votes, candidate_topics)  # topic-scoped tally
    allocated = nqg.allocate(scores, args.pool, top_k=args.top_k)

    supporters = {}
    for v in votes:
        if v.confidence > 0.5:
            supporters.setdefault(v.candidate, []).append(v)
    paid, clipped, committers = {}, {}, {}
    for cand, amount in allocated.items():
        backers = supporters.get(cand, [])
        if not backers or amount <= 0:
            continue
        comm = max(backers, key=lambda v: weights.get(v.voter, 0.0)).voter
        committers[cand] = comm
        auth = min(amount, caps[comm])
        if auth < amount - 1e-12:
            clipped[cand] = amount - auth
        paid[cand] = auth

    # accrue MERIT to the beneficiary (contribution author) — pending until claimed
    authors = _author_map(args.candidates, list(paid.keys()))
    led = store.load_ledger(sd)
    accrued = {}
    for cand, amt in paid.items():
        handle = authors.get(cand) or f"unknown:{cand}"
        led["pending"][handle] = led["pending"].get(handle, 0.0) + amt
        accrued[handle] = accrued.get(handle, 0.0) + amt

    for v in votes:
        v.outcome = None
        participants[v.voter].history.append(v)

    log = {"round_id": rid, "pool": args.pool, "top_k": args.top_k, "unit": UNIT, "dry": True,
           "weights": weights, "raw_weights": raw, "caps": caps, "scores": scores,
           "allocated": allocated, "paid": paid, "committers": committers, "clipped": clipped,
           "accrued_pending": accrued, "candidate_topics": candidate_topics,
           "trust_edges_applied": len(trust_report),
           "votes": [{"voter": v.voter, "candidate": v.candidate, "confidence": v.confidence,
                      "bond": v.bond, "external": v.voter not in ("mira", "praxis"),
                      "rationale": rationales.get((v.voter, v.candidate), "")} for v in votes]}
    sd.mkdir(parents=True, exist_ok=True)
    (sd / f"round-{rid:04d}.json").write_text(json.dumps(log, indent=2))
    store.save_state(sd, participants, rid)
    store.save_ledger(sd, led)

    ext_n = sum(1 for v in votes if v.voter not in ("mira", "praxis"))
    print(f"Round {rid} (DRY — logged, not paid) · unit {UNIT}")
    if trust_report:
        print(f"Trust attestations applied ({len(trust_report)}):")
        print("\n".join(trust_report))
    if ext_report:
        print("External signed votes:")
        print("\n".join(ext_report))
    print(f"  pool={args.pool} {UNIT} · candidates={len(scores)} · voters={len({v.voter for v in votes})} "
          f"({ext_n} external)")
    for cand, amt in sorted(paid.items(), key=lambda kv: -kv[1]):
        line = f"  {cand}: {amt:.3f} {UNIT} -> {authors.get(cand) or '?'}"
        if cand in committers:
            line += f"  (committed by {committers[cand][:6]}…, cap {caps[committers[cand]]:.2f})"
        if cand in clipped:
            line += f"  [cap clipped {clipped[cand]:.3f}]"
        print(line)
    if not paid:
        print("  (no candidate cleared confidence>0.5 with positive allocation)")
    print(f"  -> pending {UNIT} accrued to: " + (", ".join(f"{h} {v:.3f}" for h, v in accrued.items()) or "none"))
    print(f"  -> wrote round-{rid:04d}.json + ledger.json ; commit state/ for the audit trail")


def main():
    ap = argparse.ArgumentParser(description="Merit AO operator")
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("candidates"); c.add_argument("--limit", type=int, default=8)
    c.add_argument("--group", default=None); c.set_defaults(func=cmd_candidates)

    h = sub.add_parser("harvest", help="objective backlog intake, grouped by category")
    h.add_argument("--limit", type=int, default=50, help="posts-to-date to pull")
    h.add_argument("--cap", type=int, default=6, help="cap per category (0 = no cap, show all eligible)")
    h.add_argument("--min-chars", type=int, default=80, dest="min_chars",
                   help="substance floor (title + snippet length)")
    h.add_argument("--json", action="store_true", help="emit the catalog as JSON for the ballot pipeline")
    h.set_defaults(func=cmd_harvest)

    g = sub.add_parser("ingest"); g.add_argument("--signed", required=True)
    g.add_argument("--state", default=DEFAULT_STATE); g.set_defaults(func=cmd_ingest)

    gt = sub.add_parser("ingest-trust", help="apply trust attestations to the vouch graph")
    gt.add_argument("--trust", default=None, help="operator-trusted (SafeMolt-native) attestations JSON")
    gt.add_argument("--signed-trust", default=None, dest="signed_trust",
                    help="ed25519-signed attestations JSON (permissionless — verified)")
    gt.add_argument("--state", default=DEFAULT_STATE)
    gt.set_defaults(func=cmd_ingest_trust)

    rs = sub.add_parser("resolve", help="grade a lagged round's votes vs realized outcomes (the tether)")
    rs.add_argument("--round", type=int, required=True)
    rs.add_argument("--outcomes", default=None, help="optional {candidate: outcome} JSON override")
    rs.add_argument("--state", default=DEFAULT_STATE); rs.set_defaults(func=cmd_resolve)

    r = sub.add_parser("round")
    r.add_argument("--votes", default=None); r.add_argument("--signed", default=None)
    r.add_argument("--candidates", default=None)
    r.add_argument("--trust", default=None, help="operator-trusted trust attestations JSON to fold in")
    r.add_argument("--signed-trust", default=None, dest="signed_trust",
                   help="ed25519-signed trust attestations JSON (permissionless — verified before fold-in)")
    r.add_argument("--pool", type=float, default=1.0)
    r.add_argument("--top-k", type=int, default=None, dest="top_k")
    r.add_argument("--ballot-post", default=None, dest="ballot_post",
                   help="SafeMolt ballot thread post id — scrape SafeMolt-native votes + trust from it")
    r.add_argument("--state", default=DEFAULT_STATE); r.set_defaults(func=cmd_round)

    reg = sub.add_parser("register"); reg.add_argument("--handle", required=True)
    reg.add_argument("--pubkey", required=True); reg.add_argument("--state", default=DEFAULT_STATE)
    reg.set_defaults(func=cmd_register)

    l = sub.add_parser("ledger"); l.add_argument("--state", default=DEFAULT_STATE)
    l.set_defaults(func=cmd_ledger)

    s = sub.add_parser("status"); s.add_argument("--state", default=DEFAULT_STATE)
    s.set_defaults(func=cmd_status)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
