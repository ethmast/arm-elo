import csv
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from elo import (START, canonical, compute_class_ratings, compute_ratings,  # noqa: E402
                 effective_rounds, load_aliases, match_delta, rank_score)
from build import build_data  # noqa: E402
from validate import validate  # noqa: E402

HEADER = ["match_id", "date", "promotion", "event", "arm",
          "athlete_a", "athlete_b", "winner", "score_a", "score_b",
          "format", "dead_rounds", "withdrawal", "include_in_rating",
          "weight_class_kg", "source_url", "notes"]


def m(a, b, sa, sb, arm="Right", cls="", mid=None):
    return {"match_id": mid or f"{a}{b}{arm}{cls}", "date": "2024-01-01",
            "arm": arm, "promotion": "Test", "athlete_a": a, "athlete_b": b,
            "winner": a if sa > sb else b,
            "score_a": sa, "score_b": sb, "format": "best_of_5",
            "withdrawal": "no", "include_in_rating": "yes",
            "weight_class_kg": cls}


def athlete(sex="male", level="pro", cls=""):
    return {"sex": sex, "entry_level": level, "weight_class_kg": cls,
            "notes": ""}


class TestRoundShare(unittest.TestCase):
    def test_steamroll_beats_close_win(self):
        steam = match_delta(800, 800, 3, 0, "best_of_5")
        close = match_delta(800, 800, 3, 2, "best_of_5")
        self.assertGreater(steam, close)
        self.assertGreater(close, 0)

    def test_dead_rounds_do_not_change_rating(self):
        # 4-0 clinch vs 6-0 with two dead rounds: identical.
        self.assertEqual(match_delta(900, 800, 4, 0, "best_of_7"),
                         match_delta(900, 800, 6, 0, "best_of_7"))
        self.assertEqual(effective_rounds(6, 0, "best_of_7"), (4, 0.0))
        # Loser round in an over-clinch score is discounted, not full.
        self.assertEqual(effective_rounds(5, 1, "best_of_7"), (4, 0.25))

    def test_favorite_close_win_gains_less_than_steamroll(self):
        close = match_delta(1100, 800, 3, 2, "best_of_5")
        steam = match_delta(1100, 800, 3, 0, "best_of_5")
        self.assertLess(close, steam)
        # A heavy favorite squeaking 3-2 can even lose points: the
        # round share (0.60) is below the expected share (~0.85).
        self.assertLess(close, 0)

    def test_zero_sum_at_800_start(self):
        self.assertEqual(START, 800.0)
        matches = [m("A", "B", 3, 1), m("B", "C", 3, 0), m("C", "A", 3, 2)]
        pools = compute_ratings(matches)
        total = sum(e["rating"] for e in pools["Right"].values())
        self.assertAlmostEqual(total, 800 * 3, places=6)

    def test_withdrawal_weight(self):
        full = match_delta(800, 800, 3, 0, "best_of_5")
        short = match_delta(800, 800, 3, 0, "best_of_5", withdrawal=True)
        self.assertAlmostEqual(short, full * 0.6)

    def test_provisional_k_moves_faster(self):
        new = match_delta(800, 800, 3, 0, "best_of_5", 0, 0)
        vet = match_delta(800, 800, 3, 0, "best_of_5", 99, 99)
        self.assertGreater(new, vet)

    def test_entry_level_start_ratings(self):
        athletes = {"Pro": athlete(level="pro"),
                    "Nat": athlete(level="national"),
                    "State": athlete(level="state")}
        matches = [m("Pro", "Nat", 3, 0), m("Pro", "State", 3, 0, mid="ps")]
        pool = compute_ratings(matches, athletes)["Right"]
        # Losers started below 800, so even after losing they sit below
        # where a pro entrant would; winner gained less than vs a pro.
        self.assertEqual(pool["Nat"]["peak"], 650)
        self.assertLess(pool["Nat"]["rating"], 650)
        self.assertEqual(pool["State"]["peak"], 500)
        self.assertLess(pool["State"]["rating"], 500)
        vs_pro = compute_ratings([m("Pro", "Other", 3, 0)],
                                 {"Pro": athlete(),
                                  "Other": athlete()})["Right"]
        self.assertLess(pool["Pro"]["rating"], vs_pro["Pro"]["rating"] + 40)

    def test_rank_score_docks_provisional(self):
        self.assertEqual(rank_score(900, 10), 900)
        self.assertEqual(rank_score(900, 0), 850)
        self.assertEqual(rank_score(900, 5), 875)
        # A 7-0 provisional at 995 orders below a proven 994.
        self.assertLess(rank_score(995, 7), rank_score(994, 10))


