# Armwrestling Elo

A round-share Elo rating for professional armwrestling supermatches,
built from a version-controlled CSV database that anyone can propose
corrections to. Prototype v1.

## What's in here

```
data/matches.csv     the database — one row per supermatch, each with a source
data/aliases.csv     name variants -> canonical athlete name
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

## The model (v1)

- Separate **Right** and **Left** pools; everyone starts at **1500**.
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
- **K** is provisional-aware: 64 for a puller's first 5 rated matches in
  the pool, 48 for the next 5, 32 after. Match K is the mean of the two
  pullers' Ks, keeping updates zero-sum. Under 10 matches = *provisional*.
- **Components:** ratings are only comparable within a connected group of
  athletes. Anyone outside the main component (most of the women's field,
  who rarely face the men's pool) is flagged *separate pool* and unranked.
- Not yet modelled: weight classes, inactivity decay, tournament results,
  style matchups. Ratings describe form **within this dataset**, not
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
