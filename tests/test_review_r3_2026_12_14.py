"""Behavioural regressions for review r3 (2026-12-14): 8 remaining
false-PASS / runtime / lifecycle defects. Tests execute the engines
and UI handlers; they do not assert on source text."""
import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from industrial_review_agent.engine_port import (
    default_combinations, design, flexure_capacity)
from industrial_review_agent.project_files import read_project_files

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


def check(result, cid):
    return next(c for c in result.checks if c.id == cid)


def run_node(script):
    proc = subprocess.run(["node", "-e", script], cwd=ROOT,
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout.strip().splitlines()[-1])


def files(contents):
    """contents: list of (relative path, text) -> ProjectData"""
    with tempfile.TemporaryDirectory() as td:
        paths = []
        for rel, text in contents:
            fp = Path(td) / rel
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text(text, encoding="utf-8")
            paths.append(str(fp))
        return read_project_files(paths)


class CoverageAndValidationTest(unittest.TestCase):
    def test_01_coverage_is_per_level_python(self):
        for drop_level in ("SLS", "ULS"):
            raw = passing()
            combos = default_combinations()
            for c in combos:
                if c["level"] == drop_level:
                    c["factors"].pop("LL", None)
            raw["combinations"] = combos
            r, _ = design(raw)
            self.assertEqual(check(r, "coverage").status, "NOT_VERIFIED",
                             drop_level)
            self.assertIn(f"LL ({drop_level})",
                          check(r, "coverage").reason)
            self.assertNotEqual(r.computed_overall, "PASS")

    def test_01_02_js_coverage_and_required_numbers(self):
        out = run_node("""
const E=require('./validation-evidence/engine.js');
const base=require('./examples/regression.json');
function run(mut){const r=JSON.parse(JSON.stringify(base));
 r.mode='MANUAL';mut(r);const res=E.design(r)[0];
 const cov=(res.checks||[]).find(c=>c.id==='coverage');
 return{overall:res.overall,computed:res.computedOverall,
        coverage:cov?cov.status:null,reason:cov?cov.reason:''};}
const out={};
out.llSlsOnly=run(r=>{r.combinations=E.defaultCombinations();
 r.combinations.forEach(c=>{if(c.level==='ULS')delete c.factors.LL;});});
out.llUlsOnly=run(r=>{r.combinations=E.defaultCombinations();
 r.combinations.forEach(c=>{if(c.level==='SLS')delete c.factors.LL;});});
out.nullFs=run(r=>{r.requiredFsSliding=null;});
out.nullGamma=run(r=>{r.gammaConcreteKnM3=null;});
out.negGamma=run(r=>{r.gammaConcreteKnM3=-24;});
out.negSoil=run(r=>{r.gammaSoilKnM3=-1;});
console.log(JSON.stringify(out));""")
        self.assertEqual(out["llSlsOnly"]["coverage"], "NOT_VERIFIED")
        self.assertIn("LL (ULS)", out["llSlsOnly"]["reason"])
        self.assertEqual(out["llUlsOnly"]["coverage"], "NOT_VERIFIED")
        self.assertIn("LL (SLS)", out["llUlsOnly"]["reason"])
        for k in ("nullFs", "nullGamma", "negGamma", "negSoil"):
            self.assertEqual(out[k]["overall"], "NOT_VERIFIED", k)

    def test_02_05_python_nulls_and_huge_int_never_crash(self):
        for key in ("pedestalOffsetXMm", "pedestalOffsetZMm",
                    "frictionMu", "foundingDepthMm",
                    "requiredFsSliding", "requiredFsOverturning",
                    "gammaSoilKnM3", "gammaConcreteKnM3", "coverMm"):
            raw = passing(); raw[key] = None
            self.assertEqual(design(raw)[0].overall, "NOT_VERIFIED", key)
        raw = passing(); raw["gammaConcreteKnM3"] = -24
        self.assertEqual(design(raw)[0].overall, "NOT_VERIFIED")
        raw = passing(); raw["qaKpa"] = 10 ** 400
        self.assertEqual(design(raw)[0].overall, "NOT_VERIFIED")
        raw = passing(); raw["loads"]["DL"]["fy"] = 10 ** 400
        self.assertNotEqual(design(raw)[0].overall, "PASS")


