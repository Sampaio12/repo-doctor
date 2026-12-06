"""Command-line interface for repo-doctor."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .checks import DEFAULT_LARGE_FILE_BYTES, DEFAULT_STALE_BRANCH_DAYS, audit
from .report import render_text, write_report

FORMATS = ("text", "md", "json", "html")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="repo-doctor",
        description="Audit the health of a local Git repository: hygiene, "
                    "security (defensive secret scan), stale branches and docs.",
    )
    parser.add_argument("path", nargs="?", default=".",
                        help="repository path to audit (default: current directory)")
    parser.add_argument("--format", choices=FORMATS, default="text",
                        help="report format (default: text)")
    parser.add_argument("--output", "-o", type=Path, default=None,
                        help="write the report to a file instead of stdout")
    parser.add_argument("--fail-under", type=int, default=None, metavar="SCORE",
                        help="exit with code 1 when the score is below SCORE (CI gate)")
    parser.add_argument("--large-file-mb", type=float, default=1.0,
                        help="size in MB above which a file is flagged (default: 1)")
    parser.add_argument("--stale-branch-days", type=int,
                        default=DEFAULT_STALE_BRANCH_DAYS,
                        help="days without a commit before a branch is stale (default: 90)")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    target = Path(args.path)
    if not target.is_dir():
        print(f"repo-doctor: error: {target} is not a directory", file=sys.stderr)
        return 2

    large_bytes = max(1, int(args.large_file_mb * 1_000_000))
    result = audit(target, large_file_bytes=large_bytes,
                   stale_branch_days=args.stale_branch_days)

    if args.output:
        write_report(result, args.format, args.output)
        print(f"Report written to {args.output} "
              f"(score {result.score}/100, grade {result.grade})")
    else:
        if args.format == "text":
            print(render_text(result), end="")
        else:
            from .report import render_json, render_markdown, render_html
            renderer = {"md": render_markdown, "json": render_json,
                        "html": render_html}[args.format]
            print(renderer(result), end="")

    if args.fail_under is not None and result.score < args.fail_under:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
