# Release Evidence

Check release bytes against an expected commit and supplied test records. Optionally compare
a separately downloaded artifact and run a declared, trusted Python smoke script.
Python 3.11+, standard library only. No service accounts or network access required.

**Matching hashes do not prove source/build provenance or authenticate a download.**
Test records are supplied assertions, not tests rerun by this tool. The report always keeps
`release_verified: false` and labels each check separately.

## Quick start

Prepare inputs using the [manifest contract](skills/release-evidence/references/manifest.md).
Get the expected full commit independently from the release you intend to inspect.

```sh
python skills/release-evidence/scripts/release_evidence.py --manifest /path/to/manifest.json --expected-commit FULL_COMMIT --output /path/to/new-report
```

To compare a public release, manually download it anonymously from the intended release URL
first, then add `--published-artifact /path/to/download.zip`. The tool compares supplied bytes;
it does not fetch URLs or establish where that file came from.

After inspecting and authorizing the declared script, add `--run-smoke`. Smoke runs in a
fresh temporary extraction directory with bounded ZIP size, time and captured output.
It still runs with your privileges and environment: **this is not a sandbox**. Do not use
untrusted scripts or commands that spawn background processes. Without the flag no code runs.

Read `report.json` for exact checks and `report.md` for their summary. Existing output
directories are never overwritten. Exit 0 indicates requested checks passed, not release
acceptance. Artifact/record mismatches and failed commands withhold subsequent checks.

## Agent skill

Copy the complete `skills/release-evidence` folder into your agent's skill directory, or
reference its [SKILL.md](skills/release-evidence/SKILL.md) directly. The folder includes all
required helpers and references. This repository does not install anything globally.

## Development

```sh
python -m unittest discover -s tests -v
```

Tests use generated local fixtures; they do not contact a release service. CI is configured
for Windows and Linux with Python 3.11 and 3.13. Configured CI is not a claim that remote CI
has run. See [contributing](CONTRIBUTING.md) and [security](SECURITY.md). MIT licensed.

## 中文说明

这个工具将预期的完整 Git commit、发布文件 SHA-256 和提供的测试记录放在同一份证据报告中。
它会核对这些字段和文件内容，但不会证明“这个 commit 确实构建出了这个文件”，也不会重新运行
测试记录里的命令。`release_verified` 始终为 `false`，各项结果单独标记。

1. 按[清单规范](skills/release-evidence/references/manifest.md)准备 JSON 和真实测试记录，
   从你要检查的版本独立取得预期 commit，然后运行上面的命令。
2. 如需检查公开发布文件，先从对应发布地址匿名手动下载，再传入 `--published-artifact`。
   `bytes_match` 只表示字节摘要一致，不代表下载来源已验证。
3. 只有审阅并明确授权运行脚本后，才加 `--run-smoke`。程序检查 ZIP 路径、文件类型和大小，
   在临时目录运行声明的 Python 脚本并保留退出码和日志；它不是沙箱，不能运行不可信脚本或后台子进程。
4. 查看输出目录里的 JSON/Markdown 报告。已有目录不会被覆盖；失败会阻止后续检查。
   退出码 0 仅代表本次请求的检查通过，不代表完整发布验收通过。

需要 Python 3.11 或更新版本，无第三方依赖。此项目不登录账号、不上传文件、不创建发布或标签。

## Downloadable preview

See [source/skill ZIP instructions and the EdgeEval case study](docs/public-preview.md).
