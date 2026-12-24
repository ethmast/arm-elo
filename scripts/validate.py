"""Validate data/matches.csv (+ aliases). Exit 1 with messages on failure."""
import csv
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from elo import CLINCH, load_aliases, canonical  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REQUIRED = ["match_id", "date", "promotion", "event", "arm", "athlete_a",
            "athlete_b", "winner", "score_a", "score_b", "format",
            "dead_rounds", "withdrawal", "include_in_rating", "source_url",
            "notes"]


def validate(matches_path, aliases_path=None):
    errors = []
    with open(matches_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != REQUIRED:
            errors.append(f"header mismatch: {reader.fieldnames}")
        rows = list(reader)
    aliases = load_aliases(aliases_path) if aliases_path else {}
    seen_ids = set()
    for i, r in enumerate(rows, start=2):
        for col in ("athlete_a", "athlete_b", "winner"):
            if r.get(col):
                r[col] = canonical(r[col], aliases)
        where = f"line {i} ({r.get('match_id') or '?'})"
        if r["match_id"] in seen_ids:
            errors.append(f"{where}: duplicate match_id")
        seen_ids.add(r["match_id"])
        try:
            date.fromisoformat(r["date"])
        except ValueError:
            errors.append(f"{where}: bad date {r['date']!r}")
        if r["arm"] not in ("Right", "Left"):
            errors.append(f"{where}: arm must be Right/Left")
        if r["athlete_a"] == r["athlete_b"]:
            errors.append(f"{where}: athlete plays themselves")
        if r["winner"] not in (r["athlete_a"], r["athlete_b"]):
            errors.append(f"{where}: winner is not one of the athletes")
        try:
            sa, sb, dead = int(r["score_a"]), int(r["score_b"]), int(r["dead_rounds"])
            if sa < 0 or sb < 0 or dead < 0:
                errors.append(f"{where}: negative score/dead_rounds")
            if sa == 0 and sb == 0:
                errors.append(f"{where}: 0-0 score")
        except ValueError:
            errors.append(f"{where}: scores/dead_rounds must be integers")
            sa = sb = 0
        if r["format"] not in CLINCH:
            errors.append(f"{where}: unknown format {r['format']!r}")
        else:
            max_dead = max(0, max(sa, sb) - CLINCH[r["format"]])
            if dead > max_dead:
                errors.append(f"{where}: dead_rounds={dead} impossible for "
                              f"{sa}-{sb} in {r['format']}")
            if r["include_in_rating"] == "yes":
                # Rated matches: winner must have won more rounds, unless a
                # withdrawal shortened it (still must not have lost rounds).
                w_score = sa if r["winner"] == r["athlete_a"] else sb
                l_score = sb if r["winner"] == r["athlete_a"] else sa
                if w_score < l_score:
                    errors.append(f"{where}: rated winner lost the rounds "
                                  f"({w_score}-{l_score}); exclude or fix")
                if w_score == l_score:
                    errors.append(f"{where}: rated match tied on rounds; "
                                  f"exclude or fix")
        for col in ("withdrawal", "include_in_rating"):
            if r[col] not in ("yes", "no"):
                errors.append(f"{where}: {col} must be yes/no")
        if not r["source_url"].startswith("http"):
            errors.append(f"{where}: source_url missing/not a URL")
        for col in ("promotion", "event", "athlete_a", "athlete_b"):
            if not r[col].strip():
                errors.append(f"{where}: {col} is empty")
    if aliases_path and os.path.exists(aliases_path):
        with open(aliases_path, newline="", encoding="utf-8") as f:
            alias_rows = list(csv.DictReader(f))
        seen_alias = set()
        for i, r in enumerate(alias_rows, start=2):
            if r["alias"] in seen_alias:
                errors.append(f"aliases line {i}: duplicate alias {r['alias']!r}")
            seen_alias.add(r["alias"])
            if r["alias"] == r["canonical"]:
                errors.append(f"aliases line {i}: alias equals canonical")
        alias_names = {r["alias"] for r in alias_rows}
        for i, r in enumerate(alias_rows, start=2):
            if r["canonical"] in alias_names:
                errors.append(f"aliases line {i}: canonical {r['canonical']!r} "
                              f"is itself an alias (chain/cycle)")
    return errors, len(rows)


def main():
    matches = os.path.join(ROOT, "data", "matches.csv")
    aliases = os.path.join(ROOT, "data", "aliases.csv")
    errors, n = validate(matches, aliases)
    if errors:
        print(f"VALIDATION FAILED ({len(errors)} errors):")
        for e in errors:
            print(" -", e)
        return 1
    print(f"OK: {n} matches validated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
