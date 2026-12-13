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
        # Computed checks PASS, but settlement/groundwater are not
        # performed by the engine and nothing attests them externally,
        # so Overall must not read as a complete PASS (owner review
        # 2026-12-12).
        self.assertEqual(result.computed_overall, "PASS")
        self.assertEqual(result.overall, "NOT_VERIFIED")
        self.assertEqual(result.not_performed,
                         ["Settlement", "Groundwater"])
        self.assertEqual(check(result, "settlement").status,
                         "NOT_VERIFIED")
        self.assertEqual(check(result, "groundwater").status,
                         "NOT_VERIFIED")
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
                   loads={"DL": {"fx": 0, "fy": -5000.0, "fz": 0, "mx": 0, "my": 0, "mz": 0}}, clConfirmedDeadType=True)
        result, _ = design(raw)
        self.assertEqual(check(result, "uplift").status, "FAIL")


if __name__ == "__main__":
    unittest.main()


class WarehouseWindTest(unittest.TestCase):
    def test_wind_example_stability_checks(self):
        # Validation-pack axes (Y down, Mbase=M+r×F): WL1 Fx=+55, Mz=+180 add
        # at the base, so qmax 135.70 -> 145.83 kPa and top steel is
        # NOT_VERIFIED (0.9D+W partial contact); bearing/sliding/overturning pass.
        raw = json.loads((Path(__file__).parent.parent / "examples"
                          / "warehouse-wind.json").read_text(encoding="utf-8"))
        result, gaps = design(raw)
        self.assertEqual(gaps, [])
        self.assertEqual(result.overall, "NOT_VERIFIED")
        self.assertEqual(check(result, "topSteel").status, "NOT_VERIFIED")
        self.assertEqual((result.b_mm, result.l_mm), (2600.0, 2600.0))  # MANUAL kept
        self.assertEqual(check(result, "sliding").status, "PASS")
        self.assertEqual(check(result, "overturning").status, "PASS")
        self.assertAlmostEqual(check(result, "bearing").demand, 145.83, delta=0.5)


class CliTest(unittest.TestCase):
    def test_demo_and_friendly_errors(self):
        from industrial_review_agent.__main__ import main
        self.assertEqual(main(["--demo"]), 0)
        self.assertEqual(main(["does-not-exist.json"]), 2)


class ValidationPackTest(unittest.TestCase):
    """Spot cases from Footing_Design_Pro_Competition_Validation.md."""

    def _case(self, loads, combos, **kw):
        raw = copy.deepcopy(EXAMPLE)
        raw.update(mode="MANUAL", bMm=3000.0, lMm=2400.0, hMm=500.0,
                   foundingDepthMm=500.0, loads=loads, combinations=combos, **kw)
        return design(raw)[0]

    def test_st01_partial_contact_qmax_200_fails(self):
        r = self._case(
            {"DL": {"fx": 0, "fy": 540, "fz": 0, "mx": 0, "my": 0, "mz": 405}},
            [{"id": "PRE", "level": "SLS", "factors": {"DL": 1},
              "atBase": True, "includeWeights": False}],
            qaKpa=190.0, allowPartialContact=True)
        self.assertAlmostEqual(check(r, "bearing").demand, 200.0, delta=0.05)
        self.assertEqual(check(r, "bearing").status, "FAIL")

    def test_st03_uplift_no_abs_pressure(self):
        r = self._case(
            {"WL1": {"fx": 0, "fy": -250, "fz": 0, "mx": 0, "my": 0, "mz": 0}},
            [{"id": "W", "level": "SLS", "factors": {"WL1": 1}, "atBase": True}],
            includeSelfWeight=False, includeBackfill=False, centralWeightKn=180.0)
        self.assertEqual(check(r, "uplift").status, "FAIL")
        self.assertEqual(check(r, "bearing").status, "NOT_VERIFIED")

    def test_missing_component_is_not_zero(self):
        r = self._case(
            {"DL": {"fx": 0, "fy": 480, "fz": 0, "mx": 0, "my": 0, "mz": 0},
             "LL": {"fx": 0, "fz": 0, "mx": 0, "my": 0, "mz": 0}},
            [{"id": "SLS", "level": "SLS", "factors": {"DL": 1, "LL": 1}}])
        self.assertEqual(r.overall, "NOT_VERIFIED")
        self.assertEqual(check(r, "inputCompleteness").status, "NOT_VERIFIED")


