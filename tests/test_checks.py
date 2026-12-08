"""Tests for the repository audit, using temporary real git repos."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from repo_doctor.checks import audit

FAKE_SECRET = "AKIAIOSFODNN7EXAMPLE"  # AWS example key from their own docs


def _git(path: Path, *args: str, env: dict | None = None) -> None:
    full_env = dict(os.environ)
    if env:
        full_env.update(env)
    subprocess.run(["git", "-C", str(path), *args], check=True,
                   capture_output=True, text=True, env=full_env)


def _make_repo(files: dict[str, str]) -> Path:
    tmp = Path(tempfile.mkdtemp())
    _git(tmp, "init", "-q", "-b", "main")
    _git(tmp, "config", "user.email", "test@example.com")
    _git(tmp, "config", "user.name", "Tester")
    for name, content in files.items():
        p = tmp / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    _git(tmp, "add", ".")
    _git(tmp, "commit", "-qm", "initial commit")
    return tmp


class TestAudit(unittest.TestCase):
    def test_healthy_repo_scores_high(self):
        repo = _make_repo({
            "README.md": "# Demo\n",
            "LICENSE": "MIT\n",
            ".gitignore": "*.pyc\n",
            "main.py": "print('hello')\n",
            "requirements.txt": "requests\n",
        })
        result = audit(repo)
        self.assertTrue(result.git.is_repo)
        self.assertTrue(result.git.clean)
        self.assertGreaterEqual(result.score, 90)
        self.assertEqual(result.grade, "A")
        self.assertEqual(result.missing_docs, [])
        self.assertEqual(result.secrets, [])

    def test_missing_docs_penalized(self):
        repo = _make_repo({"main.py": "x = 1\n"})
        result = audit(repo)
        self.assertIn("README.md", result.missing_docs)
        self.assertIn("LICENSE", result.missing_docs)
        self.assertLess(result.score, 100)

    def test_secret_in_committed_file_is_critical(self):
        repo = _make_repo({
            "README.md": "# Demo\n",
            "app.py": f'KEY = "{FAKE_SECRET}"\n',
        })
        result = audit(repo)
        self.assertEqual(len(result.secrets), 1)
        self.assertTrue(any(f.severity == "critical" for f in result.findings))
        self.assertLessEqual(result.score, 80)

    def test_sensitive_filename_flagged(self):
        repo = _make_repo({"README.md": "# Demo\n", ".env": "DEBUG=1\n"})
        result = audit(repo)
        self.assertTrue(any("Sensitive file" in f.message for f in result.findings))

    def test_large_file_flagged(self):
        repo = _make_repo({"README.md": "# Demo\n"})
        big = repo / "data.bin"
        big.write_bytes(b"\0" * 2_000_000)
        result = audit(repo)
        self.assertEqual(len(result.large_files), 1)
        self.assertEqual(result.large_files[0][0], "data.bin")

    def test_dirty_tree_detected(self):
        repo = _make_repo({"README.md": "# Demo\n"})
        (repo / "README.md").write_text("# Demo\nchanged\n")
        (repo / "new.txt").write_text("untracked\n")
        result = audit(repo)
        self.assertFalse(result.git.clean)
        self.assertEqual(result.git.modified, 1)
        self.assertEqual(result.git.untracked, 1)

    def test_todo_counted(self):
        repo = _make_repo({"README.md": "# Demo\n", "a.py": "# TODO fix this\n# FIXME later\n"})
        result = audit(repo)
        self.assertEqual(result.todo_count, 2)

    def test_languages_detected(self):
        repo = _make_repo({"README.md": "# Demo\n", "a.py": "x=1\n", "b.js": "let y=1;\n"})
        result = audit(repo)
        self.assertEqual(result.languages["Python"], 1)
        self.assertEqual(result.languages["JavaScript"], 1)

    def test_non_repo_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "file.txt").write_text("hello\n")
            result = audit(Path(tmp))
            self.assertFalse(result.git.is_repo)
            self.assertTrue(any("Not a Git repository" in f.message for f in result.findings))

    def test_stale_branch_detected(self):
        repo = _make_repo({"README.md": "# Demo\n"})
        _git(repo, "checkout", "-qb", "old-feature")
        _git(repo, "commit", "--allow-empty", "-qm", "old work",
             "--date=2020-01-01T00:00:00",
             env={"GIT_COMMITTER_DATE": "2020-01-01T00:00:00"})
        _git(repo, "checkout", "-q", "master")
        result = audit(repo, stale_branch_days=90)
        self.assertEqual(len(result.stale_branches), 1)
        self.assertEqual(result.stale_branches[0]["name"], "old-feature")

    def test_grade_boundaries(self):
        repo = _make_repo({"README.md": "# Demo\n"})
        result = audit(repo)
        self.assertIn(result.grade, "ABCDF")
        self.assertTrue(0 <= result.score <= 100)


class TestAuditEnv(unittest.TestCase):
    def test_node_modules_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "node_modules" / "pkg").mkdir(parents=True)
            (root / "node_modules" / "pkg" / "index.js").write_text("x" * 5000)
            (root / "index.js").write_text("let a = 1;\n")
            result = audit(root)
            self.assertEqual(result.file_count, 1)


if __name__ == "__main__":
    unittest.main()
