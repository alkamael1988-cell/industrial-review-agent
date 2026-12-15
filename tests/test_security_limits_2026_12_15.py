"""Resource-limit tests from the 2026-12-15 pre-release security review.

A malicious/oversized third-party file must be bounded AND recorded
as a gap (NOT_VERIFIED) — never silently read in part and passed.
"""
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

from industrial_review_agent import project_files
from industrial_review_agent.project_files import (
    _pdf_text_builtin_limited, read_project_files)


def _pdf_with_stream(content: bytes) -> bytes:
    stream = zlib.compress(content)
    return (b"%PDF-1.4\n1 0 obj\n<< /Length " + str(len(stream)).encode()
            + b" /Filter /FlateDecode >>\nstream\n" + stream
            + b"\nendstream\nendobj\n%%EOF\n")


class TestPdfDecompressionLimits(unittest.TestCase):
    def test_bomb_stream_is_capped_and_flagged(self):
        # ~5 MB of text operators compresses to a few KB.
        content = b"(qa = 170 kPa) Tj\n" * 300_000
        pdf = _pdf_with_stream(content)
        self.assertLess(len(pdf), 100_000)
        text, truncated = _pdf_text_builtin_limited(
            pdf, max_stream_bytes=10_000, max_total_bytes=10_000)
        self.assertTrue(truncated)
        self.assertLessEqual(len(text), 10_000)

    def test_normal_stream_not_flagged(self):
        pdf = _pdf_with_stream(b"(qa = 170 kPa) Tj\n")
        text, truncated = _pdf_text_builtin_limited(pdf)
        self.assertFalse(truncated)
        self.assertIn("qa = 170 kPa", text)

    def test_truncated_pdf_becomes_gap_not_pass(self):
        content = b"(qa = 170 kPa) Tj\n" * 50_000
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "soil.pdf"
            f.write_bytes(_pdf_with_stream(content))
            with mock.patch.object(project_files, "MAX_PDF_STREAM_BYTES",
                                   5_000), \
                 mock.patch.object(project_files,
                                   "MAX_PDF_TOTAL_STREAM_BYTES", 5_000), \
                 mock.patch.object(project_files.shutil, "which",
                                   return_value=None):
                data = read_project_files([f])
        self.assertTrue(any("truncated" in g and "NOT_VERIFIED" in g
                            for g in data.gaps), data.gaps)


class TestInputFileSizeLimit(unittest.TestCase):
    def test_oversized_file_skipped_with_gap(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "spec.txt"
            f.write_text("qa = 170 kPa\n" + "x" * 5_000, encoding="utf-8")
            with mock.patch.object(project_files, "MAX_INPUT_FILE_BYTES",
                                   1_000):
                data = read_project_files([f])
        self.assertTrue(any("oversized" in g and "NOT_VERIFIED" in g
                            for g in data.gaps), data.gaps)
        self.assertNotIn("qaKpa", data.raw)

    def test_normal_file_still_read(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "spec.txt"
            f.write_text("qa = 170 kPa\n", encoding="utf-8")
            data = read_project_files([f])
        self.assertEqual(data.raw.get("qaKpa"), 170.0)


if __name__ == "__main__":
    unittest.main()