class ShearAndFinalBarDepthTest(unittest.TestCase):
    """Owner reviews 2026-12-12: one-way shear uses ACI 318-19
    Table 22.5.5.1(c) rho_w form (no shear reinforcement), and
    barDiaXMm/ZMm are the footing BOTTOM bar diameters: the engine
    must provide exactly the specified diameter (input Ø16 ->
    provided Ø16), never silently substitute Ø12."""

    def test_sample_shear_capacities_and_depths(self):
        result, gaps = design(copy.deepcopy(EXAMPLE))
        self.assertEqual(result.computed_overall, "PASS")
        self.assertEqual(result.overall, "NOT_VERIFIED")  # sett./GW open
        sx, sz = check(result, "shearX"), check(result, "shearZ")
        # rho_min=0.0018*420/410=0.001844 (ACI 24.4.3.2, review
        # 2026-12-14) -> X needs 2443 mm2, so 13Ø16 As=2614,
        # bw=2650, d=417, rho=0.00237,
        # lambda_s=sqrt(2/(1+417/250))=0.866 (22.5.5.1.3, applied
        # conservatively although 13.2.6.2 permits neglecting it):
        # phiVc=0.75*0.66*0.866*rho^(1/3)*sqrt(30)*2650*417/1000
        #      = 345.6 kN (61%)
        # Z 11Ø16 As=2212, bw=2250, d=401, rho=0.00245,
        # lambda_s=0.876 -> 289.1 kN vs 280.4 demand = 97%, still PASS
        self.assertAlmostEqual(sx.capacity, 345.6, delta=1.0)
        self.assertAlmostEqual(sz.capacity, 289.1, delta=1.0)
        self.assertAlmostEqual(sz.demand, 280.4, delta=1.0)
        self.assertLess(sz.demand / sz.capacity, 1.0)
        self.assertGreater(sz.demand / sz.capacity, 0.90)
        self.assertIn("22.5.5.1(c)", sx.reason)
        self.assertIn("λs=0.866", sx.reason)
        self.assertIn("λs=0.876", sz.reason)
        # Punching Table 22.6.5.2 also carries lambda_s (d=409 ->
        # 0.871): phi_vc = 1.36*0.871 = 1.18 MPa, use ~49%
        pu = check(result, "punching")
        self.assertAlmostEqual(pu.capacity, 1.18, delta=0.02)
        self.assertIn("λs=0.871", pu.reason)
        self.assertNotIn("0.17λ", sx.reason)
        depths = {r["direction"]: r["effectiveDepthMm"]
                  for r in result.reinforcement}
        self.assertEqual(depths, {"X": 417.0, "Z": 401.0})
        self.assertTrue(all(r["barDiaMm"] == 16.0
                            for r in result.reinforcement))
        counts = {r["direction"]: r["barCount"]
                  for r in result.reinforcement}
        self.assertEqual(counts, {"X": 13, "Z": 11})

    def test_specified_diameter_is_used_not_substituted(self):
        raw = copy.deepcopy(EXAMPLE)
        raw["barDiaXMm"] = raw["barDiaZMm"] = 20.0
        result, _ = design(raw)
        self.assertTrue(all(r["barDiaMm"] == 20.0
                            for r in result.reinforcement))
        # psi_s = 1.0 above 19 mm (ACI 318-19 §25.4.2)
        self.assertTrue(all(r["psiS"] == 1.0
                            for r in result.reinforcement))

    def test_development_length_includes_psi_s(self):
        # Owner review 2026-12-12: Ø16, fy=420, f'c=30, cover 75.
        # Without psi_s ld was 446.14 mm; psi_s=0.8 (db<=19) -> ~357 mm.
        from industrial_review_agent.engine_port import design_flexure
        p = {"fcMpa": 30.0, "fyMpa": 420.0, "coverMm": 75.0,
             "lambdaConcrete": 1.0}
        r = design_flexure(p, mu=200.0, width_mm=2650.0, d_mm=417.0,
                           h_mm=500.0, cantilever_mm=800.0,
                           direction="X", dia_mm=16.0)
        self.assertEqual(r["psiS"], 0.8)
        self.assertAlmostEqual(r["developmentLengthMm"], 356.9, delta=0.5)
        # sample report check carries the factor in its reason
        result, _ = design(copy.deepcopy(EXAMPLE))
        anch = check(result, "anchorageX")
        self.assertIn("ψs=0.8", anch.reason)
        self.assertAlmostEqual(anch.demand, 348.4, delta=0.5)  # fy=410


