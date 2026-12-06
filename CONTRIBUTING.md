# Contributing to repo-doctor

Thanks for helping! A few rules to keep the project safe and simple:

1. **Standard library only.** No new third-party dependencies.
2. **Defensive only.** New secret patterns must be generic (no live
   credentials in tests — use the example values from the vendors' own
   documentation, like `AKIAIOSFODNN7EXAMPLE`).
3. **Never print secret values.** Findings carry file, line and pattern
   name only — this is a hard rule, add a test for it.
4. **Tests for every check.** Run the suite before opening a PR:
   ```bash
   python -m unittest discover -s tests -v
   ```
5. Keep the CLI backwards compatible: new flags are fine, changed
   defaults need discussion in the issue first.
