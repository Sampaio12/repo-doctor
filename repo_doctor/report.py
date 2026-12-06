"""Report rendering: terminal, Markdown, JSON and HTML."""

from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from pathlib import Path

from .checks import AuditResult

SEVERITY_ORDER = {"critical": 0, "warning": 1, "info": 2}


def _human_bytes(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def _sorted_findings(result: AuditResult):
    return sorted(result.findings, key=lambda f: SEVERITY_ORDER.get(f.severity, 3))


def render_text(result: AuditResult) -> str:
    lines = [
        f"repo-doctor  {result.path}",
        f"Score: {result.score}/100  (grade {result.grade})",
        "",
        "Repository",
    ]
    g = result.git
    if g.is_repo:
        lines += [
            f"  branch:        {g.branch or '(detached)'}",
            f"  commits:       {g.total_commits} total, {g.commits_last_30d} in the last 30 days",
            f"  contributors:  {len(g.contributors)}",
            f"  working tree:  {'clean' if g.clean else 'dirty'}",
        ]
        if g.last_commit_date:
            lines.append(f"  last commit:   {g.last_commit_date[:10]} — {g.last_commit_subject}")
    else:
        lines.append("  not a git repository")
    lines += [
        "",
        "Files",
        f"  files:         {result.file_count}",
        f"  lines of code: {result.lines_of_code}",
        f"  total size:    {_human_bytes(result.total_bytes)}",
    ]
    if result.languages:
        top = ", ".join(f"{lang} ({n})" for lang, n in result.languages.most_common(5))
        lines.append(f"  languages:     {top}")
    lines += ["", "Findings"]
    findings = _sorted_findings(result)
    if not findings:
        lines.append("  No issues found. Nice work.")
    for f in findings:
        mark = {"critical": "[!!]", "warning": "[!]", "info": "[i]"}.get(f.severity, "[?]")
        lines.append(f"  {mark} [{f.category}] {f.message}")
        if f.detail:
            lines.append(f"      -> {f.detail}")
    if result.secrets:
        lines.append("")
        lines.append("Secrets (values never shown):")
        for s in result.secrets[:20]:
            lines.append(f"  {s.file}:{s.line}  {s.pattern} ({s.severity})")
    return "\n".join(lines) + "\n"


def render_markdown(result: AuditResult) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        f"# Repo Doctor report — `{result.path.name}`",
        "",
        f"_Generated on {now} by [repo-doctor](https://github.com/Sampaio12/repo-doctor)._",
        "",
        f"## Score: {result.score}/100 (grade {result.grade})",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Files | {result.file_count} |",
        f"| Lines of code | {result.lines_of_code} |",
        f"| Total size | {_human_bytes(result.total_bytes)} |",
        f"| Git repository | {'yes' if result.git.is_repo else 'no'} |",
    ]
    if result.git.is_repo:
        g = result.git
        lines += [
            f"| Branch | `{g.branch}` |",
            f"| Commits | {g.total_commits} ({g.commits_last_30d} in last 30 days) |",
            f"| Working tree | {'clean' if g.clean else 'dirty'} |",
            f"| Contributors | {len(g.contributors)} |",
        ]
    if result.languages:
        lines += ["", "### Languages",
                  ", ".join(f"{lang} ({n} files)" for lang, n in result.languages.most_common())]
    lines += ["", "## Findings", ""]
    findings = _sorted_findings(result)
    if not findings:
        lines.append("No issues found. 🎉")
    for f in findings:
        emoji = {"critical": "🔴", "warning": "🟡", "info": "🔵"}.get(f.severity, "⚪")
        lines.append(f"- {emoji} **[{f.category}]** {f.message}")
        if f.detail:
            lines.append(f"  - {f.detail}")
    if result.secrets:
        lines += ["", "## Possible secrets", "",
                  "_File and line only — values are never printed._", ""]
        for s in result.secrets:
            lines.append(f"- `{s.file}:{s.line}` — {s.pattern} ({s.severity})")
    if result.large_files:
        lines += ["", "## Large files", ""]
        for name, size in sorted(result.large_files, key=lambda x: -x[1])[:20]:
            lines.append(f"- `{name}` — {_human_bytes(size)}")
    if result.stale_branches:
        lines += ["", "## Stale branches", ""]
        for b in result.stale_branches:
            lines.append(f"- `{b['name']}` — last commit {b['last_commit'][:10]}")
    return "\n".join(lines) + "\n"