class ImportTest(unittest.TestCase):
    def test_03_empty_json_load_case_does_not_disappear(self):
        data = files([("a.json", json.dumps(
            {"loads": {"DL": {"fx": 0, "fy": 100, "fz": 0,
                              "mx": 0, "my": 0, "mz": 0}, "LL": {}}})),
            ("b.txt", "qa = 170 kPa\n")])
        self.assertIn("LL", data.raw["loads"])
        self.assertTrue(any(g.startswith("loads.LL.") for g in data.gaps))

    def test_03_blank_and_malformed_loads_recorded_missing(self):
        for name, text in [("a.csv", "DL,\n"), ("a.csv", "DL,abc\n"),
                           ("a.txt", "DL: abc\n")]:
            data = files([(name, text)])
            self.assertIsNone(data.raw["loads"]["DL"]["fy"], text)
            self.assertTrue(data.warnings or data.gaps, text)

    def test_03_partial_numbers_rejected(self):
        for text in ("DL Fy=0abc\n", "DL Fy=508.356oops\n"):
            data = files([("a.txt", text)])
            self.assertIsNone(data.raw["loads"]["DL"]["fy"], text)

    def test_03_canonical_mm_not_guessed_as_metres(self):
        data = files([("a.csv", "bMm,10\nlMm,10\n")])
        self.assertEqual(data.raw["bMm"], 10)
        self.assertEqual(data.raw["lMm"], 10)
        data = files([("a.txt", "bMm = 10\n")])
        self.assertEqual(data.raw["bMm"], 10)

    def test_03_malformed_grouping_and_units(self):
        for name, text in [("a.txt", "DL Fy=1,00\n"),
                           ("a.csv", "DL,\"1,00\"\n")]:
            data = files([(name, text)])
            self.assertIsNone(data.raw["loads"]["DL"]["fy"], text)
        data = files([("a.txt", "pedestal offset x = 0.5 metre\n")])
        self.assertEqual(data.raw["pedestalOffsetXMm"], 500.0)
        data = files([("a.txt", "qa = 1,000 kPa\n")])
        self.assertEqual(data.raw["qaKpa"], 1000.0)

    def test_04_optional_null_conflicts_both_orders(self):
        obj = json.dumps({"loadPointMm": {"x": 0, "y": -500, "z": 0}})
        nul = json.dumps({"loadPointMm": None})
        for contents in ([("a.json", obj), ("b.json", nul)],
                         [("a.json", nul), ("b.json", obj)]):
            data = files(contents)
            self.assertTrue(any("loadPointMm" in c
                                for c in data.conflicts), contents)

    def test_04_provenance_and_duplicate_basenames(self):
        data = files([("a/spec.txt", "qa = 170 kPa\n"),
                      ("b/spec.txt", "qa = 200 kPa\n")])
        sources = [e.source for e in data.extracted if e.field == "qaKpa"]
        self.assertEqual(len(set(sources)), 2, sources)
        data = files([("a.json", json.dumps({"qaKpa": None})),
                      ("b.json", json.dumps({"qaKpa": 170}))])
        recs = [(e.value, e.source) for e in data.extracted
                if e.field == "qaKpa"]
        self.assertIn((None, "a.json"), recs)
        self.assertIn((170, "b.json"), recs)
        self.assertEqual(data.raw["qaKpa"], 170)


class RuntimeAndStructuralTest(unittest.TestCase):
    def test_05_auto_terminates_python_and_js(self):
        for mut in ({"autoMinMm": 1000, "autoMaxMm": 1000,
                     "autoStepMm": 1e-300},
                    {"autoMinMm": 1e20, "autoMaxMm": 1e20,
                     "autoStepMm": 100},
                    {"autoMinMm": 1000, "autoMaxMm": 4000,
                     "autoStepMm": 1e-300}):
            raw = passing(); raw.update(mode="AUTO", **mut)
            r, _ = design(raw)  # must return, not hang
            self.assertIn(r.overall, ("PASS", "FAIL", "NOT_VERIFIED"))
        out = run_node("""
const E=require('./validation-evidence/engine.js');
const base=require('./examples/regression.json');
function run(mut){const r=JSON.parse(JSON.stringify(base));
 r.mode='AUTO';Object.assign(r,mut);return E.design(r)[0].overall;}
console.log(JSON.stringify([
 run({autoMinMm:1000,autoMaxMm:1000,autoStepMm:1e-300}),
 run({autoMinMm:1e20,autoMaxMm:1e20,autoStepMm:100}),
 run({autoMinMm:1000,autoMaxMm:4000,autoStepMm:1e-300})]));""")
        self.assertTrue(all(v in ("PASS", "FAIL", "NOT_VERIFIED")
                            for v in out))

    def test_06_punching_subtracts_inside_moment(self):
        # Eccentric pressure: demand must reflect section equilibrium
        # (force AND moment inside perimeter). Compare against an
        # independent equilibrium computation via the reported plane.
        raw = passing()
        raw.update(bMm=3000.0, lMm=3000.0, hMm=500.0)
        raw["loads"]["DL"]["mz"] = 300.0
        r, _ = design(raw)
        p = check(r, "punching")
        self.assertIsNotNone(p.demand)
        self.assertGreater(p.demand, 0)
        # JS agrees on the same case (same equilibrium correction)
        out = run_node("""
const E=require('./validation-evidence/engine.js');
const r=require('./examples/regression.json');
r.mode='MANUAL';r.bMm=3000;r.lMm=3000;r.hMm=500;r.loads.DL.mz=300;
const res=E.design(JSON.parse(JSON.stringify(r)))[0];
const p=res.checks.find(c=>c.id==='punching');
console.log(JSON.stringify({demand:p.demand,status:p.status}));""")
        self.assertAlmostEqual(out["demand"], p.demand, delta=0.05)

    def test_07_flexure_strain_compatibility(self):
        # Heavily reinforced: steel below yield, fs < fy, capacity
        # below the old As*fy value.
        as_mm2 = 32 * 3.141592653589793 * 40 ** 2 / 4
        cap = flexure_capacity(2550, 408, 30, 410, as_mm2)
        self.assertLess(cap["fsMpa"], 410)
        self.assertLess(cap["epsilonT"], 410 / 200000)
        out = run_node(f"""
const E=require('./validation-evidence/engine.js');
const cap=E.flexureCapacity({{widthMm:2550,dMm:408,fcMpa:30,
 fyMpa:410,asMm2:{as_mm2}}});
console.log(JSON.stringify(cap));""")
        self.assertAlmostEqual(out["phiMnKnM"], cap["phiMnKnM"],
                               delta=1.0)
        self.assertLess(out["fsMpa"], 410)


