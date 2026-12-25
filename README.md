# Armwrestling Elo

A round-share Elo rating for professional armwrestling supermatches,
built from a version-controlled CSV database that anyone can propose
corrections to. Iteration 2.

## What's in here

```
data/matches.csv     the database — one row per supermatch, each with a source
data/aliases.csv     name variants -> canonical athlete name
data/athletes.csv    one row per athlete: sex, entry level
scripts/elo.py       rating engine (Python 3 stdlib only)
scripts/validate.py  schema/consistency checks for the CSVs
scripts/build.py     validate + compute ratings -> site/data.json
site/                static site (vanilla HTML/JS/CSS, no build step)
tests/               python -m unittest
.github/             CI (validate + test PRs), Pages deploy, issue form
```

## Quick start

```sh
python3 scripts/validate.py
python3 scripts/build.py
python3 -m unittest discover -s tests
python3 -m http.server -d site 8000   # then open http://localhost:8000
```

## The model (v2)

- Separate pools per **sex and arm** (men Right/Left shown; women's
  ratings computed but not yet displayed — see below), plus men's
  per-weight-class pools. **Entry rating by level**: pro **800**,
  national 650, state 500 (`entry_level` in `data/athletes.csv`; all
  current athletes are pro). Shifting the start number alone would be
  cosmetic — the wider spread comes from the larger K below, and entry
  levels give future national/state pullers headroom so they don't
  enter at pro numbers. A disconnected lower-level pool still needs
  bridge matches against rated pullers to anchor it.
- One update per supermatch: `delta = K × weight × (round share − expected share)`,
  where expected share is the classic Elo expectation read as a per-round
  win probability. 3–0 gains more than 3–2; a heavy favourite winning 3–2
  can lose points.
- **Dead rounds weigh zero.** The winner's rounds are capped at the clinch
  threshold (best-of-3 → 2, best-of-5 → 3, best-of-7 → 4), so 6–0 rates
  exactly like 4–0. In over-clinch scores (5–1, 6–1) the loser's rounds
  weigh 0.25 each, since some may have been given away post-clinch.
- **Withdrawals** count at 0.6 weight. Matches where the declared winner
  lost or tied the rounds (injury retirements) are kept in the database
  but excluded from rating (`include_in_rating=no`, reason in `notes`).
- **K** is provisional-aware: 96 for a puller's first 5 rated matches in
  the pool, 72 for the next 5, 48 after. Match K is the mean of the two
  pullers' Ks, keeping updates zero-sum. Under 10 matches = *provisional*.
- **Ranking order** uses a conservative rank score (Glicko-lite):
  `rating - 50 * max(0, 1 - matches/10)`. The displayed rating is
  undocked; the deduction only stops a thin provisional record from
  outranking proven pullers.
- **Weight classes**: men's EvW classes 70/77/85/95/105/115/115+ kg.
  A match's `weight_class_kg` is tagged only where a source states the
  class (blank = unknown, `open` = documented open-weight). Class
  ratings use only tagged matches. Coverage: 412 of 491 matches tagged
  (all 374 East vs West, 36 King of the Table, 2 WAL open) from the
  official EvW results archive and card listings, with the class source
  in `weight_class_source`; most KotT 6–10/13 and WAL supermatches were
  catchweight with no documented class and stay blank. Each site tab
  says how many matches sit behind it. Weight class lives on the match, never
  on the athlete — pullers move between classes.
- **Women**: 41 athletes / 48 matches are in the database and keep
  accumulating, and their ratings compute — but `SHOW_WOMEN = False`
  in `scripts/build.py` excludes them from `site/data.json` entirely
  until the pool is deep enough to rank. Flip the flag to surface
  women's Right/Left boards; no data change needed. The one cross-sex
  match (Bajciova–Waite, EvW 28) is rated in neither pool.
- **Components:** ratings are only comparable within a connected group of
  athletes. Anyone outside the main component is flagged *separate pool*
  and unranked.
- Not yet modelled: inactivity decay, tournament results, style
  matchups. Ratings describe form **within this dataset**, not
  all-time greatness.

## Data coverage and gaps

Transcribed by hand from The Armwrestling Archives' East vs West
(2021–2026, events 1–28) and King of the Table (2021–2025, events 1–14)
result pages, plus the WAL supermatch cards that are cleanly documented
on XSportNews (WAL 404–406, 502, 504–506). Every row carries its
`source_url`.

Known gaps, deliberately not guessed:

- **WAL 401–403, 501, 503**: no clean full card found; omitted rather
  than reconstructed from fragments. WAL battle-royale results excluded
  (not supermatches). Some WAL cards don't state the arm; those rows are
  marked "arm assumed right" in `notes`.
- **King of the Table 9**, Gasparini 4–2 Laletin: arm not stated in the
  source; recorded as Right and flagged in `notes`.
- Everything before WAL 404 (2018): Armfight/Vendetta, Top 8, WAL
  seasons 1–3, and all tournament (WAF/IFA) results are future work.
- Formats are inferred from scores (winner ≥ 4 rounds ⇒ best-of-7
  clinch); a genuine first-to-6 would be treated as 4–0 effective, which
  changes nothing for a shutout but slightly raises over-clinch scores
  like 5–1. A few short scores (2–0) are recorded as best-of-3.

### Uncertain name merges

Obvious transliteration/typo variants are merged via `data/aliases.csv`
(Davit/David Samushia, Fia Reisek/Reisik, Evgeny Prudnik/Prudnyk,
Vitaly/Vitalii Laletin, Rustam Babayev/Babaiev, Oleg/Ole Petrenko,
Oleg/Oleh Zhokh, etc.). These are **not** merged, pending verification:

- *Ruslan Babayev* (EvW 9) vs *Rustam Babayev* — kept separate.
- *Irina Gladkaya* (EvW 15) vs *Irina Drieva* — kept separate.
- *Oleksandr Telyatnik* = *Alexander Teliatnik* (EvW 23) — merged, but
  flagged in that row's notes; revert via aliases if wrong.

## How collaboration and hosting are meant to work

The database is a CSV in git, which gives editing, review, and history
for free — no custom backend needed:

1. **GitHub public repo** holds everything. The maintainer protects
   `main` (branch protection + `CODEOWNERS`), so every data change lands
   via pull request and needs the maintainer's approval.
2. **CI** (`.github/workflows/ci.yml`) validates the CSVs and runs the
   tests on every PR, so a malformed row can't merge.
3. **GitHub Pages** (`.github/workflows/pages.yml`) rebuilds ratings and
   redeploys the static site on every merge to `main`. No daily check
   or server needed — ratings update exactly when the data does.
4. **Non-Git contributors** use the match-correction issue form
   (`.github/ISSUE_TEMPLATE/match-correction.yml`); a maintainer turns
   accepted corrections into PRs.

Self-hosting on Proxmox is unnecessary for this design — it only becomes
worth it if a private admin/editing UI is wanted later. See
[CONTRIBUTING.md](CONTRIBUTING.md) for how to add a match.
