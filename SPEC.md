# Arm Elo — spec

Public static website + version-controlled CSV database of professional
armwrestling supermatches (East vs West, King of the Table, WAL), with Elo
ratings computed from the data. Tier: public static site, no accounts, no
user data, no secrets in repo.

## Requirements
- data/matches.csv is the database; each row has date, promotion, event,
  arm, both athletes, winner, round score, format, dead rounds, withdrawal
  flag, include_in_rating, source_url, notes. data/aliases.csv maps name
  variants to canonical names.
- Ratings: separate Right/Left pools, start 1500, one update per supermatch:
  delta = K * (effective pre-clinch round share - Elo expected share).
  Dead rounds (past clinch) weight zero; loser rounds in over-clinch scores
  weight 0.25; withdrawals weight 0.6; declared-winner-despite-losing-rounds
  and 3-3 declared results excluded from rating. K by experience
  (64/48/32), averaged between the two pullers for zero-sum updates.
  Disconnected graph components flagged as separate pools, unranked.
- scripts/validate.py rejects malformed rows; scripts/build.py validates,
  computes ratings, emits site/data.json. Python 3 stdlib only.
- Static site (vanilla HTML/CSS/JS) shows Right/Left rankings, search,
  provisional/separate-pool flags, methodology and limitations.
- Collaboration: public GitHub repo; edits via pull request; CI validates
  PRs; owner approval required to merge (branch protection/CODEOWNERS);
  GitHub Pages rebuilds and redeploys on merge to main. Issue form for
  match corrections from non-Git users. No token in client code.
