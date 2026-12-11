"""Tests for the Industrial Review Agent footing checks.

Run: python3 -m unittest discover -s tests -v
Expected values are anchored to the Kotlin Footing Design Pro engine
(18/18 unit tests; regression AUTO 2250x2650x500 mm, qmax ~165.3 kPa)
and to hand arithmetic stated in each test.
"""
import copy
import json
import unittest
from pathlib import Path

from industrial_review_agent.engine_port import design

EXAMPLE = json.loads(
    (Path(__file__).parent.parent / "examples" / "regression.json")
    .read_text(encoding="utf-8"))


def check(result, cid):
    return next(c for c in result.checks if c.id == cid)


class RegressionTest(unittest.TestCase):
    def test_gravity_service_sum_hand_calc(self):
        # DL + CL + LL = 325.133 + 30.641 + 508.356 = 864.130 kN (excl. weights)
        loads = EXAMPLE["loads"]
        total = loads["DL"]["fy"] + loads["CL"]["fy"] + loads["LL"]["fy"]
        self.assertAlmostEqual(total, 864.130, places=3)

    def test_auto_matches_kotlin_engine(self):
        result, gaps = design(copy.deepcopy(EXAMPLE))
        self.assertEqual(gaps, [])
        self.assertEqual(result.overall, "PASS")
        self.assertEqual((result.b_mm, result.l_mm, result.h_mm),
                         (2250, 2650, 500))
        bearing = check(result, "bearing")
        self.assertEqual(bearing.status, "PASS")
        self.assertAlmostEqual(bearing.demand, 165.29, delta=0.5)
        self.assertEqual(check(result, "sliding").status, "NA")


class SafetySemanticsTest(unittest.TestCase):
    def test_uncovered_wind_case_is_not_verified_never_pass(self):
        raw = copy.deepcopy(EXAMPLE)
        raw["loads"]["WL1"] = {"fx": 40.0, "fy": 0.0, "fz": 0.0,
                               "mx": 0.0, "my": 0.0, "mz": 120.0}
        result, _ = design(raw)
        self.assertEqual(check(result, "coverage").status, "NOT_VERIFIED")
        self.assertNotEqual(result.overall, "PASS")

    def test_unconfirmed_cl_is_not_verified(self):
        raw = copy.deepcopy(EXAMPLE)
        raw["clConfirmedDeadType"] = False
        result, _ = design(raw)
        self.assertEqual(check(result, "coverage").status, "NOT_VERIFIED")

    def test_missing_inputs_are_reported_as_gaps(self):
        result, gaps = design({"loads": {"DL": {"fy": 500.0}}})
        self.assertTrue(any("qaKpa" in g for g in gaps))
        self.assertTrue(any("bMm" in g for g in gaps))

    def test_invalid_geometry_not_verified(self):
        raw = copy.deepcopy(EXAMPLE)
        raw["mode"] = "MANUAL"
        raw["pedestalBMm"] = 9999.0
        result, _ = design(raw)
        self.assertEqual(result.overall, "NOT_VERIFIED")
        self.assertEqual(check(result, "input").status, "NOT_VERIFIED")

    def test_undersized_manual_footing_fails_bearing(self):
        raw = copy.deepcopy(EXAMPLE)
        raw.update(mode="MANUAL", bMm=1200.0, lMm=1200.0)
        result, _ = design(raw)
        self.assertEqual(check(result, "bearing").status, "FAIL")
        self.assertEqual(result.overall, "FAIL")
        # MANUAL must not silently resize
        self.assertEqual((result.b_mm, result.l_mm), (1200.0, 1200.0))

    def test_uplift_fails(self):
        raw = copy.deepcopy(EXAMPLE)
        raw.update(mode="MANUAL",
                   loads={"DL": {"fy": -5000.0}}, clConfirmedDeadType=True)
        result, _ = design(raw)
        self.assertEqual(check(result, "uplift").status, "FAIL")


if __name__ == "__main__":
    unittest.main()


class WarehouseWindTest(unittest.TestCase):
    def test_wind_example_passes_with_stability_checks(self):
        raw = json.loads((Path(__file__).parent.parent / "examples"
                          / "warehouse-wind.json").read_text(encoding="utf-8"))
        result, gaps = design(raw)
        self.assertEqual(gaps, [])
        self.assertEqual(result.overall, "PASS")
        self.assertEqual((result.b_mm, result.l_mm), (2600.0, 2600.0))  # MANUAL kept
        self.assertEqual(check(result, "sliding").status, "PASS")
        self.assertEqual(check(result, "overturning").status, "PASS")
        self.assertAlmostEqual(check(result, "bearing").demand, 135.70, delta=0.5)


class CliTest(unittest.TestCase):
    def test_demo_and_friendly_errors(self):
        from industrial_review_agent.__main__ import main
        self.assertEqual(main(["--demo"]), 0)
        self.assertEqual(main(["does-not-exist.json"]), 2)
