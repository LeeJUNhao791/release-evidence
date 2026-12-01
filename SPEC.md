# Release Evidence MVP

Assumptions: the operator supplies the expected full Git commit independently, an existing ZIP,
test records, and optionally bytes they downloaded manually from a public release URL.
The tool does not authenticate provenance, reproduce the build, rerun supplied tests, fetch URLs,
publish a release, or execute anything without `--run-smoke`.

1. Define a versioned manifest with exact commit, artifact SHA-256, hashed JSON test records,
   public URL label, and optional smoke argv. Verify with deterministic fixtures.
2. Validate linkage assertions and file hashes. Record local validation and separately supplied
   published bytes independently. Withhold aggregate verification on failure or missing stages.
3. Optionally inspect/extract a bounded ZIP to a fresh temporary directory and execute the
   declared command only with explicit opt-in. Verify traversal, symlink, duplicate/collision,
   size, command failure, timeout, and existing-output behavior.
4. Retain JSON/Markdown reports, exact manifest and supplied records, hashes, argv, exit code,
   and bounded smoke output. Run unit tests and skill validation before a local commit.

Success: Python 3.11 standard-library CLI and portable skill, bilingual usage, honest evidence
labels, deterministic tests passing locally, Windows/Linux CI configured, and no remote mutation.
