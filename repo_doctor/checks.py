"""Repository checks: file inventory, hygiene and the final score."""

from __future__ import annotations

import os
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .gitinfo import GitInfo, collect_git_info
from .secrets import (
    SENSITIVE_FILENAMES,
    SKIP_EXTENSIONS,
    SecretFinding,
    scan_text,
)

TODO_RE = re.compile(r"\b(TODO|FIXME|XXX|HACK)\b")
DEFAULT_LARGE_FILE_BYTES = 1_000_000  # 1 MB
DEFAULT_STALE_BRANCH_DAYS = 90

# Directories never scanned (dependencies, build output, VCS internals).
SKIP_DIRS = {
    ".git", "__pycache__", "node_modules", ".venv", "venv", ".tox",
    "dist", "build", ".eggs", "target", ".idea", ".vscode", "vendor",
    ".next", ".cache", "coverage", ".pytest_cache",
}

DOC_FILES = ["README.md", "README.rst", "README", "LICENSE", "LICENSE.md",
             "CONTRIBUTING.md", "CHANGELOG.md", ".gitignore"]
DEPENDENCY_FILES = ["requirements.txt", "pyproject.toml", "Pipfile",
                    "package.json", "go.mod", "Cargo.toml", "Gemfile",
                    "composer.json", "pom.xml", "build.gradle"]


@dataclass
class Finding:
    category: str
    severity: str  # info | warning | critical
    message: str
    detail: str = ""


@dataclass
class AuditResult:
    path: Path
    score: int = 100
    grade: str = "A"
    git: GitInfo = field(default_factory=GitInfo)
    findings: list[Finding] = field(default_factory=list)
    file_count: int = 0
    total_bytes: int = 0
    languages: Counter = field(default_factory=Counter)
    lines_of_code: int = 0
    todo_count: int = 0
    large_files: list[tuple[str, int]] = field(default_factory=list)
    secrets: list[SecretFinding] = field(default_factory=list)
    missing_docs: list[str] = field(default_factory=list)
    stale_branches: list[dict[str, str]] = field(default_factory=list)
    present_docs: list[str] = field(default_factory=list)
    dependency_files: list[str] = field(default_factory=list)

    def add(self, category: str, severity: str, message: str, detail: str = "") -> None:
        self.findings.append(Finding(category, severity, message, detail))

    def penalize(self, points: int) -> None:
        self.score = max(0, self.score - points)


EXT_TO_LANG = {
    ".py": "Python", ".js": "JavaScript", ".ts": "TypeScript",
    ".java": "Java", ".go": "Go", ".rs": "Rust", ".rb": "Ruby",
    ".php": "PHP", ".c": "C", ".h": "C/C++", ".cpp": "C++",
    ".cs": "C#", ".sh": "Shell", ".html": "HTML", ".css": "CSS",
    ".md": "Markdown", ".sql": "SQL", ".swift": "Swift",
    ".kt": "Kotlin", ".lua": "Lua", ".pl": "Perl", ".r": "R",
}


def _iter_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".git")]
        for name in filenames:
            yield Path(dirpath) / name


def _readable_text(path: Path, limit: int = 2_000_000) -> str | None:
    try:
        if path.stat().st_size > limit:
            return None
        return path.read_text(encoding="utf-8", errors="strict")
    except (OSError, UnicodeDecodeError):
        return None


