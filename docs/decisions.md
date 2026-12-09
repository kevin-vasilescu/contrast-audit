# Decisions

- **Environment.** Built without a terminal, so the code was tested in a sandbox with `unittest` rather than pytest, which keeps the project dependency-free.
- **Linearization threshold.** Code uses 0.04045; WCAG text says 0.03928. All 256 8-bit values give identical results, which `tests/test_core.py` checks.
- **Red on white.** The brief lists 3.9985; the exact value is 1.05/0.2626 = 3.998477. Tests use the exact closed form.
- **Duplicate JSON keys.** Python's parser silently keeps the last duplicate, so the loader rejects duplicate names inside any object. This is how the `duplicate_color` fixture fails.
- **Scope of v0.1.0.** Only P0 and part of P1 are built: no HTML, `matrix`, `sample`, themes, composite action, pre-commit hook, Hypothesis tests or CodeQL.
- **Release.** The `v0.1.0` tag is not created yet. Pushing the tag triggers `release.yml`.
- **Spacing exception.** Target checks are size only (SC 2.5.8).
- **`--out`.** The target directory must already exist; `--out-dir` creates it.
- **BOM fixture.** The BOM/CRLF case is generated from the small fixture inside the test, because binary fixtures could not be uploaded from this environment.
