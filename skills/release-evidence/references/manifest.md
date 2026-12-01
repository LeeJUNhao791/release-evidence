# Manifest contract (version 1)

UTF-8 JSON objects use the fields below only; unknown and duplicate keys fail.
The full lowercase Git commit is 40 or 64 hex characters. SHA-256 values are 64 lowercase hex.

```json
{
  "schema_version": 1,
  "source_commit": "FULL_EXPECTED_COMMIT",
  "artifact": {
    "path": "release.zip",
    "sha256": "ARTIFACT_SHA256",
    "published_url": "https://example.org/releases/release.zip"
  },
  "test_records": [
    {"path": "test-record.json", "sha256": "RECORD_SHA256"}
  ],
  "smoke": {
    "argv": ["{python}", "smoke.py"],
    "timeout_seconds": 10
  }
}
```

Uppercase placeholders are intentionally invalid; replace them with real evidence.
`smoke` is optional. Its executable is exactly `{python}` (the running interpreter);
the second argument is a relative `.py` archive member, followed by optional literal argv.
No shell expansion occurs. Python starts with `-I`; the archive directory is not implicitly
added to Python's import path. Write self-contained smoke scripts or explicitly manage their
trusted imports. Timeout is an integer from 1 to 60 seconds.

Each supplied test record has exactly this shape:

```json
{
  "source_commit": "FULL_EXPECTED_COMMIT",
  "command": ["python", "-m", "unittest", "discover", "-s", "tests"],
  "exit_code": 0
}
```

Record what actually ran. Retain original test output separately when available. The helper
checks record bytes, commit assertion, nonempty argv and integer zero exit code; it does not
run or authenticate that command. A digest preserves supplied bytes, not their truth.

All input paths use forward slashes and stay within the manifest directory after resolution.
No traversal, Windows drive/stream syntax, reserved device names, trailing dots/spaces or
control characters are allowed. The URL is a label only: HTTPS without userinfo, query or
fragment. This deliberately excludes signed URLs and authentication-bearing URLs.

Limits: manifest and each of 1–100 records ≤1 MiB, each artifact ≤64 MiB, ZIP ≤1000 entries
and ≤128 MiB expanded, smoke log ≤1 MiB. ZIP validation/extraction happens only for smoke;
local hash validation alone does not establish that an artifact is a valid ZIP. Encrypted,
symlink/special-file, duplicate/case-colliding and file/directory-colliding entries fail.

## Reports and exit codes

The new output directory retains `manifest.json`, consumed `test-record-N.json`, `report.json`,
`report.md`, and `smoke.log` when execution starts. JSON retains actual hashes, expected commit,
recorded commands/exits, smoke argv/exit/timeouts, artifact input selection and errors.
It may contain local filesystem paths; review before sharing.

| Field | Meaning |
| --- | --- |
| `local_validation: verified` | Expected commit matches supplied assertions; artifact/record hashes and supplied zero exits match |
| `test_evidence: supplied_records_checked` | Supplied test records were checked, not rerun |
| `download: bytes_match` | Operator-supplied file has identical SHA-256; no origin verification |
| `smoke: verified` | Declared script exited zero within limits on the selected artifact bytes |
| `not_run` | Stage not requested or blocked by an earlier failure |
| `failed` | Stage failed; later stages are withheld |
| `release_verified: false` | No end-to-end provenance or release acceptance claim |

Exit 0 means all **requested** checks passed; omitted stages remain `not_run`. Exit 1 means
a check failed and a report was written. Exit 2 covers argument/output setup errors; no
existing output is changed. Filesystem failure while writing reports may prevent a report.

Smoke inherits the user's environment and privileges. It is not a sandbox; its timeout kills
the direct process only, and the helper does not contain child processes or arbitrary file/
network access. Do not run untrusted scripts or scripts that spawn background children.
