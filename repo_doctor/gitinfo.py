"""Git interaction for repo-doctor.

All git calls are read-only (`git status`, `git log`, `git branch`).
Nothing is committed, pushed or modified. If git is missing or the
directory is not a repository, the audit continues without git checks.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path


@dataclass
class GitInfo:
    is_repo: bool = False
    branch: str = ""
    clean: bool = True
    staged: int = 0
    modified: int = 0
    untracked: int = 0
    ahead: int = 0
    behind: int = 0
    total_commits: int = 0
    commits_last_30d: int = 0
    contributors: list[str] = field(default_factory=list)
    last_commit_date: str = ""
    last_commit_subject: str = ""
    branches: list[dict[str, str]] = field(default_factory=list)
    remote_url: str = ""


def _run(path: Path, *args: str, timeout: int = 15) -> str | None:
    try:
        proc = subprocess.run(
            ["git", "-C", str(path), *args],
            capture_output=True, text=True, timeout=timeout,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout


def collect_git_info(path: Path) -> GitInfo:
    info = GitInfo()
    if _run(path, "rev-parse", "--git-dir") is None:
        return info
    info.is_repo = True

    branch = _run(path, "branch", "--show-current")
    info.branch = (branch or "").strip()

    status = _run(path, "status", "--porcelain") or ""
    for line in status.splitlines():
        code = line[:2]
        if code == "??":
            info.untracked += 1
        elif code[0] in "MADRC":
            info.staged += 1
        elif code[1] in "MD":
            info.modified += 1
    info.clean = not status.strip()

    upstream = _run(path, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    if upstream is not None:
        counts = _run(path, "rev-list", "--left-right", "--count", "HEAD...@{u}")
        if counts:
            try:
                ahead, behind = counts.strip().split()
                info.ahead, info.behind = int(ahead), int(behind)
            except ValueError:
                pass

    count = _run(path, "rev-list", "--count", "HEAD")
    if count:
        try:
            info.total_commits = int(count.strip())
        except ValueError:
            pass

    since = _run(path, "log", "--since=30 days ago", "--oneline")
    if since is not None:
        info.commits_last_30d = len([l for l in since.splitlines() if l.strip()])

    last = _run(path, "log", "-1", "--format=%cI%x09%s")
    if last:
        date_part, _, subject = last.strip().partition("\t")
        info.last_commit_date = date_part
        info.last_commit_subject = subject

    authors = _run(path, "shortlog", "-sne", "HEAD")
    if authors:
        info.contributors = [line.strip() for line in authors.splitlines() if line.strip()][:10]

    remote = _run(path, "config", "--get", "remote.origin.url")
    info.remote_url = (remote or "").strip()

    branches_raw = _run(
        path, "branch", "--format=%(refname:short)%09%(committerdate:unix)%09%(objectname:short)"
    )
    if branches_raw:
        now = datetime.now(timezone.utc)
        for line in branches_raw.splitlines():
            parts = line.split("\t")
            if len(parts) != 3:
                continue
            name, date_str, sha = parts
            age_days = ""
            try:
                dt = datetime.fromtimestamp(int(date_str), tz=timezone.utc)
                age_days = str(max(0, (now - dt).days))
            except ValueError:
                pass
            info.branches.append(
                {"name": name, "last_commit": date_str, "age_days": age_days, "sha": sha}
            )
    return info