class SettlementGroundwaterTest(unittest.TestCase):
    """Computed PASS is separated from checks not performed."""

    def test_attested_with_reference_closes_overall_pass(self):
        raw = copy.deepcopy(EXAMPLE)
        raw.update(settlementVerifiedByEngineer=True,
                   settlementVerificationRef="Geotech report GT-1 §5",
                   groundwaterVerifiedByEngineer=True,
                   groundwaterVerificationRef="Geotech report GT-1 §3")
        result, _ = design(raw)
        self.assertEqual(result.computed_overall, "PASS")
        self.assertEqual(result.not_performed, [])
        self.assertEqual(result.overall, "PASS")
        self.assertIn("GT-1", check(result, "settlement").reason)

    def test_attestation_without_reference_stays_not_verified(self):
        raw = copy.deepcopy(EXAMPLE)
        raw.update(settlementVerifiedByEngineer=True,
                   groundwaterVerifiedByEngineer=True)
        result, _ = design(raw)
        self.assertEqual(result.overall, "NOT_VERIFIED")
        self.assertEqual(result.not_performed,
                         ["Settlement", "Groundwater"])

    def test_report_wording_separates_verdicts(self):
        from industrial_review_agent.__main__ import render
        result, gaps = design(copy.deepcopy(EXAMPLE))
        report = render("regression", result, gaps)
        # Single headline, no repetition (owner review 2026-12-12)
        self.assertIn("**Overall: NOT_VERIFIED (2 checks not performed)**"
                      " · computed: 10 PASS / 3 NA"
                      " · 2250×2650×500 mm", report)
        self.assertNotIn("computed checks: PASS", report)
        # Missing inputs must not hide settlement/groundwater
        self.assertIn("- none for computed checks", report)
        self.assertIn("- settlement: no soil profile / compressibility"
                      " / settlement limit", report)
        self.assertIn("- groundwater: no groundwater table depth", report)
        self.assertIn("## Checks not performed by this engine", report)
        self.assertNotIn("**Overall: PASS**", report)


class MarginWarningTest(unittest.TestCase):
    """Any check at >= 90% utilization must carry an explicit
    minimal-margin warning in the report, never a plain PASS."""

    def _c(self, cid, title, status, demand, capacity, unit="kN"):
        return {"id": cid, "title": title, "status": status,
                "demand": demand, "capacity": capacity, "unit": unit}

    def test_threshold_and_wording(self):
        from industrial_review_agent.__main__ import margin_warnings
        checks = [
            self._c("shearZ", "One-way shear Z", "PASS", 280.36, 289.06),
            self._c("shearX", "One-way shear X", "PASS", 89.0, 100.0),
            self._c("bearing", "Soil bearing (GROSS)", "PASS", 90.0, 100.0,
                    unit="kPa"),
            self._c("sliding", "Sliding", "PASS", 1.60, 1.50, unit="FS"),
            self._c("uplift", "Uplift / contact", "PASS", 80.03, 0,
                    unit="kPa"),
            self._c("topSteel", "Top reinforcement", "NA", 99.0, 100.0),
        ]
        w = margin_warnings(checks)
        # shear Z 97%, bearing exactly 90%, sliding FS ratio 1.5/1.6=94%;
        # 89% shear X, sign-condition uplift and NA stay silent.
        self.assertEqual(len(w), 3)
        self.assertIn("One-way shear Z utilization 97% — technically PASS "
                      "but with minimal margin. Engineer may consider "
                      "increasing bw or h for robustness.", w[0])
        self.assertIn("Soil bearing (GROSS) utilization 90%", w[1])
        self.assertIn("plan dimensions", w[1])
        self.assertIn("Sliding utilization 94%", w[2])

    def test_fail_above_90_not_called_pass(self):
        from industrial_review_agent.__main__ import margin_warnings
        w = margin_warnings([self._c("bearing", "Soil bearing (GROSS)",
                                     "FAIL", 120.0, 100.0, unit="kPa")])
        self.assertEqual(len(w), 1)
        self.assertIn("utilization 120% — FAIL", w[0])
        self.assertNotIn("technically PASS", w[0])

    def test_reports_carry_warnings(self):
        from industrial_review_agent.__main__ import render
        result, gaps = design(copy.deepcopy(EXAMPLE))
        report = render("regression", result, gaps)
        self.assertIn("## High-utilization warnings (≥ 90%)", report)
        self.assertIn("One-way shear Z utilization 97%", report)
        self.assertIn("Soil bearing (GROSS) utilization 97%", report)
        raw = json.loads((Path(__file__).parent.parent / "examples"
                          / "warehouse-wind.json").read_text(encoding="utf-8"))
        wresult, wgaps = design(raw)
        wreport = render("warehouse", wresult, wgaps)
        self.assertIn("## High-utilization warnings (≥ 90%)\n- none",
                      wreport)
