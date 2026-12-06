"""Secret-pattern detection for repo-doctor.

Defensive only: scans files in the user's OWN repository for credentials
that may have been committed by accident, so they can be removed and
rotated. Patterns are generic and never exfiltrate anything: matches are
reported as file + line + pattern name, never with the matched value.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# (name, compiled pattern, severity)
_PATTERNS: list[tuple[str, re.Pattern[str], str]] = []


def _add(name: str, regex: str, severity: str = "high") -> None:
    _PATTERNS.append((name, re.compile(regex), severity))


_add("AWS Access Key ID", r"\bAKIA[0-9A-Z]{16}\b")
_add("AWS Secret Key assignment", r"(?i)aws_secret_access_key\s*=\s*['\"][^'\"]{8,}['\"]")
_add("Generic API key assignment", r"(?i)\b(api[_-]?key|apikey)\s*[:=]\s*['\"][A-Za-z0-9_\-]{16,}['\"]")
_add("Generic secret assignment", r"(?i)\b(client[_-]?secret|secret[_-]?key)\s*[:=]\s*['\"][^'\"]{8,}['\"]")
_add("Password assignment", r"(?i)\bpassword\s*[:=]\s*['\"][^'\" ]{6,}['\"]")
_add("Private key header", r"-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----")
_add("GitHub token", r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")
_add("Slack token", r"\bxox[baprs]-[A-Za-z0-9\-]{10,}\b")
_add("Google API key", r"\bAIza[0-9A-Za-z_\-]{35}\b")
_add("JWT token", r"\beyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\b")
_add("Bearer token", r"(?i)authorization\s*:\s*bearer\s+[A-Za-z0-9_\-\.]{16,}")
_add("Database URL with credentials", r"(?i)\b(?:postgres|mysql|mongodb(?:\+srv)?)://[^:\s/]+:[^@\s/]+@\S+")
_add("Hardcoded IPv4 + password hint", r"(?i)\bpasswd\s*[:=]\s*\S+")


@dataclass(frozen=True)
class SecretFinding:
    """One suspicious line. The matched value is never stored."""

    file: str
    line: int
    pattern: str
    severity: str


# Binary / generated files that should not be scanned line by line.
SKIP_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".zip", ".tar", ".gz",
    ".exe", ".dll", ".so", ".dylib", ".woff", ".woff2", ".ttf", ".otf",
    ".mp3", ".mp4", ".mov", ".sqlite", ".db",
}

# Files that commonly hold real secrets and deserve a warning even
# when no pattern matches (they should not be committed at all).
SENSITIVE_FILENAMES = {
    ".env", ".env.local", ".env.production", "id_rsa", "id_ed25519",
    ".pem", "credentials.json", "service-account.json",
}


def scan_text(filename: str, text: str) -> list[SecretFinding]:
    """Scan one file's text. Returns findings without the secret values."""
    findings: list[SecretFinding] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        for name, pattern, severity in _PATTERNS:
            if pattern.search(line):
                findings.append(SecretFinding(filename, lineno, name, severity))
                break  # one finding per line keeps the report readable
    return findings


def pattern_names() -> list[str]:
    return [name for name, _, _ in _PATTERNS]
