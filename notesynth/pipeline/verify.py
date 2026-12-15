"""
Cite-then-verify (spec section 4, claim attribution).

Every claim the LLM writes is checked against the statements it cited:
  claim        - the cited statements really do support it
  topic        - the citation was wrong, but SOMETHING in the week supports it
                 (the IR's per-topic fallback; recorded, never hidden)
  unsupported  - nothing any student wrote supports it -> withheld from display

Change after Experiment 1 (15 Oct 2026): student notes lean on the line before
("ReLU fixes THIS a lot..."). Checked alone, such a line supports nothing, so
true claims were withheld. Each statement is now checked together with the
previous line of the same student's note ("context").

score_claims() returns the raw entailment scores so the threshold can be tuned
on a development split; decide() applies a threshold.
"""
from .nli import probs

# 15 Nov: the fallback compares every sentence with EVERY statement of the week (sentences x statements NLI runs).
# The evaluation weeks are about 24 x 90 = 2,200 runs; a big week (many students, a photographed page of maths)
# can be 10,000+, which took over half an hour on the 2-core server and held up every class's notes. Above
# MAX_ALL_PAIRS, each sentence is compared only with its SHORTLIST most similar statements (by the embedding
# model, which is cheap) plus the ones it cites. Below it, nothing changes - the evaluated behaviour.
MAX_ALL_PAIRS = 3000
SHORTLIST = 12


def _premise(i, units, context):
    pre = (context or {}).get(i)
    return f"{pre} {units[i]}" if pre else units[i]


def _shortlists(claims, units, sim_fn):
    """For each claim, the ids of its SHORTLIST most similar statements, plus the statements it cites."""
    ids = list(units)
    texts = [cl["text"] for cl in claims] + [units[u] for u in ids]
    S = sim_fn(texts)
    out = []
    for k, cl in enumerate(claims):
        row = S[k][len(claims):]
        top = sorted(range(len(ids)), key=lambda j: -row[j])[:SHORTLIST]
        keep = {ids[j] for j in top} | {c for c in cl["cites"] if c in units}
        out.append([u for u in ids if u in keep])
    return out


def score_claims(claims, units, context=None, sim_fn=None):
    """For each claim: entailment from its cited statements, and the best single
    statement in the whole week (for the fallback). Very big weeks: the best among its shortlist."""
    cited_pairs = [(" ".join(_premise(c, units, context) for c in cl["cites"] if c in units) or "", cl["text"])
                   for cl in claims]
    cited = probs(cited_pairs)
    ids = list(units)
    if sim_fn is not None and len(claims) * len(ids) > MAX_ALL_PAIRS:
        lists = _shortlists(claims, units, sim_fn)
    else:
        lists = [ids] * len(claims)
    all_pairs = [(_premise(u, units, context), cl["text"]) for cl, lst in zip(claims, lists) for u in lst]
    every = probs(all_pairs) if all_pairs else []
    out, at = [], 0
    for k, cl in enumerate(claims):
        lst = lists[k]
        row = every[at:at + len(lst)]
        at += len(lst)
        best = max(range(len(lst)), key=lambda j: row[j].get("entailment", 0.0)) if lst else None
        out.append({"cited": cited[k].get("entailment", 0.0) if cl["cites"] else 0.0,
                    "best": row[best].get("entailment", 0.0) if lst else 0.0,
                    "best_id": lst[best] if lst else None})
    return out


def decide(claims, scores, threshold):
    res = []
    for cl, s in zip(claims, scores):
        if cl["cites"] and s["cited"] >= threshold:
            res.append({**cl, "level": "claim", "score": s["cited"]})
        elif s["best"] >= threshold:
            res.append({**cl, "cites": [s["best_id"]], "level": "topic", "score": s["best"]})
        else:
            res.append({**cl, "level": "unsupported", "score": max(s["cited"], s["best"])})
    return res


def verify(claims, units, threshold, context=None):
    return decide(claims, score_claims(claims, units, context), threshold)
