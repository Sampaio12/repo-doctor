"""Tests for report rendering and the CLI."""

import json
import tempfile
import unittest
from pathlib import Path

from repo_doctor.checks import audit
from repo_doctor.cli import main
from repo_doctor.report import render_html, render_json, render_markdown, render_text


def _sample_repo(tmp: Path) -> Path:
    (tmp / "README.md").write_text("# Demo\n")
    (tmp / "main.py").write_text("print('hi')  # TODO later\n")
    return tmp


class TestReports(unittest.TestCase):
    def test_text_report_contains_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = audit(_sample_repo(Path(tmp)))
            text = render_text(result)
            self.assertIn("Score:", text)
            self.assertIn("Findings", text)

    def test_markdown_report_structure(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = audit(_sample_repo(Path(tmp)))
            md = render_markdown(result)
            self.assertTrue(md.startswith("# Repo Doctor report"))
            self.assertIn("| Metric | Value |", md)

    def test_json_report_is_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = audit(_sample_repo(Path(tmp)))
            data = json.loads(render_json(result))
            self.assertIn("score", data)
            self.assertIn("findings", data)
            self.assertIn("git", data)
            self.assertEqual(data["todo_count"], 1)

    def test_html_report_is_valid_document(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = audit(_sample_repo(Path(tmp)))
            html_doc = render_html(result)
            self.assertIn("<!DOCTYPE html>", html_doc)
            self.assertIn("Score:", html_doc)

    def test_html_escapes_filenames(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# Demo\n")
            (root / "a<b>.py").write_text("x = 1\n")
            result = audit(root)
            self.assertNotIn("a<b>.py", render_html(result))


class TestCLI(unittest.TestCase):
    def test_cli_text_stdout(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(main([tmp]), 0)

    def test_cli_json_to_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "report.json"
            self.assertEqual(main([tmp, "--format", "json", "--output", str(out)]), 0)
            self.assertTrue(json.loads(out.read_text())["score"] >= 0)

    def test_cli_fail_under(self):
        with tempfile.TemporaryDirectory() as tmp:
            # empty dir: not a repo, missing docs -> score below 100
            self.assertEqual(main([tmp, "--fail-under", "100"]), 1)
            self.assertEqual(main([tmp, "--fail-under", "0"]), 0)

    def test_cli_missing_directory(self):
        self.assertEqual(main(["/definitely/not/a/real/path"]), 2)

    def test_cli_version_flag(self):
        with self.assertRaises(SystemExit) as ctx:
            main(["--version"])
        self.assertEqual(ctx.exception.code, 0)


if __name__ == "__main__":
    unittest.main()
