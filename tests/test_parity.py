"""Python <-> JS engine parity (external review 2026-12-14).

The 119-assertion validation runner exercises only the JS engine
(validation-evidence/engine.js); nothing guaranteed the Python port
(industrial_review_agent/engine_port.py) still agrees with it. This
test runs BOTH engines on every validation case (20) plus the MANUAL
examples and compares overall verdict, chosen dimensions, and every
check status + demand.

Documented intentional differences, excluded from demand comparison:
- anchorage ld demand: Python provides exactly the specified bottom
  bar diameter; the JS desktop engine may choose a larger diameter,
  so ld differs while the PASS/FAIL status must still agree.
- shear/punching capacity: Python applies lambda_s conservatively
  (ACI 318-19 22.5.5.1.3) although 13.2.6.2 permits neglecting it;
  JS uses lambda_s=1. Demands and statuses must agree.
- AUTO plan search: Python searches rectangular candidates, JS
  defaults to square; the AUTO regression example is therefore not
  part of the parity set (its MANUAL/validation AUTO cases are).

Requires Node.js; skipped (loudly, via unittest skip) without it.
README states Node is required for the full suite.
"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

from industrial_review_agent.engine_port import design

ROOT = Path(__file__).resolve().parent.parent
CASES = sorted((ROOT / "validation-evidence" / "validation" / "cases")
               .glob("*.json"))
EXAMPLES = [ROOT / "examples" / n for n in
            ("warehouse-wind.json", "fail-undersized.json",
             "missing-inputs.json")]
FILES = CASES + EXAMPLES

NODE_SCRIPT = r"""
const fs = require("fs");
const E = require(process.argv[1]);
const out = {};
for (const f of process.argv.slice(2)) {
  const raw = JSON.parse(fs.readFileSync(f, "utf8"));
  const [r] = E.design(raw);
  out[f] = {b: r.bMm, l: r.lMm, h: r.hMm, overall: r.overall,
    checks: Object.fromEntries(r.checks.map(
      c => [c.id, {status: c.status, demand: c.demand}]))};
}
console.log(JSON.stringify(out));
"""


@unittest.skipUnless(shutil.which("node"),
                     "node not available — parity NOT verified")
class PythonJsParityTest(unittest.TestCase):
    def test_all_validation_cases_and_manual_examples_agree(self):
        self.assertEqual(len(CASES), 20)
        proc = subprocess.run(
            ["node", "-e", NODE_SCRIPT,
             str(ROOT / "validation-evidence" / "engine.js")]
            + [str(f) for f in FILES],
            capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        js = json.loads(proc.stdout)
        for path in FILES:
            with self.subTest(case=path.name):
                result, _ = design(json.loads(
                    path.read_text(encoding="utf-8")))
                other = js[str(path)]
                self.assertEqual(result.overall, other["overall"])
                self.assertAlmostEqual(result.b_mm, other["b"], delta=0.5)
                self.assertAlmostEqual(result.l_mm, other["l"], delta=0.5)
                self.assertAlmostEqual(result.h_mm, other["h"], delta=0.5)
                for check in result.checks:
                    self.assertIn(check.id, other["checks"])
                    js_check = other["checks"][check.id]
                    self.assertEqual(
                        check.status, js_check["status"],
                        f"{path.name} {check.id} status")
                    if check.id.startswith("anchorage"):
                        continue  # specified vs chosen diameter, see above
                    if check.demand is not None \
                            and js_check["demand"] is not None:
                        tol = 0.01 if check.unit in ("FS", "MPa") else 0.6
                        self.assertAlmostEqual(
                            check.demand, js_check["demand"], delta=tol,
                            msg=f"{path.name} {check.id} demand")


if __name__ == "__main__":
    unittest.main()
