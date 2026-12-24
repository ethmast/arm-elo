"""Armwrestling Elo engine v2 (stdlib only).

Model
-----
- Separate pools per sex and arm (men Right/Left, women Right/Left),
  plus optional per-weight-class pools for the men. Cross-sex matches
  stay in the database but are not rated in either pool.
- Entry rating depends on competitive level (data/athletes.csv):
  pro 800, national 650, state 500. Shifting the start number alone
  would be cosmetic; what matters is the spread (K, below) and the
  headroom entry levels give future national/state-level pullers so
  they do not enter at pro numbers. A disconnected lower-level pool
  still needs bridge matches against rated pullers to anchor it.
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
- K is provisional-aware: 96 for a puller's first 5 rated matches in
  the pool, 72 for the next 5, 48 thereafter. The match K is the mean
  of the two pullers' Ks so the update stays zero-sum.
- Ranking order uses a conservative rank_score (Glicko-lite):
  rating - 50 * max(0, 1 - matches/10). The displayed rating is
  unchanged; the deduction only stops a thin provisional record from
  outranking proven pullers.
"""
import csv
import os
from collections import defaultdict

START = 800.0
ENTRY_RATINGS = {"pro": 800.0, "national": 650.0, "state": 500.0}
WEIGHT_CLASSES = ["70", "77", "85", "95", "105", "115", "115+"]
VALID_CLASS_TAGS = set(WEIGHT_CLASSES) | {"open", ""}
CLINCH = {"best_of_3": 2, "best_of_5": 3, "best_of_7": 4, "best_of_9": 5}
LOSER_DEAD_WEIGHT = 0.25
WITHDRAWAL_WEIGHT = 0.6
PROVISIONAL_MATCHES = 10
RANK_DEDUCTION = 50.0


def k_factor(rated_matches):
    if rated_matches < 5:
        return 96.0
    if rated_matches < 10:
        return 72.0
    return 48.0


def expected(r_a, r_b):
    return 1.0 / (1.0 + 10.0 ** ((r_b - r_a) / 400.0))


def rank_score(rating, matches):
    """Conservative ordering score; provisional records are docked."""
    return rating - RANK_DEDUCTION * max(0.0, 1.0 - matches / PROVISIONAL_MATCHES)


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


def load_athletes(path):
    """Return {canonical_name: {sex, entry_level, weight_class_kg, notes}}."""
    athletes = {}
    if path and os.path.exists(path):
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                athletes[row["athlete"].strip()] = {
                    "sex": row["sex"].strip(),
                    "entry_level": row["entry_level"].strip(),
                    "weight_class_kg": (row.get("weight_class_kg") or "").strip(),
                    "notes": (row.get("notes") or "").strip(),
                }
    return athletes


def sex_of(name, athletes):
    """Pool sex for an athlete; unknown/unlisted counts as male.

    That default only matters for ranking: an unclassified athlete in
    the main (men's) component stays ranked and is flagged via
    sex='unknown' in the output so the classification can be fixed.
    """
    info = (athletes or {}).get(name)
    if info and info["sex"] == "female":
        return "female"
    return "male"


def start_rating(name, athletes):
    info = (athletes or {}).get(name)
    if info:
        return ENTRY_RATINGS.get(info["entry_level"], START)
    return START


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
        r["weight_class_kg"] = (r.get("weight_class_kg") or "").strip()
    rows.sort(key=lambda r: (r["date"], r["match_id"]))
    return rows


def _pool_matches(matches, athletes, sex, weight_class=None):
    """Rated matches belonging to one sex pool (optionally one class)."""
    out = []
    for m in matches:
        if m["include_in_rating"] != "yes":
            continue
        if sex_of(m["athlete_a"], athletes) != sex:
            continue
        if sex_of(m["athlete_b"], athletes) != sex:
            continue  # cross-sex match: in the DB, rated in neither pool
        if weight_class is not None and \
                (m.get("weight_class_kg") or "") != weight_class:
            continue
        out.append(m)
    return out


def components(matches, athletes=None, sex="male", weight_class=None):
    """Connected components per arm over a pool's rated matches.

    Returns {arm: {athlete: component_id}}, component 0 = largest.
    Ratings are only comparable inside one component.
    """
    pool = _pool_matches(matches, athletes, sex, weight_class)
    result = {}
    for arm in ("Right", "Left"):
        adj = defaultdict(set)
        for m in pool:
            if m["arm"] != arm:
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


def compute_ratings(matches, athletes=None, sex="male", weight_class=None):
    """Replay a pool's rated matches in date order.

    Returns {arm: {athlete: stats}}. Defaults to the men's open pool.
    With weight_class set, only matches tagged that class count, so a
    class rating is built purely from documented class matches.
    """
    athletes = athletes or {}
    pool = _pool_matches(matches, athletes, sex, weight_class)
    comps = components(matches, athletes, sex, weight_class)
    pools = {"Right": {}, "Left": {}}

    def entry(arm, name):
        if name not in pools[arm]:
            start = start_rating(name, athletes)
            info = athletes.get(name, {})
            pools[arm][name] = {
                "athlete": name, "rating": start, "peak": start,
                "matches": 0, "wins": 0, "losses": 0, "last_active": None,
                "component": comps[arm].get(name, -1),
                "sex": info.get("sex", "unknown"),
                "entry_level": info.get("entry_level", "pro"),
                "weight_class_kg": info.get("weight_class_kg", ""),
            }
        return pools[arm][name]

    for m in pool:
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
            e["rank_score"] = rank_score(e["rating"], e["matches"])
    return pools


def compute_class_ratings(matches, athletes=None):
    """Men's per-class pools: {arm: {class: {athlete: stats}}}."""
    by_class = {cls: compute_ratings(matches, athletes, "male", cls)
                for cls in WEIGHT_CLASSES}
    return {arm: {cls: by_class[cls][arm] for cls in WEIGHT_CLASSES}
            for arm in ("Right", "Left")}
