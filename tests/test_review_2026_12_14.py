"""Regression tests for the external review of 2026-12-14:
Windows cp1252 console crash, non-numeric JSON crash, cb spacing
term (ACI 25.4.2.3), rho_min by fy (ACI 24.4.3.2), biaxial
overturning FS, and the web quick-check wording."""
import copy
import json
import math
import os
import subprocess
import sys
import unittest
from pathlib import Path

from industrial_review_agent.engine_port import design, design_flexure

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = json.loads((ROOT / "examples" / "regression.json")
                     .read_text(encoding="utf-8"))


def check(result, cid):
    return next(c for c in result.checks if c.id == cid)


class InvalidNumericTest(unittest.TestCase):
    def test_abc_dimension_is_not_verified_not_crash(self):
        raw = copy.deepcopy(EXAMPLE)
        raw["bMm"] = "abc"
        result, _ = design(raw)
        self.assertEqual(result.overall, "NOT_VERIFIED")
        self.assertIn("bMm", check(result, "input").reason)

    def test_abc_load_component_is_not_verified_not_crash(self):
        raw = copy.deepcopy(EXAMPLE)
        raw["loads"]["DL"]["fy"] = "abc"
        result, _ = design(raw)
        self.assertEqual(result.overall, "NOT_VERIFIED")
        self.assertIn("DL.fy", check(result, "input").reason)

    def test_abc_combination_factor_and_non_object(self):
        raw = copy.deepcopy(EXAMPLE)
        raw["combinations"] = [{"id": "X", "level": "SLS",
                                "factors": {"DL": "abc"}}]
        self.assertEqual(design(raw)[0].overall, "NOT_VERIFIED")
        self.assertEqual(design("abc")[0].overall, "NOT_VERIFIED")
        self.assertEqual(design({"bMm": True})[0].overall,
                         "NOT_VERIFIED")

    def test_numeric_string_is_accepted(self):
        raw = copy.deepcopy(EXAMPLE)
        raw["qaKpa"] = "170"
        result, _ = design(raw)
        self.assertNotIn("input", [c.id for c in result.checks])


class WindowsEncodingTest(unittest.TestCase):
    def test_demo_survives_cp1252_stdout(self):
        env = dict(os.environ, PYTHONIOENCODING="cp1252")
        for args in (["--demo"],
                     ["examples/warehouse-wind.json", "--summary"],
                     ["examples/regression.json"]):
            proc = subprocess.run(
                [sys.executable, "-m", "industrial_review_agent", *args],
                cwd=ROOT, env=env, capture_output=True, timeout=120)
            self.assertNotIn(b"UnicodeEncodeError", proc.stderr)
            self.assertIn(proc.returncode, (0, 1), proc.stderr.decode(
                "utf-8", "replace"))


