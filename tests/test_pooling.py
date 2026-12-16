"""Offline checks for the numerical kernel. No model, network or input files required."""

import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from pooling import pool


class PoolTests(unittest.TestCase):
    def test_invalid(self):
        for bad in [
            float("nan"),
            float("inf"),
            float("-inf"),
            "1_000",
            "",
            False,
            True,
            "0x01",
            "-2",
            "0",
            None,
            [],
            {},
        ]:
            for field in ("effect", "se"):
                row = {"effect": 1, "se": 0.2}
                row[field] = bad
                with self.subTest(row=row), self.assertRaises(ValueError):
                    pool([row], "RR", "fixed")
        for r in [
            {"a": 2.1, "n1": 5, "c": 1, "n0": 7},
            {"a": 2, "n1": 1, "c": 2, "n0": 7},
            {"a": True, "n1": 10, "c": 1, "n0": 5},
            {"a": 1, "n1": 2, "c": 1, "n0": 2, "effect": 1},
            {"a": 1, "n1": 3, "c": 1},
        ]:
            with self.assertRaises(ValueError):
                pool([r], "RR", "MH")

    def test_scales(self):
        for scale in ("RR", "OR", "HR"):
            fit = pool(
                [{"effect": "2", "se": 0.1}, {"effect": "0.5", "se": 0.1}],
                scale,
                "fixed",
            )
            self.assertAlmostEqual(fit["estimate"], 1)
            self.assertAlmostEqual(fit["low"] * fit["high"], 1)
            self.assertAlmostEqual(fit["se"], 0.1 / math.sqrt(2))
        for scale in ("MD", "IV", "SMD", "RD"):
            fit = pool(
                [{"effect": -0.25, "se": 0.1}, {"effect": 0.25, "se": 0.2}],
                scale,
                "fixed",
            )
            self.assertAlmostEqual(fit["estimate"], -0.15)
            self.assertAlmostEqual(fit["weights"][0], 80)

    def test_reject_ambiguities(self):
        a = {"a": 1, "n1": 3, "c": 2, "n0": 4}
        e = {"effect": 1, "se": 0.2}
        for rows, measure, method in [
            ([], "IV", "fixed"),
            ([a], "HR", "MH"),
            ([a], "RR", "DL"),
            ([e], "IV", "MH"),
            ([a, e], "RR", "fixed"),
            ([e], "RR", "unknown"),
            ([{"effect": 1.1, "se": 0.2}], "RD", "fixed"),
        ]:
            with self.assertRaises(ValueError):
                pool(rows, measure, method)

    def test_variance_boundary(self):
        for method in ("DL", "REML", "PM"):
            self.assertEqual(
                pool([{"effect": 0.2, "se": 0.3}] * 5, "MD", method)["tau2"], 0
            )
            fit = pool(
                [{"effect": 2, "se": 0.5}, {"effect": -2, "se": 0.5}], "IV", method
            )
            self.assertAlmostEqual(fit["tau2"], 7.75)
            self.assertAlmostEqual(fit["se"], 2)
            self.assertAlmostEqual(fit["Q"], 32)
            self.assertAlmostEqual(fit["I2"], 96.875)

    def test_mh_single_interior(self):
        # Each MH estimator reduces to the single-arm-pair estimate and its Wald SE.
        row = {"a": 4, "n1": 15, "c": 6, "n0": 30}
        for measure in ("RR", "OR", "RD"):
            a = pool([row], measure, "fixed")
            b = pool([row], measure, "MH")
            for field in ("estimate", "se", "low", "high"):
                self.assertAlmostEqual(a[field], b[field])

    def test_mh_swap(self):
        rows = [
            {"a": 0, "n1": 20, "c": 8, "n0": 29},
            {"a": 4, "n1": 23, "c": 0, "n0": 30},
            {"a": 5, "n1": 28, "c": 6, "n0": 15},
        ]
        opposite = [
            {"a": r["c"], "n1": r["n0"], "c": r["a"], "n0": r["n1"]} for r in rows
        ]
        for measure in ("OR", "RR", "RD"):
            x, y = [pool(rs, measure, "MH") for rs in [rows, opposite]]
            self.assertAlmostEqual(x["se"], y["se"])
            self.assertAlmostEqual(
                x["low"] + y["high"] if measure == "RD" else x["low"] * y["high"],
                0 if measure == "RD" else 1,
            )
            self.assertTrue(x["notes"])
            with self.assertRaises(ValueError):
                pool(rows, measure, "fixed")

    def test_uninformative(self):
        for a, c in [(0, 0), (10, 15), (5, 0)]:
            with self.assertRaises(ValueError):
                pool([{"a": a, "n1": 10, "c": c, "n0": 15}], "RR", "MH")


if __name__ == "__main__":
    unittest.main()