def render_json(result: AuditResult) -> str:
    data = {
        "path": str(result.path),
        "score": result.score,
        "grade": result.grade,
        "files": result.file_count,
        "lines_of_code": result.lines_of_code,
        "total_bytes": result.total_bytes,
        "languages": dict(result.languages),
        "todo_count": result.todo_count,
        "git": {
            "is_repo": result.git.is_repo,
            "branch": result.git.branch,
            "clean": result.git.clean,
            "staged": result.git.staged,
            "modified": result.git.modified,
            "untracked": result.git.untracked,
            "ahead": result.git.ahead,
            "behind": result.git.behind,
            "total_commits": result.git.total_commits,
            "commits_last_30d": result.git.commits_last_30d,
            "contributors": result.git.contributors,
            "last_commit": result.git.last_commit_date,
        },
        "findings": [
            {"category": f.category, "severity": f.severity,
             "message": f.message, "detail": f.detail}
            for f in result.findings
        ],
        "secrets": [
            {"file": s.file, "line": s.line, "pattern": s.pattern, "severity": s.severity}
            for s in result.secrets
        ],
        "large_files": [{"file": n, "bytes": s} for n, s in result.large_files],
        "missing_docs": result.missing_docs,
        "stale_branches": result.stale_branches,
    }
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def render_html(result: AuditResult) -> str:
    findings = _sorted_findings(result)
    rows = "".join(
        f"<tr><td>{html.escape(f.severity)}</td><td>{html.escape(f.category)}</td>"
        f"<td>{html.escape(f.message)}"
        + (f"<br><small>{html.escape(f.detail)}</small>" if f.detail else "")
        + "</td></tr>"
        for f in findings
    ) or "<tr><td colspan='3'>No issues found.</td></tr>"
    langs = ", ".join(
        f"{html.escape(lang)} ({n})" for lang, n in result.languages.most_common()
    ) or "—"
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>repo-doctor report — {html.escape(result.path.name)}</title>
<style>
body{{font-family:system-ui,sans-serif;max-width:860px;margin:2rem auto;padding:0 1rem;color:#222}}
h1{{font-size:1.5rem}} .score{{font-size:2.2rem;font-weight:700}}
table{{border-collapse:collapse;width:100%}} td,th{{border:1px solid #ccc;padding:.4rem .6rem;text-align:left}}
th{{background:#f0f0f0}} .critical{{color:#b00020}} .warning{{color:#8a6d00}}
</style></head><body>
<h1>repo-doctor report — {html.escape(result.path.name)}</h1>
<p class="score">Score: {result.score}/100 (grade {result.grade})</p>
<p>Files: {result.file_count} &middot; Lines of code: {result.lines_of_code} &middot;
Size: {_human_bytes(result.total_bytes)} &middot; Languages: {langs}</p>
<h2>Findings</h2>
<table><tr><th>Severity</th><th>Category</th><th>Finding</th></tr>{rows}</table>
<p><small>Generated by <a href="https://github.com/Sampaio12/repo-doctor">repo-doctor</a>.
Secret values are never included in reports.</small></p>
</body></html>
"""


def write_report(result: AuditResult, fmt: str, out: Path) -> None:
    renderers = {"text": render_text, "md": render_markdown,
                 "json": render_json, "html": render_html}
    out.write_text(renderers[fmt](result), encoding="utf-8")
