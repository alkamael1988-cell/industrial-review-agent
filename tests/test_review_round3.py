"""Round-3 external-review guards (2026-12-14): merged CI, regenerated
reports, package references that must resolve inside the ZIP."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class TestRound3(unittest.TestCase):
    def test_ci_merged(self):
        y = (ROOT / ".github/workflows/tests.yml").read_text(encoding="utf-8")
        for needle in ("permissions:", "contents: read", "windows-latest",
                       "ubuntu-latest", '"3.11"', '"3.13"', "setup-node",
                       "cp1252", "bad.json", "test-validation.js",
                       "test-verdict-manual.js", "test-presets.js"):
            self.assertIn(needle, y)

    def test_warehouse_report_current_wording(self):
        t = (ROOT / "reports/warehouse-wind-report.md").read_text(encoding="utf-8")
        self.assertIn("biaxial resultant eccentricity", t)
        self.assertNotIn("worst axis", t)
        self.assertIn("cb=83 mm = min(cover+db/2, spacing/2)", t)

    def test_project_sample_report_builtin_pdf(self):
        # Regenerated with the built-in extractor (no pdftotext), the
        # no-dependency path: 58 chars, not the pdftotext 89.
        t = (ROOT / "reports/project-sample-review.md").read_text(encoding="utf-8")
        self.assertIn("PDF text via builtin", t)
        self.assertIn("only 58 chars", t)

    def test_readme_apps_location_exists(self):
        t = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("footing-apps/", t)
        for name in ("footing-design-pro-desktop.html",
                     "footing-design-pro-mobile.html"):
            self.assertIn(name, t)
            self.assertTrue((ROOT / "validation-evidence" / name).is_file())

    def test_run_ar_references_exist(self):
        # RUN_AR.md points at the web-checker edge cases; the file must
        # ship in the package (it was missing from the r2 ZIP).
        self.assertIn("edge-cases/web-checker-cases.txt",
                      (ROOT / "RUN_AR.md").read_text(encoding="utf-8"))
        self.assertTrue(
            (ROOT / "edge-cases/web-checker-cases.txt").is_file())


if __name__ == "__main__":
    unittest.main()
