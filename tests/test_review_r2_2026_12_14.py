"""Reproduction tests for review r2 (2026-12-14): 13 issues that let
a PASS hide dropped loads / unevaluated combinations, plus import
and app defects. Each test names its issue number."""
import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from industrial_review_agent.engine_port import (
    default_combinations, design, design_flexure, normalize, weights_kn)
from industrial_review_agent.project_files import read_project_files, review

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = json.loads((ROOT / "examples" / "regression.json")
                     .read_text(encoding="utf-8"))


def passing():
    raw = copy.deepcopy(EXAMPLE)
    raw.update(settlementVerifiedByEngineer=True,
               settlementVerificationRef="test ref",
               groundwaterVerifiedByEngineer=True,
               groundwaterVerificationRef="test ref")
    return raw


def check(result, cid):
    return next(c for c in result.checks if c.id == cid)


def zero():
    return {k: 0.0 for k in ("fx", "fy", "fz", "mx", "my", "mz")}


class StructuralTest(unittest.TestCase):
    def test_01_ll_dropped_from_all_combinations(self):
        raw = passing()
        combos = default_combinations()
        for c in combos:
            c["factors"].pop("LL", None)
        raw["combinations"] = combos
        r, _ = design(raw)
        self.assertEqual(check(r, "coverage").status, "NOT_VERIFIED")
        self.assertNotEqual(r.overall, "PASS")

    def test_01_zero_factor_is_not_coverage(self):
        raw = passing()
        raw["loads"]["WL1"] = dict(zero(), fx=50.0, fy=-40.0, mz=150.0)
        combos = default_combinations()
        combos.append({"id": "SLS W0", "level": "SLS",
                       "factors": {"DL": 1.0, "WL1": 0.0}})
        raw["combinations"] = combos
        r, _ = design(raw)
        self.assertEqual(check(r, "coverage").status, "NOT_VERIFIED")
        self.assertIn("WL1", check(r, "coverage").reason)

    def test_02_uls_uplift_not_dropped_from_envelope(self):
        raw = passing(); raw["mode"] = "MANUAL"
        raw["loads"]["WL1"] = dict(zero(), fy=-900.0)
        combos = default_combinations()
        combos += [
            {"id": "SLS D+0.6W", "level": "SLS",
             "factors": {"DL": 1.0, "CL": 1.0, "WL1": 0.6}},
            {"id": "ULS 0.9D+W", "level": "ULS",
             "factors": {"DL": 0.9, "CL": 0.9, "WL1": 1.0}}]
        raw["combinations"] = combos
        r, _ = design(raw)
        self.assertEqual(check(r, "ulsEnvelope").status, "FAIL")
        self.assertEqual(r.overall, "FAIL")

    def test_02_uls_overturning_not_dropped(self):
        raw = passing(); raw["mode"] = "MANUAL"
        raw["loads"]["WL1"] = dict(zero(), mz=4000.0)
        combos = default_combinations()
        combos += [
            {"id": "SLS D+0.6W", "level": "SLS",
             "factors": {"DL": 1.0, "CL": 1.0, "WL1": 0.6}},
            {"id": "ULS 0.9D+W", "level": "ULS",
             "factors": {"DL": 0.9, "CL": 0.9, "WL1": 1.0}}]
        raw["combinations"] = combos
        r, _ = design(raw)
        self.assertIn(check(r, "ulsEnvelope").status,
                      ("FAIL", "NOT_VERIFIED"))
        self.assertNotEqual(r.overall, "PASS")

    def test_03_torsion_in_uls_only(self):
        raw = passing(); raw["mode"] = "MANUAL"
        raw["loads"]["WL1"] = dict(zero(), my=-400.0)
        combos = default_combinations()
        combos += [
            {"id": "SLS D", "level": "SLS", "factors": {"DL": 1.0}},
            {"id": "ULS D+W", "level": "ULS",
             "factors": {"DL": 1.2, "WL1": 1.0}}]
        raw["combinations"] = combos
        r, _ = design(raw)
        self.assertEqual(check(r, "torsion").status, "NOT_VERIFIED")
        self.assertNotEqual(r.overall, "PASS")

    def test_04_weights_take_dead_factor(self):
        raw = passing()
        p, _ = normalize(raw)
        combo = {"id": "0.6D+W", "level": "SLS",
                 "factors": {"DL": 0.6, "WL1": 1.0}}
        w_full = weights_kn(p, 2.5, 2.5, 0.5, None)
        self.assertAlmostEqual(weights_kn(p, 2.5, 2.5, 0.5, combo),
                               0.6 * w_full, places=6)

    def test_05_punching_moment_about_pedestal_centre(self):
        # Centric load on an eccentric pedestal: unbalanced moment
        # about the pedestal centre is zero; the old footing-centre
        # moment invented a large punching stress.
        raw = passing()
        raw.update(mode="MANUAL", bMm=4000.0, lMm=4000.0, hMm=600.0,
                   pedestalOffsetXMm=800.0)
        r, _ = design(raw)
        self.assertEqual(check(r, "punching").status, "PASS")
        self.assertLess(check(r, "punching").demand, 0.7)

    def test_06_flexure_phi_not_fixed_at_0_9(self):
        p = {"fcMpa": 30.0, "fyMpa": 410.0, "coverMm": 75.0,
             "lambdaConcrete": 1.0}
        r = design_flexure(p, mu=3000.0, width_mm=2500.0, d_mm=417.0,
                           h_mm=500.0, cantilever_mm=3000.0,
                           direction="X", dia_mm=16.0)
        self.assertLess(r["phi"], 0.9)
        self.assertLess(r["phiMnKnM"], 3000.0)
        self.assertEqual(r["status"], "FAIL")  # never a false PASS
        r2 = design_flexure(p, mu=2000.0, width_mm=2500.0, d_mm=700.0,
                            h_mm=800.0, cantilever_mm=3000.0,
                            direction="X", dia_mm=32.0)
        if r2["status"] == "PASS":
            self.assertGreaterEqual(r2["phiMnKnM"], 2000.0)


