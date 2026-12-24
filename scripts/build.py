"""Validate data, compute ratings, emit site/data.json.

Women's matches stay in the database and their ratings are computed,
but with SHOW_WOMEN = False they are excluded from data.json entirely
(not even as separate-pool rows) until the women's pool is deep
enough to rank. Flip the flag to surface women's Right/Left boards;
no data or engine change is needed.
"""
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from elo import (WEIGHT_CLASSES, compute_class_ratings, compute_ratings,  # noqa: E402
                 load_aliases, load_athletes, load_matches, sex_of)
from validate import validate  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOW_WOMEN = False


def ranked_list(pool):
    """Order by rank_score; main component ranked, others unranked."""
    ranked = sorted(pool.values(),
                    key=lambda e: (not e["main_component"], -e["rank_score"],
                                   -e["rating"], e["athlete"]))
    out, rank = [], 0
    for e in ranked:
        e = dict(e)
        if e["main_component"]:
            rank += 1
            e["rank"] = rank
        else:
            e["rank"] = None
        e["rating"] = round(e["rating"], 1)
        e["peak"] = round(e["peak"], 1)
        e["rank_score"] = round(e["rank_score"], 1)
        out.append(e)
    return out


def build_data(matches, athletes, show_women=SHOW_WOMEN):
    """Assemble the data.json payload (pure; testable)."""
    men = compute_ratings(matches, athletes, "male")
    classes = compute_class_ratings(matches, athletes)
    women_athletes = {n for n, i in athletes.items() if i["sex"] == "female"}
    women_matches = [m for m in matches
                     if m["athlete_a"] in women_athletes
                     or m["athlete_b"] in women_athletes]

    pools = {}
    for arm in ("Right", "Left"):
        class_data = {}
        for cls in WEIGHT_CLASSES:
            tagged = [m for m in matches
                      if m["arm"] == arm
                      and m["include_in_rating"] == "yes"
                      and (m.get("weight_class_kg") or "") == cls
                      and sex_of(m["athlete_a"], athletes) == "male"
                      and sex_of(m["athlete_b"], athletes) == "male"]
            class_data[cls] = {
                "matches": len(tagged),
                "athletes": ranked_list(classes[arm][cls]),
            }
        pools[arm] = {"open": ranked_list(men[arm]), "classes": class_data}

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": "round-share Elo v2 (see README)",
        "match_count": len(matches),
        "rated_match_count": sum(1 for m in matches
                                 if m["include_in_rating"] == "yes"),
        "by_promotion": dict(Counter(m["promotion"] for m in matches)),
        "date_range": [matches[0]["date"], matches[-1]["date"]],
        "weight_classes": WEIGHT_CLASSES,
        "women": {
            "shown": show_women,
            "athletes_in_database": len(women_athletes),
            "matches_in_database": len(women_matches),
        },
        "pools": pools,
    }
    if show_women:
        women = compute_ratings(matches, athletes, "female")
        out["women"]["pools"] = {arm: {"open": ranked_list(women[arm])}
                                 for arm in ("Right", "Left")}
    return out


def main():
    matches_path = os.path.join(ROOT, "data", "matches.csv")
    aliases_path = os.path.join(ROOT, "data", "aliases.csv")
    athletes_path = os.path.join(ROOT, "data", "athletes.csv")
    errors, _ = validate(matches_path, aliases_path, athletes_path)
    if errors:
        print("VALIDATION FAILED:")
        for e in errors:
            print(" -", e)
        return 1
    aliases = load_aliases(aliases_path)
    athletes = load_athletes(athletes_path)
    matches = load_matches(matches_path, aliases)
    out = build_data(matches, athletes)

    site_dir = os.path.join(ROOT, "site")
    os.makedirs(site_dir, exist_ok=True)
    tmp_path = os.path.join(site_dir, "data.json.tmp")
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    os.replace(tmp_path, os.path.join(site_dir, "data.json"))
    print(f"OK: {out['match_count']} matches "
          f"({out['rated_match_count']} rated), "
          f"men Right {len(out['pools']['Right']['open'])}, "
          f"Left {len(out['pools']['Left']['open'])}; "
          f"women in DB: {out['women']['athletes_in_database']} athletes / "
          f"{out['women']['matches_in_database']} matches "
          f"(shown={out['women']['shown']}) -> site/data.json")
    for arm in ("Right", "Left"):
        print(f"Top 5 {arm} Open (main component, by rank score):")
        shown = 0
        for e in out["pools"][arm]["open"]:
            if e["main_component"] and shown < 5:
                print(f"  {e['rank']}. {e['athlete']} {e['rating']} "
                      f"(rank score {e['rank_score']}, {e['matches']} matches)")
                shown += 1
        coverage = ", ".join(
            f"{cls}kg:{out['pools'][arm]['classes'][cls]['matches']}"
            for cls in WEIGHT_CLASSES)
        print(f"  class-tagged matches {arm}: {coverage}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
