# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

**Release process:** record every notable change under *Unreleased* as it
lands. When a version is cut, rename the *Unreleased* section to the new
version number (the one declared in `pyproject.toml`) with the release date,
and start a fresh *Unreleased* section.

## [Unreleased]

### Added

- `CHANGELOG.md` with the release-notes process described above.

## [1.0.0] - 2026-12-06

Initial public release, imported as four upload commits on 2026-12-06.

### Added

- Project scaffolding: `README.md`, MIT `LICENSE`, `CONTRIBUTING.md`,
  `pyproject.toml` (package `repo-doctor` 1.0.0, `repo-doctor` console entry
  point) and `.gitignore`.
- The `repo_doctor` package: repository health checks (`checks.py`),
  command-line interface (`cli.py`, `__main__.py`), Git metadata collection
  (`gitinfo.py`), report generation (`report.py`) and secret scanning
  (`secrets.py`).
- Test suite covering the checks, the report/CLI behaviour and the secret
  scanner (`tests/test_checks.py`, `tests/test_report_cli.py`,
  `tests/test_secrets.py`).
- Example reports in Markdown, JSON and HTML under `examples/`.
