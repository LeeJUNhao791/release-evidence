# Source preview v0.1.0-preview.3

Requires Python 3.11+. Download the source ZIP or the skill ZIP plus SHA256SUMS
from this repository's v0.1.0-preview.3 prerelease. These are source distributions;
no package manager installation is required. Keep the complete extracted folder.
The skill ZIP includes its own SKILL.md, references, helper and license.

## Verify and extract (PowerShell)

Run `Get-FileHash -Algorithm SHA256 ./release-evidence-source.zip` (or release-evidence-skill.zip) and
compare the result with the corresponding SHA256SUMS entry before extraction.
Use `Expand-Archive ./release-evidence-source.zip ./source-preview` or
`Expand-Archive ./release-evidence-skill.zip ./skill-preview`, choosing a fresh destination.
Source files are under `source-preview/release-evidence/`; the standalone skill is under
`skill-preview/release-evidence/`. Do not install globally to try the helpers.

## Build the same distributions

From a Git checkout, use an output directory outside the repository:

```console
git archive --format=zip --prefix=release-evidence/ --output=../release-evidence-source.zip v0.1.0-preview.3
git archive --format=zip --prefix=release-evidence/ --output=../release-evidence-skill.zip v0.1.0-preview.3:skills/release-evidence
```

The release manifest records the full commit, both archive hashes, file names and
per-file SHA-256 values. Checksums identify bytes; they do not establish origin.
Existing worktree changes, ignored files and local evidence are excluded because
archives are made from the committed Git objects.

## Scope

Only documented commands and assertions are covered. Real-device acceptance is
not part of this preview. Review commands before executing trusted code.

## Check your release inputs

From the extracted source root run the helper with a strict manifest prepared
according to [the manifest contract](../skills/release-evidence/references/manifest.md):

```console
python skills/release-evidence/scripts/release_evidence.py --manifest ../evidence/manifest.json --expected-commit FULL_COMMIT_FROM_RELEASE --published-artifact ../downloads/release.zip --output ../release-check
```

Replace the uppercase commit with the independently selected full release
commit. Place the local artifact and test records inside the manifest directory;
use relative paths in it and record their actual SHA-256 values. Run the recorded
tests at that commit first and retain their log and actual exit code; do not copy
a historical passing record as a new measurement. The contract shows the exact
record shape. Omit `--published-artifact` when no separately downloaded file exists.
Use fresh output locations. The standalone skill uses `scripts/release_evidence.py`.

For the EdgeEval trial below, local validation and supplied-record checks passed,
download was `bytes_match`, smoke was `not_run` and `release_verified` stayed false.
The helper does not rerun test records. Smoke requires a reviewed Python script
inside the ZIP and explicit `--run-smoke`; it is not required for this byte check.

## Recorded real-project trial

On 2026-12-02, the target was EdgeEval-Bench commit
`f0f06f701925ddde666ca02483791f985c3851d3` (v0.1.0-preview.3).
Its documented synthetic baseline/candidate were used; no model/device ran.
The validate, compare and gate commands exited 0. A separate test run at the Git
checkout passed 54 tests. The source trial and test run are distinct evidence.
Local and previously public-downloaded source ZIPs matched SHA-256
`e3edc4a72cd7050dc85b94fdb1e21e3b528bafdc4e382c6d1840edd20f33fe2d`.
These historical results do not automatically validate your next run.