class ImportTest(unittest.TestCase):
    def _files(self, files):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        paths = []
        for name, text in files.items():
            fp = Path(td.name) / name
            fp.write_text(text, encoding="utf-8")
            paths.append(str(fp))
        return paths

    def test_07_blank_load_never_disappears(self):
        raw = passing()
        raw["loads"]["LL"]["fy"] = None
        paths = self._files({"a.json": json.dumps(raw), "b.txt": ""})
        overall, result, data = review(paths)
        self.assertNotEqual(overall, "PASS")
        self.assertTrue(any("LL.fy" in g for g in data.gaps))
        self.assertIsNone(data.raw["loads"]["LL"]["fy"])

    def test_07_blank_csv_row_is_missing(self):
        paths = self._files({
            "loads.csv": "case,fx,fy,fz,mx,my,mz\n"
                         "DL,0,500,0,0,0,0\nLL,,,,,,\n"})
        data = read_project_files(paths)
        self.assertIsNone(data.raw["loads"]["LL"]["fy"])
        self.assertTrue(any("LL.fy" in g for g in data.gaps))

    def test_08_pressure_basis_conflict_both_orders(self):
        a = json.dumps({"pressureBasis": "NET", "qaKpa": 170})
        b = json.dumps({"pressureBasis": "GROSS", "qaKpa": 170})
        for files in ({"a.json": a, "b.json": b},
                      {"a.json": b, "b.json": a}):
            data = read_project_files(self._files(files))
            self.assertTrue(any("pressureBasis" in c
                                for c in data.conflicts), files)

    def test_08_combinations_and_attestation_conflicts(self):
        a = json.dumps({"combinations": [{"id": "A", "level": "SLS",
                                          "factors": {"DL": 1}}],
                        "allowPartialContact": True,
                        "settlementVerifiedByEngineer": True})
        b = json.dumps({"combinations": [{"id": "B", "level": "SLS",
                                          "factors": {"DL": 1}}],
                        "allowPartialContact": False,
                        "settlementVerifiedByEngineer": False})
        data = read_project_files(self._files({"a.json": a, "b.json": b}))
        for fld in ("combinations", "allowPartialContact",
                    "settlementVerifiedByEngineer"):
            self.assertTrue(any(fld in c for c in data.conflicts), fld)

    def test_09_units_and_number_formats(self):
        paths = self._files({"spec.txt":
                             "pedestalOffsetXMm = 0.5 m\n"
                             "qa = 17 t/m²\n"
                             "DL Fy=1,000\n"
                             "LL Fy=1e3\n"})
        data = read_project_files(paths)
        self.assertEqual(data.raw["pedestalOffsetXMm"], 500.0)
        self.assertAlmostEqual(data.raw["qaKpa"], 17 * 9.80665, places=4)
        self.assertEqual(data.raw["loads"]["DL"]["fy"], 1000.0)
        self.assertEqual(data.raw["loads"]["LL"]["fy"], 1000.0)


