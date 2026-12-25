# Arm Elo — spec

Public static website + version-controlled CSV database of professional
armwrestling supermatches (East vs West, King of the Table, WAL), with Elo
ratings computed from the data. Tier: public static site, no accounts, no
user data, no secrets in repo.

## Requirements
- data/matches.csv is the database; each row has date, promotion, event,
  arm, both athletes, winner, round score, format, dead rounds, withdrawal
  flag, include_in_rating, weight_class_kg (70/77/85/95/105/115/115+/open,
  blank = unknown, tagged only where documented), source_url, notes.
  data/aliases.csv maps name variants to canonical names.
  data/athletes.csv has one row per athlete: sex (male/female/unknown),
  entry_level (pro/national/state), notes. Weight class is a
  match-level field only; athletes have no fixed class.
  Every match athlete must have an athletes.csv row.
- Ratings: separate pools per sex and arm, plus men's per-class pools
  from class-tagged matches only. Entry rating by level (pro 800,
  national 650, state 500). One update per supermatch:
  delta = K * (effective pre-clinch round share - Elo expected share).
  Dead rounds (past clinch) weight zero; loser rounds in over-clinch scores
  weight 0.25; withdrawals weight 0.6; declared-winner-despite-losing-rounds
  and 3-3 declared results excluded from rating; cross-sex matches rated
  in neither pool. K by experience (96/72/48), averaged between the two
  pullers for zero-sum updates. Ranking order by conservative rank score
  rating - 50*max(0, 1 - matches/10); displayed rating undocked.
  Disconnected graph components flagged as separate pools, unranked.
- Women's matches accumulate in the database and ratings compute, but
  build.py SHOW_WOMEN=False excludes women from site/data.json until the
  pool is deep enough; flipping the flag surfaces women's boards.
- scripts/validate.py rejects malformed rows; scripts/build.py validates,
  computes ratings, emits site/data.json (pools by arm -> open + classes).
  Python 3 stdlib only.
- Static site (vanilla HTML/CSS/JS) shows Right/Left tabs with Open +
  weight-class sub-tabs, coverage notes, search, provisional/separate-pool
  flags, methodology and limitations.
- Collaboration: public GitHub repo; edits via pull request; CI validates
  PRs; owner approval required to merge (branch protection/CODEOWNERS);
  GitHub Pages rebuilds and redeploys on merge to main. Issue form for
  match corrections from non-Git users. No token in client code.
