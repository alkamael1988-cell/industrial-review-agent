"""Behavioural regressions for the five remaining cases in the
r3 follow-up review (2026-12-14): zero density with weight enabled,
"LL: abc kN" vanishing, unsupported units ignored, empty TXT
verification refs, and invalid autoCriterion silently defaulting.
Tests execute the engines/importer; no source-text assertions."""
import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from industrial_review_agent.engine_port import design
from industrial_review_agent.project_files import read_project_files, review

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = json.loads((ROOT / "examples" / "regression.json")
                     .read_text(encoding="utf-8"))


def passing():
    raw = copy.deepcopy(EXAMPLE)
    raw.update(mode="MANUAL", settlementVerifiedByEngineer=True,
               settlementVerificationRef="test ref",
               groundwaterVerifiedByEngineer=True,
               groundwaterVerificationRef="test ref")
    return raw


def files(contents):
    with tempfile.TemporaryDirectory() as td:
        paths = []
        for rel, text in contents:
            fp = Path(td) / rel
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text(text, encoding="utf-8")
            paths.append(str(fp))
        return read_project_files(paths)


def run_node(script):
    proc = subprocess.run(["node", "-e", script], cwd=ROOT,
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout.strip().splitlines()[-1])


class ZeroDensityTest(unittest.TestCase):
    def test_01_zero_density_enabled_weight_python(self):
        for mut in ({"gammaConcreteKnM3": 0},
                    {"gammaSoilKnM3": 0},
                    {"gammaSoilKnM3": 0, "includeBackfill": False,
                     "pressureBasis": "NET"}):
            raw = passing(); raw.update(mut)
            r, _ = design(raw)
            self.assertEqual(r.overall, "NOT_VERIFIED", mut)
            self.assertNotEqual(r.computed_overall, "PASS", mut)

    def test_01_zero_density_disabled_weight_is_the_opt_out(self):
        raw = passing()
        raw.update(gammaConcreteKnM3=0, includeSelfWeight=False,
                   gammaSoilKnM3=0, includeBackfill=False)
        r, _ = design(raw)
        self.assertEqual(r.overall, "PASS")

    def test_01_zero_density_js(self):
        out = run_node("""
const E=require('./validation-evidence/engine.js');
const base=require('./examples/regression.json');
function run(mut){const r=JSON.parse(JSON.stringify(base));
 r.mode='MANUAL';r.settlementVerifiedByEngineer=true;
 r.settlementVerificationRef='x';r.groundwaterVerifiedByEngineer=true;
 r.groundwaterVerificationRef='x';mut(r);return E.design(r)[0].overall;}
console.log(JSON.stringify({
 conc:run(r=>r.gammaConcreteKnM3=0),
 soil:run(r=>r.gammaSoilKnM3=0),
 net:run(r=>{r.gammaSoilKnM3=0;r.includeBackfill=false;
             r.pressureBasis='NET';}),
 off:run(r=>{r.gammaConcreteKnM3=0;r.includeSelfWeight=false;
             r.gammaSoilKnM3=0;r.includeBackfill=false;})}));""")
        self.assertEqual(out, {"conc": "NOT_VERIFIED",
                               "soil": "NOT_VERIFIED",
                               "net": "NOT_VERIFIED", "off": "PASS"})


