"""Web gap-checker must validate values, not just field names.

Owner review 2026-12-12: names-only input, conflicting qa 170/120 and
empty LL all produced a green 'All required inputs present'. The page
checker now parses numbers, flags contradictions/blanks, and can never
return PASS. Runs the page's own JS via node when available.
"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

HTML = (Path(__file__).parent.parent / "web" / "index.html").read_text(
    encoding="utf-8")
BASE = ("f'c = 30 MPa\nfy = 420 MPa\ncover = 75 mm\n"
        "founding depth = 1000 mm\npedestal 650x650 mm\nDL Fy=325.133\n")
CASES = {
    "names": "qa\nf'c\nfy\ncover\nfounding depth\npedestal\nDL",
    "conflict": "qa = 170 kPa\nqa = 120 kPa\n" + BASE,
    "emptyLL": "qa = 170 kPa\n" + BASE + "LL Fy=",
    "complete": "qa = 170 kPa\n" + BASE + "LL Fy=508.356",
    "foundingCamel": "qa = 170 kPa\n" + BASE.replace(
        "founding depth = 1000 mm", "foundingDepth=1000"),
    "foundingSnake": "qa = 170 kPa\n" + BASE.replace(
        "founding depth = 1000 mm", "founding_depth = 1000"),
    "deadLoadWords": "qa = 170 kPa\n" + BASE.replace(
        "DL Fy=325.133", "Dead load Fy=325.133"),
    "deadLoadArabic": "qa = 170 kPa\n" + BASE.replace(
        "DL Fy=325.133", "حمل ميت Fy=325.133"),
    # Owner review 2026-12-12 (second round): each value bound to its
    # own field label on the correct line.
    "discoverNotCover": "qa = 170 kPa\n" + BASE.replace(
        "cover = 75 mm", "discover 75 mm") + "LL Fy=508.356",
    "llQaNotBearing": BASE + "LL Fy=508.356\nLL qa=500",
    "llQaIgnoredWhenQaGiven": "qa = 170 kPa\n" + BASE
        + "LL Fy=508.356\nLL qa=500",
    "fyAbsentOnlyLoadFy": "qa = 170 kPa\n" + BASE.replace(
        "fy = 420 MPa\n", "") + "LL Fy=508.356",
    "qaZero": "qa = 0 kPa\n" + BASE + "LL Fy=508.356",
    "qaNegative": "qa = -120 kPa\n" + BASE + "LL Fy=508.356",
    "specStyleLabels": (
        "Allowable bearing qa = 170 kPa\n"
        "Concrete strength f'c = 30 MPa\n"
        "Steel yield fy = 420 MPa\n"
        "Concrete cover = 75 mm\n"
        "Founding depth = 1000 mm\n"
        "Pedestal 650x650 mm\n"
        "DL Fy=325.133\nLL Fy=508.356"),
    # Review 2026-12-13: zero-size pedestal and duplicated load
    # values must not read as complete; explicit zero != blank.
    "pedestalZero": "qa = 170 kPa\n" + BASE.replace(
        "pedestal 650x650 mm", "pedestal 0x0 mm") + "LL Fy=508.356",
    "pedestalConflict": "qa = 170 kPa\n" + BASE
        + "pedestal 500x500 mm\nLL Fy=508.356",
    "dlConflict": "qa = 170 kPa\n" + BASE
        + "DL Fy=400\nLL Fy=508.356",
    "llConflict": "qa = 170 kPa\n" + BASE
        + "LL Fy=508.356\nLL Fy=600",
    "dlExplicitZero": "qa = 170 kPa\n" + BASE.replace(
        "DL Fy=325.133", "DL Fy=0") + "LL Fy=508.356",
    "dlSameTwice": "qa = 170 kPa\n" + BASE
        + "DL Fy=325.133\nLL Fy=508.356",
}


@unittest.skipUnless(shutil.which("node"), "node not available")
class WebCheckerTest(unittest.TestCase):
    def test_cases(self):
        js = re.search(r"<script>(.*)</script>", HTML, re.S).group(1)
        js = js.split("const EXAMPLES")[0]
        script = js + f"""
