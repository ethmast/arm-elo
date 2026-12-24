"""Validate data, compute ratings, emit site/data.json."""
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from elo import load_aliases, load_matches, compute_ratings  # noqa: E402
from validate import validate  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    matches_path = os.path.join(ROOT, "data", "matches.csv")
    aliases_path = os.path.join(ROOT, "data", "aliases.csv")
    errors, _ = validate(matches_path, aliases_path)
    if errors:
        print("VALIDATION FAILED:")
        for e in errors:
            print(" -", e)
        return 1
    aliases = load_aliases(aliases_path)
    matches = load_matches(matches_path, aliases)
    pools = compute_ratings(matches)

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": "round-share Elo v1 (see README)",
        "match_count": len(matches),
        "rated_match_count": sum(1 for m in matches
                                 if m["include_in_rating"] == "yes"),
        "by_promotion": dict(Counter(m["promotion"] for m in matches)),
        "date_range": [matches[0]["date"], matches[-1]["date"]],
        "pools": {},
    }
    for arm, pool in pools.items():
        ranked = sorted(pool.values(),
                        key=lambda e: (not e["main_component"], -e["rating"]))
        rank = 0
        for e in ranked:
            if e["main_component"]:
                rank += 1
                e["rank"] = rank
            else:
                e["rank"] = None
            e["rating"] = round(e["rating"], 1)
            e["peak"] = round(e["peak"], 1)
        out["pools"][arm] = ranked

    site_dir = os.path.join(ROOT, "site")
    os.makedirs(site_dir, exist_ok=True)
    with open(os.path.join(site_dir, "data.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"OK: {out['match_count']} matches "
          f"({out['rated_match_count']} rated), "
          f"Right pool {len(pools['Right'])}, Left pool {len(pools['Left'])} "
          f"-> site/data.json")
    for arm in ("Right", "Left"):
        print(f"Top 5 {arm} (main component):")
        shown = 0
        for e in out["pools"][arm]:
            if e["main_component"] and shown < 5:
                print(f"  {e['rank']}. {e['athlete']} {e['rating']}")
                shown += 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
