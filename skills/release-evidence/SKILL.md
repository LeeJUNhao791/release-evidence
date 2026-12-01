---
name: release-evidence
description: Check release artifact hashes and supplied test records against an expected source commit, optionally compare a separately downloaded ZIP and run an explicitly authorized smoke script. Use for release evidence review, not release publishing or provenance attestation.
---

# Release Evidence

Read [the manifest contract](references/manifest.md) before preparing inputs. Use Python 3.11+
and the bundled `scripts/release_evidence.py`; no packages or service credentials are needed.

1. Establish the exact expected source commit from the user's intended release. Keep that
   independent of the manifest being checked. Inspect actual test evidence and commands;
   never invent a passing record, use a placeholder as real evidence, or infer success from a filename.
2. Prepare the strict manifest and hashed JSON test records. Run the helper with
   `--manifest`, `--expected-commit`, and a new `--output` directory. Paths in the manifest
   are relative to its directory. Existing output directories are refused.
3. When asked to compare a published release, download the public artifact separately and
   pass its path with `--published-artifact`. Obtain the URL from the intended release.
   This helper does not fetch or verify the file's origin. Do not add authentication tokens
   to the manifest, records, commands, logs, or URLs.
4. Inspect the declared smoke script and explain that it executes with the user's privileges.
   Add `--run-smoke` only when the user authorized code execution. Extraction checks and
   isolated Python startup are not a sandbox; use only trusted scripts. The command must
   not spawn background children. If isolated execution is needed, arrange it separately.
5. Read `report.json` and `report.md`. Report local validation, supplied-record checks,
   downloaded-byte comparison and smoke separately. A mismatch, failed command or missing
   check must not become a verified-release claim. Preserve the reports and bounded log.

The helper compares assertions and bytes. It does not establish that a commit built those
bytes, rerun supplied tests, authenticate the download origin, or establish provenance.
`release_verified` remains false even when every available check succeeds. Never publish,
tag, push, or modify the project under review as a side effect of this skill.