const cases={json.dumps(CASES)};
for (const [n,t] of Object.entries(cases)) {{
  const r=checkInputs(t);
  console.log(n, r.status, JSON.stringify(r.problems));
}}
"""
        out = subprocess.run(["node", "-e", script], capture_output=True,
                             text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        got, problems = {}, {}
        for line in out.stdout.strip().splitlines():
            name, status, probs = line.split(" ", 2)
            got[name] = status
            problems[name] = json.loads(probs)
        self.assertEqual(got, {"names": "NOT_VERIFIED",
                               "conflict": "NOT_VERIFIED",
                               "emptyLL": "NOT_VERIFIED",
                               "complete": "COMPLETE",
                               "foundingCamel": "COMPLETE",
                               "foundingSnake": "COMPLETE",
                               "deadLoadWords": "COMPLETE",
                               "deadLoadArabic": "COMPLETE",
                               "discoverNotCover": "NOT_VERIFIED",
                               "llQaNotBearing": "NOT_VERIFIED",
                               "llQaIgnoredWhenQaGiven": "COMPLETE",
                               "fyAbsentOnlyLoadFy": "NOT_VERIFIED",
                               "qaZero": "NOT_VERIFIED",
                               "qaNegative": "NOT_VERIFIED",
                               "specStyleLabels": "COMPLETE",
                               "pedestalZero": "NOT_VERIFIED",
                               "pedestalConflict": "NOT_VERIFIED",
                               "dlConflict": "NOT_VERIFIED",
                               "llConflict": "NOT_VERIFIED",
                               "dlExplicitZero": "COMPLETE",
                               "dlSameTwice": "COMPLETE"})
        # fy absent entirely (only DL Fy=...) reads "missing", never
        # "name present but no numeric value"
        self.assertIn("fyMpa: missing", problems["fyAbsentOnlyLoadFy"])
        self.assertIn("coverMm: missing", problems["discoverNotCover"])
        self.assertIn("qaKpa: missing", problems["llQaNotBearing"])
        self.assertIn("qaKpa: value must be > 0", problems["qaZero"])
        self.assertIn("qaKpa: value must be > 0", problems["qaNegative"])
        self.assertTrue(any("pedestal: dimensions must be > 0" in p
                            for p in problems["pedestalZero"]))
        self.assertTrue(any("loads.DL.fy: contradictory values" in p
                            for p in problems["dlConflict"]))
        self.assertTrue(any("loads.LL.fy: contradictory values" in p
                            for p in problems["llConflict"]))

    def test_no_green_pass_message(self):
        # The input checker itself must never emit a green PASS;
        # class="pass" is only for the static CLI-verified examples
        # list (owner review 2026-12-12: restore icons/colours there).
        script = HTML.split("<script>", 1)[1]
        self.assertNotIn('class="pass"', script)
        self.assertNotIn("All required inputs present — run", HTML)
        # Sample headline leads with NOT VERIFIED, computed PASS second
        # (owner review 2026-12-12: no sample PASS claim)
        self.assertIn('<span class="nv">⚠️ NOT VERIFIED</span> — '
                      'computed checks PASS, Settlement/Groundwater '
                      'not performed', HTML)
        self.assertNotIn("✅ Computed checks PASS", HTML)
        self.assertNotIn("✅ PASS — Project files", HTML)
        self.assertIn('<span class="fail">❌ FAIL</span>', HTML)
        self.assertIn("⚠️ NOT VERIFIED", HTML)

    def test_rtl_and_load_full_example(self):
        self.assertIn('<html lang="ar" dir="rtl">', HTML)
        self.assertIn('lang="en" dir="ltr"', HTML)
        self.assertIn("Load full example", HTML)
        self.assertIn("Archil Holiday", HTML)


if __name__ == "__main__":
    unittest.main()
