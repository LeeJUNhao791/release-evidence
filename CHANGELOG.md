# Changelog

All notable changes to Release Evidence are documented in this file.
Published releases and earlier source previews are listed below; Unreleased entries describe newer repository changes.

## Unreleased

## [0.1.0] - 2026-12-28

- Promoted Release Evidence from `v0.1.0-preview.3` to stable `v0.1.0` with all honest verification boundaries preserved (`release_verified` always stays `false`; `--run-smoke` remains opt-in and is not a sandbox).
- Added 15-second offline CLI demo GIF ([docs/assets/release-evidence-demo.gif](docs/assets/release-evidence-demo.gif)), sanitized replay transcript ([docs/assets/release-evidence-demo-transcript.txt](docs/assets/release-evidence-demo-transcript.txt)), and deterministic renderer ([docs/assets/render_demo.py](docs/assets/render_demo.py)) linked from `README.md` and `README.zh-CN.md`.
- Replaced literal host username and drive path patterns in `docs/assets/render_demo.py` with dynamic host-path redaction.
- Added community conduct guidance ([CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)) and updated community/policy links across `CONTRIBUTING.md`, `SECURITY.md`, `README.md`, and `README.zh-CN.md`.
- Updated Release badges to `/releases/latest` (stable) and updated source/skill archive instructions in [docs/public-preview.md](docs/public-preview.md) for `v0.1.0`.

## v0.1.0-preview.3 - 2026-12-04

- Added reproducible bilingual public case study at [docs/case-study.md](docs/case-study.md) and [docs/case-study.zh-CN.md](docs/case-study.zh-CN.md), linked from `README.md` and `README.zh-CN.md`.
- Split the bilingual documentation into English [README.md](README.md) and Simplified Chinese [README.zh-CN.md](README.zh-CN.md) with a top language switcher, shields.io status badges, and preserved provenance/non-sandbox warnings.
- Added high-contrast PASS vs FAIL CLI demo card at [docs/assets/release-evidence-demo.svg](docs/assets/release-evidence-demo.svg).
- Added `.github/ISSUE_TEMPLATE/bug_report.md` and `.github/pull_request_template.md` matching the honest scope/evidence templates.
- Expanded `.gitignore` with `*.py[cod]`, `.venv/`, `.pytest_cache/`, `.DS_Store`, and `Thumbs.db`.
- Added `CHANGELOG.md` and updated `docs/public-preview.md` for `v0.1.0-preview.3`.

## v0.1.0-preview.2 - 2026-12-02

- Added the missing MIT license to the standalone skill ZIP and updated the download guide. Public download, hashes, source tests and portable helper were checked.
- Withdrew the incomplete preview.1 Release to draft; its Git tag was not rewritten.

## v0.1.0-preview.1 - 2026-12-02 (withdrawn Release)

### Implemented behavior

- **Local evidence checker (`skills/release-evidence/scripts/release_evidence.py`)**: Python 3.11+ standard-library-only CLI validating strict `schema_version: 1` manifests (duplicate JSON key rejection, 40/64-hex lowercase expected Git commit, relative forward-slash input paths, HTTPS label-only `published_url` without credentials/query/fragment), local artifact SHA-256 (`<= 64 MiB`), and 1–100 hashed JSON test records (`source_commit`, `command`, `exit_code == 0`).
- **Separate download byte comparison (`--published-artifact`)**: compares operator-supplied artifact bytes against local SHA-256 (`download.status: "bytes_match"`, `origin_verified: false`), withholding subsequent stages on mismatch.
- **Opt-in bounded smoke execution (`--run-smoke`)**: extracts bounded ZIP archives (`<= 1000` entries, `<= 128 MiB` expanded; rejecting path traversal, symlinks/special files, encryption, duplicate/case-colliding entries, and file/directory collisions) into a temporary directory and runs declared `{python}` `.py` script with `python -I`, `1–60s` timeout, and `<= 1 MiB` `smoke.log`.
- **Retained evidence & exit codes**: creates new `--output` directory (refusing existing directories with exit `2`) retaining `manifest.json`, `test-record-N.json`, `report.json`, `report.md`, and `smoke.log` (when started); exits `0` when requested stages succeed and `1` when any check fails.
- **Portable skill & tests**: self-contained `skills/release-evidence/` (`SKILL.md`, `references/manifest.md`, `scripts/release_evidence.py`), 19 unit tests in `tests/test_release_evidence.py`, and `.github/workflows/tests.yml` configured for Ubuntu/Windows on Python 3.11 and 3.13.

### Honest limits

- **`release_verified` always stays `false`**: matching hashes and supplied test records are assertions/byte comparisons, not build-from-commit provenance, test re-execution, or download origin authentication.
- **Not a sandbox**: `--run-smoke` executes with the caller's privileges and environment and only kills the direct process on timeout; do not run untrusted scripts or background-spawning commands.
- Does not fetch URLs, authenticate accounts, push commits/tags, or publish releases; configured CI matrix is not proof of completed remote CI runs.