class ImportFollowupTest(unittest.TestCase):
    def test_02_load_with_unit_but_no_number_is_missing(self):
        for text in ("LL: abc kN\n", "LL: unknown kN\n",
                     "LL = abc kN\n"):
            data = files([("a.txt", text)])
            self.assertIsNone(data.raw["loads"]["LL"]["fy"], text)
            self.assertTrue(data.warnings, text)
            self.assertTrue(any(g.startswith("loads.LL.")
                                for g in data.gaps), text)
        # a prose heading still is not a load assignment
        data = files([("a.txt", "DL: dead load case\n")])
        self.assertNotIn("loads", data.raw)

    def test_02_cli_exit_nonzero_for_abc_kn(self):
        with tempfile.TemporaryDirectory() as td:
            fp = Path(td) / "a.txt"
            fp.write_text("LL: abc kN\n", encoding="utf-8")
            proc = subprocess.run(
                ["python3", "-m", "industrial_review_agent",
                 str(fp), "--summary"],
                cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("NOT_VERIFIED", proc.stdout)

    def test_03_unsupported_units_are_missing_not_mm(self):
        for text in ("pedestalOffsetXMm = 0.5 ft\n",
                     "pedestalOffsetXMm = 0.5 mXYZ\n",
                     "pedestalOffsetXMm = 0.5 in\n",
                     "qa = 170 psi\n"):
            data = files([("a.txt", text)])
            fld = {"qa": "qaKpa"}.get(text.split("=")[0].strip(),
                                 text.split("=")[0].strip())
            self.assertIsNone(data.raw[fld], text)
            self.assertTrue(data.warnings, text)
        data = files([("a.txt", "pedestalOffsetXMm = 0.5 metre\n")])
        self.assertEqual(data.raw["pedestalOffsetXMm"], 500.0)
        data = files([("a.txt", "qa = 170 kPa\ncover = 75 mm\n")])
        self.assertEqual(data.raw["qaKpa"], 170.0)
        self.assertEqual(data.raw["coverMm"], 75.0)

    def test_03_unsupported_units_dimensions_and_loads(self):
        data = files([("a.txt", "footing 2.6x2.6 ft\n")])
        self.assertIsNone(data.raw["bMm"])
        self.assertTrue(data.warnings)
        for text in ("DL: 325 ft\n", "DL Fy=325 ft\n"):
            data = files([("a.txt", text)])
            self.assertIsNone(data.raw["loads"]["DL"]["fy"], text)
        data = files([("a.txt", "DL Fy=325 kN Mx=10\n")])
        self.assertEqual(data.raw["loads"]["DL"]["fy"], 325.0)
        self.assertEqual(data.raw["loads"]["DL"]["mx"], 10.0)

    def test_04_empty_txt_ref_recorded_and_conflicts(self):
        for contents in (
                [("a.txt", "settlementVerificationRef = REF-1\n"),
                 ("b.txt", "settlementVerificationRef =\n")],
                [("a.txt", "settlementVerificationRef =\n"),
                 ("b.txt", "settlementVerificationRef = REF-1\n")]):
            data = files(contents)
            self.assertTrue(any("settlementVerificationRef" in c
                                for c in data.conflicts), contents)
        data = files([("a.txt", "groundwaterVerificationRef =\n")])
        self.assertEqual(data.raw["groundwaterVerificationRef"], "")
        self.assertIn(("groundwaterVerificationRef", ""),
                      [(e.field, e.value) for e in data.extracted])

    def test_04_empty_ref_blocks_overall_pass(self):
        # Full passing project + a later file emptying the ref:
        # conflict must downgrade the verdict, old ref not governing.
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "p.json"
            proj.write_text(json.dumps(passing()), encoding="utf-8")
            empty = Path(td) / "empty.txt"
            empty.write_text("settlementVerificationRef =\n",
                             encoding="utf-8")
            overall, _, data = review([str(proj), str(empty)])
        self.assertEqual(overall, "NOT_VERIFIED")
        self.assertTrue(data.conflicts)


class AutoCriterionTest(unittest.TestCase):
    def test_05_invalid_auto_criterion_python(self):
        for bad in ("garbage", {}, None, "", [], 0):
            raw = passing(); raw["autoCriterion"] = bad
            r, _ = design(raw)
            self.assertEqual(r.overall, "NOT_VERIFIED", repr(bad))
        for good in ("ALL_CHECKS", "BEARING_ONLY"):
            raw = passing(); raw["autoCriterion"] = good
            self.assertEqual(design(raw)[0].overall, "PASS", good)

    def test_05_invalid_auto_criterion_js_and_txt(self):
        out = run_node("""
const E=require('./validation-evidence/engine.js');
const base=require('./examples/regression.json');
function run(v){const r=JSON.parse(JSON.stringify(base));
 r.mode='AUTO';r.autoCriterion=v;const res=E.design(r)[0];return res.computedOverall||res.overall;}
console.log(JSON.stringify([run('garbage'),run({}),run(null),
 run('ALL_CHECKS')]));""")
        self.assertEqual(out[:3], ["NOT_VERIFIED"] * 3)
        self.assertIn(out[3], ("PASS", "FAIL", "NOT_VERIFIED"))
        self.assertNotEqual(out[3], "NOT_VERIFIED")
        data = files([("a.txt", "autoCriterion = garbage\n")])
        self.assertEqual(data.raw["autoCriterion"], "garbage")
        data = files([("a.txt", "autoCriterion =\n")])
        self.assertEqual(data.raw["autoCriterion"], "")

    def test_05_non_text_ref_is_invalid(self):
        for bad in ({}, [], 123, True):
            raw = passing(); raw["settlementVerificationRef"] = bad
            self.assertEqual(design(raw)[0].overall,
                             "NOT_VERIFIED", repr(bad))


if __name__ == "__main__":
    unittest.main()