class EngineeringNotesTest(unittest.TestCase):
    def test_cb_uses_half_spacing_when_spacing_governs(self):
        # Narrow width + heavy steel -> tight spacing; cb must be
        # spacing/2 (ACI 25.4.2.3), not cover+db/2.
        p = {"fcMpa": 30.0, "fyMpa": 420.0, "coverMm": 75.0,
             "lambdaConcrete": 1.0}
        r = design_flexure(p, mu=900.0, width_mm=1500.0, d_mm=417.0,
                           h_mm=500.0, cantilever_mm=2000.0,
                           direction="X", dia_mm=16.0)
        self.assertLess(r["spacingMm"] / 2, 75.0 + 8.0)
        self.assertAlmostEqual(r["cbMm"], r["spacingMm"] / 2, places=6)
        ld_cover_only = max(300.0, 0.8 * 420.0
                            / (1.1 * math.sqrt(30.0)) * 16.0
                            / min(2.5, 83.0 / 16.0))
        self.assertGreater(r["developmentLengthMm"], ld_cover_only)

    def test_rho_min_scales_with_fy(self):
        base = {"fcMpa": 30.0, "coverMm": 75.0, "lambdaConcrete": 1.0}
        r410 = design_flexure({**base, "fyMpa": 410.0}, mu=1.0,
                              width_mm=2650.0, d_mm=417.0, h_mm=500.0,
                              cantilever_mm=800.0, direction="X",
                              dia_mm=16.0)
        self.assertAlmostEqual(r410["rhoMin"], 0.0018 * 420 / 410,
                               places=9)
        self.assertAlmostEqual(r410["asRequiredMm2"],
                               r410["rhoMin"] * 2650 * 500, delta=0.5)
        r600 = design_flexure({**base, "fyMpa": 600.0}, mu=1.0,
                              width_mm=2650.0, d_mm=417.0, h_mm=500.0,
                              cantilever_mm=800.0, direction="X",
                              dia_mm=16.0)
        self.assertAlmostEqual(r600["rhoMin"], 0.0014, places=9)

    def test_biaxial_overturning_fs_below_worst_axis(self):
        raw = copy.deepcopy(EXAMPLE)
        raw.update(mode="MANUAL", bMm=3000.0, lMm=2000.0, hMm=600.0,
                   allowPartialContact=True)
        # Equal biaxial eccentricity: resultant points at the corner;
        # edge distance = (1.5/cos45) and |e| = sqrt(2)*ex, so
        # FS_biaxial = FS_axis / ... strictly below worst-axis FS.
        for case in raw["loads"].values():
            for k in case:
                case[k] = 0.0
        raw["loads"]["DL"].update(fy=600.0, mx=300.0, mz=300.0)
        raw["loads"]["LL"].update(fy=0.0)
        result, _ = design(raw)
        over = check(result, "overturning")
        # ex=ez=300/(600+weights) approx; recompute from combo results
        sls = next(c for c in result.combination_results
                   if c["id"] == over.combination)
        ex, ez = abs(sls["ex"]), abs(sls["ez"])
        self.assertGreater(ex, 0)
        self.assertAlmostEqual(ex, ez, places=6)
        worst_axis = min(1.5 / ex, 1.0 / ez)
        self.assertLess(over.demand, worst_axis)
        e_mag = math.hypot(ex, ez)
        edge = min(1.5 / (ex / e_mag), 1.0 / (ez / e_mag))
        expected = edge / e_mag
        self.assertAlmostEqual(over.demand, expected, places=6)
        self.assertIn("biaxial", over.reason)


class WebWordingTest(unittest.TestCase):
    def test_quick_check_scope_is_explicit(self):
        html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Required fields for this quick check", html)
        self.assertNotIn("All required inputs present", html)


if __name__ == "__main__":
    unittest.main()

class TestReviewRound2(unittest.TestCase):
    def _run(self, mod):
        import copy, json
        from industrial_review_agent.engine_port import design
        from industrial_review_agent.__main__ import render
        base = json.load(open("examples/regression.json", encoding="utf-8"))
        base.update(mod)
        r, g = design(base)
        render("x", r, g)  # must not crash
        return r
    def test_combinations_string(self):
        self.assertEqual(self._run({"combinations": "abc"}).overall, "NOT_VERIFIED")
    def test_combination_missing_level(self):
        self.assertEqual(self._run({"combinations": [{"factors": {"DL": 1}}]}).overall, "NOT_VERIFIED")
    def test_effective_depth_abc(self):
        self.assertEqual(self._run({"effectiveDepthMm": "abc"}).overall, "NOT_VERIFIED")
    def test_auto_bounds_abc(self):
        self.assertEqual(self._run({"autoMaxMm": "abc", "mode": "AUTO"}).overall, "NOT_VERIFIED")
    def test_docs_page_matches_web(self):
        web = open("web/index.html", encoding="utf-8").read()
        docs = open("docs/index.html", encoding="utf-8").read()
        self.assertEqual(web, docs)
        self.assertNotIn("All required inputs present", docs)
    def test_regression_report_current(self):
        rep = open("reports/regression-report.md", encoding="utf-8").read()
        self.assertIn("13Ø16", rep); self.assertIn("345.62", rep)
