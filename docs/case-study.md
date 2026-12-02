[English](case-study.md) · [简体中文](case-study.zh-CN.md)

# Case study: compare a public preview with tampered copies

This walkthrough checks Release Evidence's own public source package. It creates
a local archive from the pinned Git commit, downloads the published ZIP, runs the
downloaded tests, and checks the resulting evidence. Two changed copies must fail.

On 2026-12-02, the public `v0.1.0-preview.2` source package passed 19 tests.
The normal byte comparison passed; changed local and downloaded copies were rejected.
These are historical observations. The steps below generate your own records.

**Matching hashes do not authenticate source, build provenance, or download origin.**
The helper checks supplied test records; it does not rerun or authenticate their
commands. `release_verified` remains `false`, including after a passing check.

## 1. Get the fixed inputs

You need Git, Python 3.11+, and network access to the public GitHub repository.
No account or dependency installation is needed. Start in a new, empty working
directory outside your checkout. Save each Python block under the indicated name
in that directory, then run its command there. Do not use `python -O`, because
these examples use assertions to stop on unexpected results. Use a new directory
for another run; report directories cannot be overwritten.

The fixed inputs are:

- [Release v0.1.0-preview.2](https://github.com/LeeJUNhao791/release-evidence/releases/tag/v0.1.0-preview.2)
- Commit: `c0e55eb6e6bcd3721bd7935b4f5c10d1e4d1e887`
- Asset: `release-evidence-source.zip`
- SHA-256: `75029e9d5232147e3c333e9f3a24c59181caab20b251d38727083533cd4b9a1a`

Save as `prepare_inputs.py`, then run `python prepare_inputs.py`:

```python
import hashlib
from pathlib import Path
import subprocess
import urllib.request
import zipfile

commit = "c0e55eb6e6bcd3721bd7935b4f5c10d1e4d1e887"
expected_sha = "75029e9d5232147e3c333e9f3a24c59181caab20b251d38727083533cd4b9a1a"
repo = "https://github.com/LeeJUNhao791/release-evidence"
url = repo + "/releases/download/v0.1.0-preview.2/release-evidence-source.zip"
Path("inputs").mkdir()
Path("downloads").mkdir()
subprocess.run(["git", "clone", "--depth", "1", "--branch",
                "v0.1.0-preview.2", repo + ".git", "source"], check=True)
actual_commit = subprocess.check_output(
    ["git", "-C", "source", "rev-parse", "HEAD"], text=True).strip()
assert actual_commit == commit, "Git tag no longer matches the pinned commit"
subprocess.run(["git", "-C", "source", "archive", "--format=zip",
                "--prefix=release-evidence/", "--output=../inputs/release.zip",
                commit], check=True)
with urllib.request.urlopen(url, timeout=60) as response:
    downloaded = response.read()
Path("downloads/release-evidence-source.zip").write_bytes(downloaded)
assert hashlib.sha256(downloaded).hexdigest() == expected_sha
assert hashlib.sha256(Path("inputs/release.zip").read_bytes()).hexdigest() == expected_sha
Path("extracted").mkdir()
with zipfile.ZipFile("downloads/release-evidence-source.zip") as archive:
    archive.extractall("extracted")
print("Pinned Git commit and both archive hashes match")
```

The expected commit comes from the selected Git tag, independently of the tool's
manifest. Downloading, checking the pinned hash, and creating the Git archive are
preparation performed by this example, not features of `release_evidence.py`.
Extraction here is for this exact pinned package, not a general untrusted-ZIP workflow.
See [public preview instructions](public-preview.md) for the standalone skill ZIP.

## 2. Run tests and prepare the strict tool manifest

Review `extracted/release-evidence/tests/test_release_evidence.py` and
`extracted/release-evidence/skills/release-evidence/scripts/release_evidence.py`
before running the next block. Tests execute Python with your user permissions;
they also exercise smoke execution using generated fixtures.

The release attachment named `manifest.json` is a distribution inventory.
**It is not the helper's input manifest.** The next block creates a separate
`inputs/manifest.json` following the [strict manifest contract](../skills/release-evidence/references/manifest.md).
The artifact and record both stay inside that manifest's directory.

Save as `collect_record.py`, then run `python collect_record.py`:

```python
import hashlib
import json
from pathlib import Path
import subprocess
import sys

commit = "c0e55eb6e6bcd3721bd7935b4f5c10d1e4d1e887"
command = [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"]
result = subprocess.run(command, cwd="extracted/release-evidence",
                        capture_output=True)
Path("tests.stdout.log").write_bytes(result.stdout)
Path("tests.stderr.log").write_bytes(result.stderr)
record = {"source_commit": commit, "command": command, "exit_code": result.returncode}
Path("inputs/tests.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
print(result.stderr.decode("utf-8", errors="replace"))
assert result.returncode == 0, "Tests failed; inspect the retained logs before continuing"

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

manifest = {
    "schema_version": 1,
    "source_commit": commit,
    "artifact": {
        "path": "release.zip",
        "sha256": digest("inputs/release.zip"),
        "published_url": "https://github.com/LeeJUNhao791/release-evidence/releases/download/v0.1.0-preview.2/release-evidence-source.zip"
    },
    "test_records": [{"path": "tests.json", "sha256": digest("inputs/tests.json")}]
}
Path("inputs/manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
```

Expect `Ran 19 tests` and `OK`. The record contains the actual command and exit
code from this run. Keep its original logs locally; do not substitute a historical
passing record. The helper will check this record without executing that command.

## 3. Compare the original and changed copies

Save as `compare_cases.py`, then run `python compare_cases.py`:

```python
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

commit = "c0e55eb6e6bcd3721bd7935b4f5c10d1e4d1e887"
helper = "extracted/release-evidence/skills/release-evidence/scripts/release_evidence.py"
published = "downloads/release-evidence-source.zip"
shutil.copytree("inputs", "tampered-inputs")
with zipfile.ZipFile("inputs/release.zip") as original:
    with zipfile.ZipFile("tampered-inputs/release.zip", "w") as changed:
        for member in original.infolist():
            data = original.read(member)
            if member.filename == "release-evidence/README.md":
                data += b"\ncase-study mutation\n"
            changed.writestr(member, data)
Path("downloads/tampered.zip").write_bytes(Path(published).read_bytes() + b"changed")

cases = [
    ("normal", "inputs", published, 0,
     ["verified", "supplied_records_checked", "bytes_match", "not_run"]),
    ("changed-local", "tampered-inputs", published, 1,
     ["failed", "not_run", "not_run", "not_run"]),
    ("changed-download", "inputs", "downloads/tampered.zip", 1,
     ["verified", "supplied_records_checked", "failed", "not_run"])
]
summary = []
for name, inputs, download, expected_exit, expected_stages in cases:
    output = "reports/" + name
    result = subprocess.run([
        sys.executable, "-B", helper, "--manifest", inputs + "/manifest.json",
        "--expected-commit", commit, "--published-artifact", download,
        "--output", output], capture_output=True)
    report = json.loads(Path(output, "report.json").read_text(encoding="utf-8"))
    stages = [report[key]["status"] for key in
              ("local_validation", "test_evidence", "download", "smoke")]
    assert result.returncode == expected_exit, result.stderr
    assert stages == expected_stages, report
    assert report["release_verified"] is False
    if report["download"]["status"] != "not_run":
        assert report["download"]["origin_verified"] is False
    summary.append({"case": name, "exit_code": result.returncode,
                    "stages": stages, "release_verified": report["release_verified"]})
Path("case-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
print(json.dumps(summary, indent=2))
```

The local mutation changes a ZIP member but retains the original manifest digest.
The download mutation changes only the separately supplied copy. Neither replaces
the original inputs. The two helper exits of `1` are expected rejections; the
comparison script exits `0` only when all three cases match the expected results.

## Read the result without overstating it

Open `reports/<case>/report.json` for errors and hashes, or `report.md` for stages.
Expected results, also reproduced on 2026-12-02:

| Case | Helper exit | Local validation | Supplied records | Download comparison | Smoke |
| --- | --- | --- | --- | --- | --- |
| `normal` | 0 | `verified` | `supplied_records_checked` | `bytes_match` | `not_run` |
| `changed-local` | 1 | `failed` | `not_run` | `not_run` | `not_run` |
| `changed-download` | 1 | `verified` | `supplied_records_checked` | `failed` | `not_run` |

The failures identify `local artifact SHA-256 mismatch` and
`supplied published artifact SHA-256 mismatch`, respectively.
`origin_verified` stays `false` when download comparison runs;
`release_verified` is `false` in every report.

This detects changed bytes against the supplied digest or comparison copy.
If someone changes an artifact and updates its declared digest, local-only
validation can pass. The helper does not enforce a per-file release inventory,
establish that the recorded tests ran against those bytes, or authenticate the
commit assertion. Retaining a record's hash preserves its bytes, not its truth.

No `--run-smoke` is requested by these three checks. Their `smoke: not_run`
does not mean the tests in step 2 were skipped. For optional smoke execution,
review the [README's execution boundary](../README.md#quick-start) and the manifest
contract first. This case does not establish device acceptance or production readiness.

Reports and test records may contain interpreter paths and other local details.
Share a reviewed summary; do not publish raw logs or report directories unchanged.
