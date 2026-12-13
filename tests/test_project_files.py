"""v2 tests: real project-file ingestion, gaps, contradictions.

Run: python3 -m unittest discover -s tests -v
"""
import tempfile
import unittest
from pathlib import Path

from industrial_review_agent.__main__ import main
from industrial_review_agent.project_files import (
    _pdf_text_builtin, read_project_files, review)

ROOT = Path(__file__).parent.parent
SAMPLE = ROOT / "examples" / "project-sample"


def tmpfile(text, suffix):
    f = tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False,
                                    encoding="utf-8")
    f.write(text)
    f.close()
    return f.name


class IngestionTest(unittest.TestCase):
    def test_sample_project_files_pass(self):
        overall, result, data = review([
            SAMPLE / "loads.csv", SAMPLE / "spec.txt", SAMPLE / "geotech.pdf"])
        # Computed checks PASS; Overall NOT_VERIFIED because settlement
        # and groundwater data are absent (geotech note is 89 chars)
        # and no external verification is attested.
        self.assertEqual(result.computed_overall, "PASS")
        self.assertEqual(overall, "NOT_VERIFIED")
        self.assertEqual(result.not_performed,
                         ["Settlement", "Groundwater"])
        self.assertEqual((result.b_mm, result.l_mm, result.h_mm),
                         (2250, 2650, 500))
        self.assertEqual(data.conflicts, [])
        self.assertEqual(data.gaps, [])
        # provenance: qa came from the PDF, loads from the CSV
        qa = next(e for e in data.extracted if e.field == "qaKpa")
        self.assertEqual((qa.value, qa.source), (170.0, "geotech.pdf"))

    def test_builtin_pdf_extractor(self):
        text = _pdf_text_builtin((SAMPLE / "geotech.pdf").read_bytes())
        self.assertIn("qa = 170 kPa", text)

    def test_arabic_labels_and_units(self):
        f = tmpfile("قدرة تحمل التربة = 150 kPa\n"
                    "مقاومة الخرسانة = 35 MPa\n"
                    "عمق التأسيس = 1.5 متر\n"
                    "DL Fy=400\nLL: 200 kN\n", ".txt")
        data = read_project_files([f])
        self.assertEqual(data.raw["qaKpa"], 150.0)
        self.assertEqual(data.raw["fcMpa"], 35.0)
        self.assertEqual(data.raw["foundingDepthMm"], 1500.0)
        self.assertEqual(data.raw["loads"]["DL"]["fy"], 400.0)
        self.assertEqual(data.raw["loads"]["LL"]["fy"], 200.0)

    def test_csv_key_value_and_ton_conversion(self):
        f = tmpfile("parameter,value,unit\nqa,17,t/m2\nfc,30,MPa\n", ".csv")
        data = read_project_files([f])
        self.assertAlmostEqual(data.raw["qaKpa"], 166.71, delta=0.1)
        self.assertEqual(data.raw["fcMpa"], 30.0)

    def test_conflicting_qa_blocks_pass(self):
        a = tmpfile("qa = 170 kPa\n", ".txt")
        b = tmpfile("Allowable bearing = 120 kPa\n", ".txt")
        overall, _, data = review(
            [SAMPLE / "loads.csv", SAMPLE / "spec.txt", a, b])
        self.assertTrue(any("qaKpa" in c for c in data.conflicts))
        self.assertEqual(overall, "NOT_VERIFIED")  # never invented PASS

    def test_missing_required_inputs_are_gaps(self):
        f = tmpfile("DL Fy=400\n", ".txt")
        data = read_project_files([f])
        self.assertTrue(any(g.startswith("qaKpa") for g in data.gaps))
        self.assertTrue(any(g.startswith("fcMpa") for g in data.gaps))

    def test_sanity_contradictions(self):
        f = tmpfile("qa = 17 kPa\nfc = 300 MPa\n", ".txt")
        data = read_project_files([f])
        self.assertTrue(any("qaKpa" in c for c in data.conflicts))
        self.assertTrue(any("fcMpa" in c for c in data.conflicts))

    def test_unknown_case_and_bad_numbers_warn_not_crash(self):
        f = tmpfile("case,fx,fy\nXX,1,2\nDL,abc,400\n", ".csv")
        data = read_project_files([f])
        self.assertTrue(any("unknown load case" in w for w in data.warnings))
        self.assertTrue(any("not numeric" in w for w in data.warnings))
        self.assertEqual(data.raw["loads"]["DL"]["fy"], 400.0)

    def test_missing_and_unsupported_files_warn(self):
        data = read_project_files(["nope.pdf", "drawing.dwg"])
        self.assertEqual(len(data.warnings), 2)

    def test_empty_text_pdf_reported(self):
        f = tmpfile("", ".txt")
        data = read_project_files([f])
        self.assertTrue(any("no extractable text" in w
                            for w in data.warnings))


class ExampleVerdictsTest(unittest.TestCase):
    def test_fail_example_fails(self):
        overall, _, _ = review([ROOT / "examples" / "fail-undersized.json"])
        self.assertEqual(overall, "FAIL")

    def test_missing_example_not_verified(self):
        overall, _, data = review([ROOT / "examples" / "missing-inputs.json"])
        self.assertEqual(overall, "NOT_VERIFIED")
        self.assertTrue(any("LL.fy" in g for g in data.gaps))

    def test_label_bound_to_its_own_line(self):
        # Owner review 2026-12-12: 'discover 75 mm' is not cover and
        # 'LL qa=500' is neither bearing capacity nor LL vertical load.
        f = tmpfile("discover 75 mm\nLL qa=500\nDL Fy=400\n", ".txt")
        data = read_project_files([f])
        self.assertNotIn("coverMm", data.raw)
        self.assertNotIn("qaKpa", data.raw)
        self.assertNotIn("LL", data.raw.get("loads", {}))
        self.assertEqual(data.raw["loads"]["DL"]["fy"], 400.0)
        self.assertTrue(any(g.startswith("coverMm") for g in data.gaps))
        self.assertTrue(any(g.startswith("qaKpa") for g in data.gaps))

    def test_conflicting_qa_example_not_verified(self):
        # Review 2026-12-13: sound vs conflicting case, both runnable
        # from the bundled example files.
        overall, _, data = review([SAMPLE / "loads.csv",
                                   SAMPLE / "spec.txt",
                                   SAMPLE / "geotech.pdf",
                                   SAMPLE / "geotech-conflict.txt"])
        self.assertEqual(overall, "NOT_VERIFIED")
        self.assertTrue(any("qaKpa" in c for c in data.conflicts))

    def test_zero_pedestal_is_conflict(self):
        f = tmpfile("Pedestal 0x0 mm\n", ".txt")
        data = read_project_files([f])
        self.assertTrue(any("pedestalBMm" in c and "> 0" in c
                            for c in data.conflicts))

    def test_cli_review_exit_codes(self):
        # Overall NOT_VERIFIED (settlement/groundwater not performed)
        # => exit 1, even though computed checks PASS.
        self.assertEqual(main([str(SAMPLE / "loads.csv"),
                               str(SAMPLE / "spec.txt"),
                               str(SAMPLE / "geotech.pdf"),
                               "--summary"]), 1)
        self.assertEqual(main([str(ROOT / "examples" /
                                   "fail-undersized.json"),
                               "--summary"]), 1)


if __name__ == "__main__":
    unittest.main()
