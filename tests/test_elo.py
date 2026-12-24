import csv
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from elo import (canonical, compute_ratings, effective_rounds,  # noqa: E402
                 load_aliases, match_delta)
from validate import validate  # noqa: E402


class TestRoundShare(unittest.TestCase):
    def test_steamroll_beats_close_win(self):
        steam = match_delta(1500, 1500, 3, 0, "best_of_5")
        close = match_delta(1500, 1500, 3, 2, "best_of_5")
        self.assertGreater(steam, close)
        self.assertGreater(close, 0)

    def test_dead_rounds_do_not_change_rating(self):
        # 4-0 clinch vs 6-0 with two dead rounds: identical.
        self.assertEqual(match_delta(1600, 1500, 4, 0, "best_of_7"),
                         match_delta(1600, 1500, 6, 0, "best_of_7"))
        self.assertEqual(effective_rounds(6, 0, "best_of_7"), (4, 0.0))
        # Loser round in an over-clinch score is discounted, not full.
        self.assertEqual(effective_rounds(5, 1, "best_of_7"), (4, 0.25))

    def test_favorite_close_win_gains_less_than_steamroll(self):
        close = match_delta(1800, 1500, 3, 2, "best_of_5")
        steam = match_delta(1800, 1500, 3, 0, "best_of_5")
        self.assertLess(close, steam)
        # A heavy favorite squeaking 3-2 can even lose points: the
        # round share (0.60) is below the expected share (~0.85).
        self.assertLess(close, 0)

    def test_zero_sum(self):
        matches = [self._m("A", "B", 3, 1), self._m("B", "C", 3, 0),
                   self._m("C", "A", 3, 2)]
        pools = compute_ratings(matches)
        total = sum(e["rating"] for e in pools["Right"].values())
        self.assertAlmostEqual(total, 1500 * 3, places=6)

    def test_withdrawal_weight(self):
        full = match_delta(1500, 1500, 3, 0, "best_of_5")
        short = match_delta(1500, 1500, 3, 0, "best_of_5", withdrawal=True)
        self.assertAlmostEqual(short, full * 0.6)

    def test_provisional_k_moves_faster(self):
        new = match_delta(1500, 1500, 3, 0, "best_of_5", 0, 0)
        vet = match_delta(1500, 1500, 3, 0, "best_of_5", 99, 99)
        self.assertGreater(new, vet)

    @staticmethod
    def _m(a, b, sa, sb):
        return {"match_id": f"{a}{b}", "date": "2024-01-01", "arm": "Right",
                "athlete_a": a, "athlete_b": b, "winner": a,
                "score_a": sa, "score_b": sb, "format": "best_of_5",
                "withdrawal": "no", "include_in_rating": "yes"}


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

    def test_validator_catches_bad_rows(self):
        header = ["match_id", "date", "promotion", "event", "arm",
                  "athlete_a", "athlete_b", "winner", "score_a", "score_b",
                  "format", "dead_rounds", "withdrawal", "include_in_rating",
                  "source_url", "notes"]
        good = ["x-1", "2024-01-01", "EvW", "EvW 1", "Right", "A", "B",
                "A", "3", "0", "best_of_5", "0", "no", "yes",
                "https://example.com", ""]
        bad_winner = good.copy()
        bad_winner[0], bad_winner[7] = "x-2", "C"      # winner not an athlete
        dup = good.copy()                               # duplicate match_id
        no_source = good.copy()
        no_source[0], no_source[14] = "x-3", ""         # missing source
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "matches.csv")
            with open(p, "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(header)
                w.writerows([good, bad_winner, dup, no_source])
            errors, n = validate(p)
        self.assertEqual(n, 4)
        joined = " ".join(errors)
        self.assertIn("winner is not one of the athletes", joined)
        self.assertIn("duplicate match_id", joined)
        self.assertIn("source_url", joined)


if __name__ == "__main__":
    unittest.main()
