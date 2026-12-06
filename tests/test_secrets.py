"""Tests for the defensive secret scanner."""

import unittest

from repo_doctor.secrets import pattern_names, scan_text


class TestSecretPatterns(unittest.TestCase):
    def test_aws_access_key_detected(self):
        findings = scan_text("config.py", 'KEY = "AKIAIOSFODNN7EXAMPLE"\n')
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].pattern, "AWS Access Key ID")
        self.assertEqual(findings[0].line, 1)

    def test_private_key_detected(self):
        findings = scan_text("key.pem", "-----BEGIN RSA PRIVATE KEY-----\nabc\n")
        self.assertTrue(any(f.pattern == "Private key header" for f in findings))

    def test_github_token_detected(self):
        findings = scan_text("x.py", 'token = "ghp_abcdefghij1234567890"\n')
        self.assertTrue(any(f.pattern == "GitHub token" for f in findings))

    def test_jwt_detected(self):
        token = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.abc123def456"
        self.assertTrue(any(f.pattern == "JWT token" for f in scan_text("a.txt", token)))

    def test_password_assignment_detected(self):
        findings = scan_text("settings.py", 'password = "hunter2secret"\n')
        self.assertTrue(any(f.pattern == "Password assignment" for f in findings))

    def test_clean_code_has_no_findings(self):
        code = (
            'API_URL = "https://api.example.com"\n'
            "def connect(host):\n"
            '    return f"connecting to {host}"\n'
        )
        self.assertEqual(scan_text("clean.py", code), [])

    def test_values_are_never_stored(self):
        secret = 'api_key = "supersecretvalue12345"'
        findings = scan_text("x.py", secret)
        self.assertTrue(findings)
        for f in findings:
            self.assertNotIn("supersecretvalue12345", str(f))

    def test_one_finding_per_line(self):
        line = 'password = "abc12345"  # AKIAIOSFODNN7EXAMPLE'
        self.assertEqual(len(scan_text("x.py", line)), 1)

    def test_database_url_with_credentials(self):
        findings = scan_text("env.txt", "postgres://admin:s3cret@db.internal:5432/app")
        self.assertTrue(any("Database URL" in f.pattern for f in findings))

    def test_pattern_names_not_empty(self):
        self.assertGreaterEqual(len(pattern_names()), 10)


if __name__ == "__main__":
    unittest.main()
