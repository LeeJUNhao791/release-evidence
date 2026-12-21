[English](README.md) · [简体中文](README.zh-CN.md)

# Release Evidence

[![CI](https://img.shields.io/github/actions/workflow/status/LeeJUNhao791/release-evidence/tests.yml?branch=main&label=CI)](https://github.com/LeeJUNhao791/release-evidence/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/LeeJUNhao791/release-evidence?include_prereleases&label=Release)](https://github.com/LeeJUNhao791/release-evidence/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Check release artifact SHA-256 hashes and supplied test records against an independently obtained expected commit, optionally compare a separately downloaded artifact, and run a declared, trusted Python smoke script. **Python 3.11+**, standard library only — no service accounts, uploads, tags, releases, or network access.

> [!IMPORTANT]
> **Matching hashes do not prove source/build provenance or authenticate a download.**
> Supplied test records are assertions checked for schema, commit match, and recorded zero exit code — not tests rerun by this tool. `release_verified` always stays `false`, and each check stage is reported separately.

![Release Evidence PASS vs FAIL CLI demo](docs/assets/release-evidence-demo.svg)

![15-second offline CLI replay of release-evidence catching a tampered download and withholding smoke (exit 1), verifying matching bytes and smoke (exit 0), and refusing to overwrite an existing output directory (exit 2)](docs/assets/release-evidence-demo.gif)

*15-second edited replay of actual CLI output on synthetic fixtures matching [tests/test_release_evidence.py](tests/test_release_evidence.py) (no network fetch; `release_verified` stays `false`). See the [sanitized transcript](docs/assets/release-evidence-demo-transcript.txt) and [renderer script](docs/assets/render_demo.py).*

## Quick start

Prepare inputs using the [manifest contract](skills/release-evidence/references/manifest.md) and obtain the expected full lowercase Git commit (`40` or `64` hex chars) independently from the release you intend to inspect:

```sh
python skills/release-evidence/scripts/release_evidence.py --manifest /path/to/manifest.json --expected-commit FULL_COMMIT --output /path/to/new-report
```

- **Compare a public release download**: manually download the public artifact anonymously from the intended release URL first, then add `--published-artifact /path/to/download.zip`. The tool checks supplied bytes (`download.status: "bytes_match"`, `origin_verified: false`); it does not fetch URLs or establish where the file came from.
- **Opt-in smoke execution (`--run-smoke`)**: only after inspecting and authorizing the declared Python script, add `--run-smoke`. Smoke extracts the bounded ZIP into a fresh temporary directory with strict archive limits (`<= 64 MiB` archive, `<= 1000` entries, `<= 128 MiB` expanded; rejects traversal, symlinks/special files, encryption, duplicate/case-colliding entries, and file/directory collisions) and runs `python -I` with bounded time (`1–60s`) and `<= 1 MiB` `smoke.log`.
- **Without `--run-smoke`, no artifact-supplied code executes.** Even with extraction validation and `python -I`, **this is not a sandbox**: smoke runs with your user privileges and host environment. Do not run untrusted scripts or scripts that spawn background processes.

## Report stages & exit codes

Read `report.json` for authoritative hashes, commands, and errors, and `report.md` for the summary table. Existing `--output` directories are never overwritten.

| Stage | Passing status | What it verifies (and does not verify) |
| --- | --- | --- |
| `local_validation` | `verified` | Manifest schema (`v1`), commit match, local artifact SHA-256 (`<= 64 MiB`), and supplied test-record hashes |
| `test_evidence` | `supplied_records_checked` | 1–100 JSON records match expected commit, nonempty `command`, and `exit_code == 0` (commands are **not** rerun) |
| `download` | `bytes_match` | Optional `--published-artifact` bytes match local artifact SHA-256 (`origin_verified` remains `false`) |
| `smoke` | `verified` | Optional `--run-smoke` executes declared `{python}` `.py` member with `-I` and exits `0` within timeout/log limits |
| `release_verified` | `false` (always) | Never set to `true`; matching bytes/records are not provenance or release acceptance |

| Exit code | Meaning |
| --- | --- |
| `0` | All **requested** checks passed (omitted stages remain `not_run`; not release acceptance) |
| `1` | A check failed and `report.json` / `report.md` were written; artifact/record mismatches or failures withhold subsequent stages (`not_run`) |
| `2` | Invalid arguments or `--output` setup failure (existing output directories are untouched) |

## Portable agent skill

Copy the complete [`skills/release-evidence`](skills/release-evidence) folder into your agent's skill directory, or reference its [SKILL.md](skills/release-evidence/SKILL.md) directly. The folder includes `SKILL.md`, `references/manifest.md`, `scripts/release_evidence.py`, and `LICENSE`, and installs nothing globally.

## Development, CI & community

```sh
python -m unittest discover -s tests -v
```

Unit tests use generated local fixtures and never contact a release service. [CI](.github/workflows/tests.yml) is configured for Windows and Linux with Python 3.11 and 3.13; **configured CI is not a claim that remote CI has run**.

- Specification & manifest contract: [SPEC.md](SPEC.md) · [skills/release-evidence/references/manifest.md](skills/release-evidence/references/manifest.md)
- Release history: [CHANGELOG.md](CHANGELOG.md)
- Community & policy: [CONTRIBUTING.md](CONTRIBUTING.md) · [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) · [SECURITY.md](SECURITY.md) · [LICENSE](LICENSE)

## Downloadable preview

[Source/skill ZIP instructions and EdgeEval case study](docs/public-preview.md).

[Reproduce a public-package check: real test records, normal ZIP, and tampered copies](docs/case-study.md).
