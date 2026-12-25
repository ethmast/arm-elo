# Contributing

## Add or correct a match

Edit `data/matches.csv` (one row per supermatch) and open a pull request.
CI validates the file; the maintainer reviews and merges. Ratings and the
site rebuild automatically on merge — never edit `site/data.json` by hand.

Columns:

| column | meaning |
|---|---|
| `match_id` | unique, e.g. `evw-29-01`, `kott-15-03`, `wal-407-02` |
| `date` | `YYYY-MM-DD` |
| `promotion` / `event` | e.g. `East vs West` / `East vs West 29` |
| `arm` | `Right` or `Left` |
| `athlete_a` / `athlete_b` | canonical names (see `data/aliases.csv`) |
| `winner` | must equal one of the athletes |
| `score_a` / `score_b` | rounds won, as recorded (including dead rounds) |
| `format` | `best_of_3`, `best_of_5`, `best_of_7`, or `best_of_9` |
| `dead_rounds` | rounds recorded past the clinch / not pulled |
| `withdrawal` | `yes` if injury/DNF shortened the match |
| `include_in_rating` | `no` only with a reason in `notes` (e.g. declared winner lost the rounds) |
| `weight_class_kg` | `70`, `77`, `85`, `95`, `105`, `115`, `115+`, or `open` (women's/historical `60`/`80`/`100` also accepted) — only where the source states the class; blank = unknown. Never guess from athlete size |
| `weight_class_source` | page documenting the class tag |
| `source_url` | required — a page documenting date, arm, and score |
| `notes` | anything a reviewer needs: name as listed, assumptions, uncertainty |

Rules of thumb:

- **No source, no row.** Don't reconstruct results from memory or fragments.
- Use the canonical spelling; add new variants to `data/aliases.csv`
  (`canonical,alias`) instead of creating a second athlete.
- If a merge of two names is uncertain, don't merge — note it in the PR.
- Record the score as published, even 6–0; the engine discounts dead
  rounds itself.
- **New athlete?** Add a row to `data/athletes.csv` too
  (`athlete,sex,entry_level,notes`): sex
  `male`/`female`/`unknown` (don't guess — `unknown` is treated as male
  for ranking and flagged), entry_level `pro`/`national`/`state`
  (entry ratings 800/650/500; use national/state for lower-level
  pullers so they don't enter at pro numbers).
  CI fails if a match athlete has no athletes.csv row.
- **Women's matches are welcome** and keep accumulating in the
  database even though women's rankings aren't displayed yet
  (`SHOW_WOMEN` in `scripts/build.py`); add them exactly like men's,
  with sex `female` in athletes.csv.

Run locally before pushing:

```sh
python3 scripts/validate.py
python3 -m unittest discover -s tests
python3 scripts/build.py
```

## Don't use GitHub?

Open a "Match correction / addition" issue with the event, date, arm,
score, and a source link.
