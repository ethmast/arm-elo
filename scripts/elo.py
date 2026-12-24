"""Armwrestling Elo engine v1 (stdlib only).

Model
-----
- Separate Right / Left pools, everyone starts at 1500.
- One update per supermatch. Expected score E is the classic Elo
  expectation, interpreted as the expected *per-round* win share:
      E = 1 / (1 + 10 ** ((R_b - R_a) / 400))
- Actual score S is the effective pre-clinch round share (see
  effective_rounds): dead rounds after the clinch count for nothing,
  and the loser's rounds in an over-clinch score (e.g. 6-1, 5-1 in a
  best-of-7) are weighted 0.25 because some may have been given away
  after the match was decided.
- delta = K * weight * (S - E), applied +delta / -delta (zero-sum).
  weight = 0.6 for withdrawal-shortened matches, else 1.0.
- K is provisional-aware: 64 for a puller's first 5 rated matches in
  the pool, 48 for the next 5, 32 thereafter. The match K is the mean
  of the two pullers' Ks so the update stays zero-sum.
"""
import csv
import os
from collections import defaultdict

START = 1500.0
CLINCH = {"best_of_3": 2, "best_of_5": 3, "best_of_7": 4, "best_of_9": 5}
LOSER_DEAD_WEIGHT = 0.25
WITHDRAWAL_WEIGHT = 0.6
PROVISIONAL_MATCHES = 10


def k_factor(rated_matches):
    if rated_matches < 5:
        return 64.0
    if rated_matches < 10:
        return 48.0
    return 32.0


def expected(r_a, r_b):
    return 1.0 / (1.0 + 10.0 ** ((r_b - r_a) / 400.0))


def effective_rounds(score_a, score_b, fmt):
    """Return (eff_a, eff_b): rounds that count for rating.

    Winner's rounds are capped at the clinch threshold; anything past
    it is a dead round and weighs zero. If the recorded winner score
    exceeds the clinch threshold, the loser's rounds are discounted
    to 0.25 each (they may include post-clinch giveaways).
    """
    clinch = CLINCH[fmt]
    if score_a >= score_b:
        eff_a = min(score_a, clinch)
        eff_b = score_b * (LOSER_DEAD_WEIGHT if score_a > clinch else 1.0)
    else:
        eff_b = min(score_b, clinch)
        eff_a = score_a * (LOSER_DEAD_WEIGHT if score_b > clinch else 1.0)
    return eff_a, eff_b


def match_delta(r_a, r_b, score_a, score_b, fmt, matches_a=99, matches_b=99,
                withdrawal=False):
    """Rating points gained by A (lost by B) for one supermatch."""
    eff_a, eff_b = effective_rounds(score_a, score_b, fmt)
    total = eff_a + eff_b
    if total == 0:
        return 0.0
    share = eff_a / total
    k = (k_factor(matches_a) + k_factor(matches_b)) / 2.0
    weight = WITHDRAWAL_WEIGHT if withdrawal else 1.0
    return k * weight * (share - expected(r_a, r_b))


def load_aliases(path):
    aliases = {}
    if path and os.path.exists(path):
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                aliases[row["alias"].strip()] = row["canonical"].strip()
    return aliases


def canonical(name, aliases):
    return aliases.get(name.strip(), name.strip())


def load_matches(path, aliases=None):
    aliases = aliases or {}
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for col in ("athlete_a", "athlete_b", "winner"):
            r[col] = canonical(r[col], aliases)
        r["score_a"] = int(r["score_a"])
        r["score_b"] = int(r["score_b"])
        r["dead_rounds"] = int(r["dead_rounds"])
    rows.sort(key=lambda r: (r["date"], r["match_id"]))
    return rows


def components(matches):
    """Connected components per arm over rated matches.

    Returns {arm: {athlete: component_id}}, component 0 = largest.
    Ratings are only comparable inside one component.
    """
    result = {}
    for arm in ("Right", "Left"):
        adj = defaultdict(set)
        for m in matches:
            if m["arm"] != arm or m["include_in_rating"] != "yes":
                continue
            adj[m["athlete_a"]].add(m["athlete_b"])
            adj[m["athlete_b"]].add(m["athlete_a"])
        seen, comps = {}, []
        for athlete in adj:
            if athlete in seen:
                continue
            stack, comp = [athlete], []
            seen[athlete] = -1
            while stack:
                cur = stack.pop()
                comp.append(cur)
                for nxt in adj[cur]:
                    if nxt not in seen:
                        seen[nxt] = -1
                        stack.append(nxt)
            comps.append(comp)
        comps.sort(key=len, reverse=True)
        result[arm] = {a: i for i, comp in enumerate(comps) for a in comp}
    return result


def compute_ratings(matches):
    """Replay rated matches in date order. Returns {arm: {athlete: stats}}."""
    comps = components(matches)
    pools = {"Right": {}, "Left": {}}

    def entry(arm, name):
        return pools[arm].setdefault(name, {
            "athlete": name, "rating": START, "peak": START,
            "matches": 0, "wins": 0, "losses": 0, "last_active": None,
            "component": comps[arm].get(name, -1),
        })

    for m in matches:
        if m["include_in_rating"] != "yes":
            continue
        a = entry(m["arm"], m["athlete_a"])
        b = entry(m["arm"], m["athlete_b"])
        delta = match_delta(a["rating"], b["rating"], m["score_a"],
                            m["score_b"], m["format"], a["matches"],
                            b["matches"], m["withdrawal"] == "yes")
        a["rating"] += delta
        b["rating"] -= delta
        for e in (a, b):
            e["matches"] += 1
            e["peak"] = max(e["peak"], e["rating"])
            e["last_active"] = m["date"]
        winner = a if m["winner"] == m["athlete_a"] else b
        loser = b if winner is a else a
        winner["wins"] += 1
        loser["losses"] += 1

    for arm in pools:
        for e in pools[arm].values():
            e["provisional"] = e["matches"] < PROVISIONAL_MATCHES
            e["main_component"] = e["component"] == 0
    return pools