class TestPools(unittest.TestCase):
    def setUp(self):
        self.athletes = {"A": athlete(), "B": athlete(),
                         "W1": athlete(sex="female"),
                         "W2": athlete(sex="female")}
        self.matches = [m("A", "B", 3, 1), m("W1", "W2", 3, 0, mid="w"),
                        m("W1", "A", 3, 0, mid="cross")]

    def test_women_excluded_when_flag_off_included_when_on(self):
        off = build_data(self.matches, self.athletes, show_women=False)
        names = [e["athlete"] for e in off["pools"]["Right"]["open"]]
        self.assertEqual(sorted(names), ["A", "B"])
        self.assertNotIn("pools", off["women"])
        self.assertEqual(off["women"]["matches_in_database"], 2)
        on = build_data(self.matches, self.athletes, show_women=True)
        wnames = [e["athlete"] for e in on["women"]["pools"]["Right"]["open"]]
        self.assertEqual(sorted(wnames), ["W1", "W2"])

    def test_cross_sex_match_rated_in_neither_pool(self):
        men = compute_ratings(self.matches, self.athletes, "male")["Right"]
        women = compute_ratings(self.matches, self.athletes, "female")["Right"]
        self.assertEqual(men["A"]["matches"], 1)    # not the cross match
        self.assertEqual(women["W1"]["matches"], 1)

    def test_class_pool_only_uses_tagged_matches(self):
        matches = [m("A", "B", 3, 0, cls="95", mid="c1"),
                   m("B", "A", 3, 0, cls="", mid="c2"),
                   m("B", "A", 3, 0, cls="105", mid="c3")]
        classes = compute_class_ratings(matches, self.athletes)
        pool95 = classes["Right"]["95"]
        self.assertEqual(pool95["A"]["matches"], 1)
        self.assertGreater(pool95["A"]["rating"], 800)
        self.assertEqual(classes["Right"]["70"], {})
        data = build_data(matches, self.athletes, show_women=False)
        self.assertEqual(data["pools"]["Right"]["classes"]["95"]["matches"], 1)
        self.assertEqual(data["pools"]["Right"]["classes"]["70"]["matches"], 0)
        self.assertEqual(
            data["pools"]["Right"]["classes"]["70"]["athletes"], [])


class TestAliasesAndValidation(unittest.TestCase):
    def test_alias_normalization(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "aliases.csv")
            with open(p, "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["canonical", "alias"])
                w.writerow(["Davit Samushia", "David Samushia"])
            aliases = load_aliases(p)
        self.assertEqual(canonical("David Samushia", aliases), "Davit Samushia")
        self.assertEqual(canonical("Devon Larratt", aliases), "Devon Larratt")

    def _write(self, d, name, header, rows):
        p = os.path.join(d, name)
        with open(p, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)
        return p

    def test_validator_catches_bad_rows(self):
        good = ["x-1", "2024-01-01", "EvW", "EvW 1", "Right", "A", "B",
                "A", "3", "0", "best_of_5", "0", "no", "yes", "95",
                "https://example.com", ""]
        bad_winner = good.copy()
        bad_winner[0], bad_winner[7] = "x-2", "C"      # winner not an athlete
        dup = good.copy()                               # duplicate match_id
        no_source = good.copy()
        no_source[0], no_source[15] = "x-3", ""         # missing source
        bad_class = good.copy()
        bad_class[0], bad_class[14] = "x-4", "90"      # not an EvW class
        with tempfile.TemporaryDirectory() as d:
            p = self._write(d, "matches.csv", HEADER,
                            [good, bad_winner, dup, no_source, bad_class])
            errors, n = validate(p)
        self.assertEqual(n, 5)
        joined = " ".join(errors)
        self.assertIn("winner is not one of the athletes", joined)
        self.assertIn("duplicate match_id", joined)
        self.assertIn("source_url", joined)
        self.assertIn("bad weight_class_kg", joined)

    def test_validator_catches_bad_athletes(self):
        good = ["x-1", "2024-01-01", "EvW", "EvW 1", "Right", "A", "B",
                "A", "3", "0", "best_of_5", "0", "no", "yes", "",
                "https://example.com", ""]
        missing = good.copy()
        missing[0], missing[5], missing[7] = "x-2", "Ghost", "Ghost"
        aheader = ["athlete", "sex", "entry_level", "weight_class_kg",
                   "notes"]
        arows = [["A", "male", "pro", "95", ""],
                 ["B", "woman", "pro", "", ""],          # bad sex
                 ["A", "male", "pro", "", ""],           # duplicate
                 ["C", "female", "regional", "90", ""]]  # bad level + class
        with tempfile.TemporaryDirectory() as d:
            mp = self._write(d, "matches.csv", HEADER, [good, missing])
            ap = self._write(d, "athletes.csv", aheader, arows)
            errors, _ = validate(mp, None, ap)
        joined = " ".join(errors)
        self.assertIn("sex must be", joined)
        self.assertIn("duplicate athlete", joined)
        self.assertIn("entry_level must be", joined)
        self.assertIn("bad weight_class_kg", joined)
        self.assertIn("has no athletes.csv row", joined)


if __name__ == "__main__":
    unittest.main()