def audit(path: Path, large_file_bytes: int = DEFAULT_LARGE_FILE_BYTES,
          stale_branch_days: int = DEFAULT_STALE_BRANCH_DAYS) -> AuditResult:
    """Run every check against `path` and return the scored result."""
    result = AuditResult(path=path)
    root = path.resolve()
    result.git = collect_git_info(root)

    present = {name for name in DOC_FILES if (root / name).exists()}
    result.present_docs = sorted(present)
    result.missing_docs = [name for name in ("README.md", "LICENSE", ".gitignore")
                           if name not in present]
    result.dependency_files = [name for name in DEPENDENCY_FILES if (root / name).exists()]

    for file in _iter_files(root):
        rel = str(file.relative_to(root))
        try:
            size = file.stat().st_size
        except OSError:
            continue
        result.file_count += 1
        result.total_bytes += size
        lang = EXT_TO_LANG.get(file.suffix.lower())
        if lang:
            result.languages[lang] += 1
        if size >= large_file_bytes:
            result.large_files.append((rel, size))
        if file.name in SENSITIVE_FILENAMES or file.suffix.lower() in {".pem", ".key"}:
            result.add("secrets", "critical",
                       f"Sensitive file should not be committed: {rel}",
                       "Remove it from the repo, rotate the credential, add it to .gitignore.")
            result.penalize(15)
        if file.suffix.lower() in SKIP_EXTENSIONS:
            continue
        text = _readable_text(file)
        if text is None:
            continue
        result.lines_of_code += text.count("\n")
        result.todo_count += len(TODO_RE.findall(text))
        result.secrets.extend(scan_text(rel, text))

    # ---- findings & scoring -------------------------------------------------
    if not result.git.is_repo:
        result.add("git", "warning", "Not a Git repository",
                   "Run `git init` to track history, or point repo-doctor at a repo.")
        result.penalize(10)
    else:
        g = result.git
        if not g.clean:
            result.add("git", "warning",
                       f"Working tree is dirty: {g.staged} staged, "
                       f"{g.modified} modified, {g.untracked} untracked",
                       "Commit or stash changes so the tree is clean.")
            result.penalize(5)
        if g.ahead:
            result.add("git", "info", f"{g.ahead} commit(s) not pushed to remote")
        if g.behind:
            result.add("git", "warning", f"Local branch is {g.behind} commit(s) behind remote",
                       "Pull the latest changes before continuing.")
            result.penalize(5)
        if g.total_commits and g.commits_last_30d == 0:
            result.add("git", "info", "No commits in the last 30 days",
                       "The project looks inactive; archive it or revive it.")
        for branch in g.branches:
            try:
                age = int(branch.get("age_days") or 0)
            except ValueError:
                age = 0
            if branch["name"] not in {g.branch, "main", "master"} and age >= stale_branch_days:
                result.stale_branches.append(branch)
        if result.stale_branches:
            names = ", ".join(b["name"] for b in result.stale_branches)
            result.add("git", "warning",
                       f"{len(result.stale_branches)} stale branch(es) "
                       f"(no commit in {stale_branch_days}+ days): {names}",
                       "Delete merged branches with `git branch -d <name>`.")
            result.penalize(5)

    if result.missing_docs:
        missing = ", ".join(result.missing_docs)
        result.add("docs", "warning", f"Missing recommended files: {missing}",
                   "README, LICENSE and .gitignore make a repo usable by others.")
        result.penalize(5 * len(result.missing_docs))

    if not result.dependency_files:
        result.add("deps", "info", "No dependency manifest found "
                   "(requirements.txt, pyproject.toml, package.json, ...)",
                   "A manifest makes the project reproducible.")
    if result.large_files:
        biggest = max(size for _, size in result.large_files)
        result.add("files", "warning",
                   f"{len(result.large_files)} file(s) larger than "
                   f"{large_file_bytes // 1_000_000} MB "
                   f"(largest: {biggest / 1_000_000:.1f} MB)",
                   "Consider Git LFS or removing generated binaries from the repo.")
        result.penalize(5)
    if result.todo_count:
        result.add("code", "info", f"{result.todo_count} TODO/FIXME markers in the code",
                   "Triage them into issues so they are not forgotten.")
    if result.secrets:
        by_severity = Counter(s.severity for s in result.secrets)
        result.add("secrets", "critical",
                   f"{len(result.secrets)} possible secret(s) in committed files "
                   f"({dict(by_severity)})",
                   "Remove them with `git filter-repo` or BFG, then ROTATE every exposed "
                   "credential. Values are never printed in this report.")
        result.penalize(20)

    result.score = max(0, min(100, result.score))
    result.grade = ("A" if result.score >= 90 else "B" if result.score >= 75
                    else "C" if result.score >= 60 else "D" if result.score >= 40 else "F")
    return result