class AppAndRobustnessTest(unittest.TestCase):
    def test_10_11_12_app_import_and_stale_guards(self):
        for name in ("footing-design-pro-desktop.html",
                     "footing-design-pro-mobile.html", "index.html"):
            html = (ROOT / "validation-evidence" / name).read_text(
                encoding="utf-8")
            self.assertIn("_missingCore", html, name)
            self.assertIn("_unknownLoads", html, name)
            self.assertIn("if(staleFlag) markStale()", html, name)
        mobile = (ROOT / "validation-evidence"
                  / "footing-design-pro-mobile.html").read_text(
                      encoding="utf-8")
        for fld in ("includeSelfWeight", "centralWeightKn",
                    "effectiveDepthMm", "loadPointXMm"):
            self.assertIn(fld, mobile.split("function gatherRaw")[1]
                          .split("function fmt")[0], fld)
        self.assertIn("flushHeavy(); window.print()",
                      mobile)

    def test_12_13_js_type_discipline(self):
        script = """
const E=require('./validation-evidence/engine.js');
const base=require('./examples/regression.json');
function run(mut){const r=JSON.parse(JSON.stringify(base));mut(r);
  return E.design(r)[0];}
let out={};
out.nullFactor=run(r=>{r.combinations=[{id:'S',level:'SLS',factors:{DL:1,LL:null}},
 {id:'U',level:'ULS',factors:{DL:1.2,LL:1.6}}];}).overall;
out.stringFalse=run(r=>{r.combinations=[{id:'S',level:'SLS',atBase:'false',factors:{DL:1,LL:1}},
 {id:'U',level:'ULS',factors:{DL:1.2,LL:1.6}}];}).overall;
out.nullQa=run(r=>{r.qaKpa=null;}).overall;
out.numericCase=run(r=>{r.loads.DL=5;}).overall;
out.negStep=run(r=>{r.mode='AUTO';r.autoStepMm=-100;}).overall;
out.rootList=E.design([1,2])[0].overall;
console.log(JSON.stringify(out));"""
        proc = subprocess.run(["node", "-e", script], cwd=ROOT,
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        for k, v in out.items():
            self.assertEqual(v, "NOT_VERIFIED", k)

    def test_13_python_invalid_inputs_never_crash_or_pass(self):
        cases = []
        r = passing(); r["qaKpa"] = None; cases.append(r)
        r = passing(); r["loads"]["DL"] = 5; cases.append(r)
        r = passing(); r["mode"] = "AUTO"; r["autoStepMm"] = -100
        cases.append(r)
        r = passing()
        r["combinations"] = [{"id": "S", "level": "SLS", "atBase": "false",
                              "factors": {"DL": 1, "LL": 1}},
                             {"id": "U", "level": "ULS",
                              "factors": {"DL": 1.2, "LL": 1.6}}]
        cases.append(r)
        for raw in cases:
            self.assertEqual(design(raw)[0].overall, "NOT_VERIFIED")
        self.assertEqual(design([1, 2])[0].overall, "NOT_VERIFIED")

    def test_13_cli_json_is_strict(self):
        with tempfile.TemporaryDirectory() as td:
            fp = Path(td) / "bad.json"
            raw = passing(); raw["bMm"] = "abc"
            fp.write_text(json.dumps(raw), encoding="utf-8")
            proc = subprocess.run(
                ["python3", "-m", "industrial_review_agent",
                 str(fp), "--json"], cwd=ROOT, capture_output=True,
                text=True, timeout=60)
            self.assertNotIn("NaN", proc.stdout)
            json.loads(proc.stdout)  # strict-parseable
            fp.write_text("[1,2,3]", encoding="utf-8")
            proc = subprocess.run(
                ["python3", "-m", "industrial_review_agent", str(fp)],
                cwd=ROOT, capture_output=True, text=True, timeout=60)
            self.assertIn(proc.returncode, (0, 1), proc.stderr)
            self.assertNotIn("Traceback", proc.stderr)


if __name__ == "__main__":
    unittest.main()