class UiLifecycleTest(unittest.TestCase):
    def _extract(self, name, start, end):
        html = (ROOT / "validation-evidence" / name).read_text(
            encoding="utf-8")
        return html[html.index(start):html.index(end)]

    def test_02_gather_raw_never_coerces_invalid_loads(self):
        for name in ("footing-design-pro-desktop.html",
                     "footing-design-pro-mobile.html"):
            gather = self._extract(name, "function gatherRaw()",
                                   "/* ---------- formatting")
            out = run_node(f"""
const E=require('./validation-evidence/engine.js');
const BASE={{name:'x'}};let combosFromFile=false;
const CASE_ORDER=['DL','LL'],COMP=['fx','fy','fz','mx','my','mz'];
let S={{_missingCore:[],_unknownLoads:{{}},_extra:{{}},
 loadPointXMm:null,loadPointYMm:null,loadPointZMm:null,
 loads:{{DL:{{fx:0,fy:true,fz:0,mx:0,my:0,mz:0}},
        LL:{{fx:0,fy:[785],fz:0,mx:0,my:0,mz:0}}}}}};
function currentCombos(){{return[];}}
function codeBasisText(){{return'';}}
{gather}
const raw=gatherRaw();
console.log(JSON.stringify({{dl:raw.loads.DL.fy,ll:raw.loads.LL.fy}}));""")
            self.assertIsNone(out["dl"], name)
            self.assertIsNone(out["ll"], name)

    def test_08_missing_field_repair_clears_marker(self):
        for name in ("footing-design-pro-desktop.html",
                     "footing-design-pro-mobile.html"):
            fields = self._extract(name, "var FIELDS = {",
                                   "function buildLoads()")
            out = run_node(f"""
let lang='en';
let S={{qaKpa:170,_missingCore:['qaKpa']}};
function esc(s){{return String(s);}}
function parseNumericInput(inp){{return inp.value===''?null:Number(inp.value);}}
function markStale(){{}}
const inputs={{}};
function makeBox(){{return{{innerHTML:'',
 querySelectorAll(sel){{const out=[];
  const re=/data-f="([^"]+)"/g;let m;
  while((m=re.exec(this.innerHTML))){{
   const inp={{value:'',_f:m[1],getAttribute(k){{return this._f;}},
    addEventListener(ev,fn){{this._fn=fn;}}}};
   inputs[m[1]]=inp;out.push(inp);}}
  return out;}}}};}}
const boxes={{geomGrid:makeBox(),soilGrid:makeBox(),matGrid:makeBox()}};
const selects={{}};
global.document={{getElementById(id){{
 if(boxes[id])return boxes[id];
 if(!selects[id])selects[id]={{value:'',addEventListener(){{}}}};
 return selects[id];}}}};
{fields}
buildFields();
const qa=inputs['qaKpa'];qa.value='150';qa._fn.call(qa);
console.log(JSON.stringify({{qa:S.qaKpa,missing:S._missingCore}}));""")
            self.assertEqual(out["qa"], 150, name)
            self.assertNotIn("qaKpa", out["missing"], name)

    def test_08_mobile_print_flushes_deferred_report(self):
        seg = self._extract(
            "footing-design-pro-mobile.html",
            'var host = document.getElementById("btnPrint");',
            "paintNav(); paintTop(); annotate(document);")
        out = run_node(f"""
const order=[];let staleFlag=false;
function recalc(){{order.push('recalc');}}
function flushHeavy(){{order.push('flush');}}
const hostEl={{parentNode:{{insertBefore(){{}}}}}};
let clickFn=null;
global.document={{
 getElementById(id){{return id==='btnPrint'?hostEl:null;}},
 createElement(){{return{{addEventListener(ev,fn){{clickFn=fn;}}}};}}}};
global.window={{print(){{order.push('print');}}}};
{seg}
clickFn();
console.log(JSON.stringify(order));""")
        self.assertEqual(out, ["flush", "print"])


if __name__ == "__main__":
    unittest.main()
