[English](case-study.md) · [简体中文](case-study.zh-CN.md)

# 公开案例：对比预发布包与篡改副本

本案例检查 Release Evidence 自身的公开源码包：从固定 Git commit 生成本地
ZIP，下载发行附件，实际运行下载包中的测试，再核对生成的证据。
两个被修改的副本应当被拒绝。

2026-12-02 的实际验证中，公开 `v0.1.0-preview.2` 源码包的 19 项测试通过。
正常包的字节对比通过，修改本地包或单独下载副本后均被拒绝。
这些是历史结果；下面的步骤会生成你自己的运行记录。

**哈希一致不能认证源码、构建来源或下载来源。**
工具只检查提供的测试记录，不会重跑或认证记录中的命令。
即使检查通过，`release_verified` 也始终为 `false`。

## 1. 获取固定输入

需要 Git、Python 3.11+，以及访问公开 GitHub 仓库的网络连接；无需账号或安装依赖。
在仓库之外新建一个空工作目录。将每段 Python 代码按指定名称保存在该目录，
并始终从该目录运行对应命令。不要使用 `python -O`，因为示例依靠断言在结果
不符时停止。重跑时另建新目录；报告目录不能覆盖。

本案例固定使用：

- [v0.1.0-preview.2 发布页](https://github.com/LeeJUNhao791/release-evidence/releases/tag/v0.1.0-preview.2)
- Commit：`c0e55eb6e6bcd3721bd7935b4f5c10d1e4d1e887`
- 发行附件：`release-evidence-source.zip`
- SHA-256：`75029e9d5232147e3c333e9f3a24c59181caab20b251d38727083533cd4b9a1a`

保存为 `prepare_inputs.py`，运行 `python prepare_inputs.py`：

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

预期 commit 通过选定的 Git 标签独立核对，不从待检工具清单中推定。
下载、核对固定摘要、生成 Git archive 都是本示例的准备步骤，
不是 `release_evidence.py` 的功能。此处的解压仅针对这个固定摘要的包，
不是通用的不可信 ZIP 处理流程。独立技能包的用法见[公开预发布说明](public-preview.md)。

## 2. 真实运行测试，准备严格工具清单

执行下一段之前，先审阅：

- `extracted/release-evidence/tests/test_release_evidence.py`
- `extracted/release-evidence/skills/release-evidence/scripts/release_evidence.py`

测试会以当前用户权限执行 Python，也会通过生成的夹具测试冒烟执行功能。

发行附件中的 `manifest.json` 是发行文件清单，**不是工具输入清单**。
下一段会按照[严格清单契约](../skills/release-evidence/references/manifest.md)
单独生成 `inputs/manifest.json`。产物与测试记录都放在该清单所在目录内。

保存为 `collect_record.py`，运行 `python collect_record.py`：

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

预期输出包含 `Ran 19 tests` 和 `OK`。测试记录保存这次实际执行的命令与退出码。
在本地保留原始日志，不要拿历史通过记录代替本次测量。
随后工具消费这份记录时，只检查记录，不会再次执行其中的命令。

## 3. 对比原包与修改后的副本

保存为 `compare_cases.py`，运行 `python compare_cases.py`：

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

本地篡改样本修改 ZIP 内的 README，但保留原清单摘要。
下载篡改样本只改动单独提供的下载副本。原始输入不会被替换。
两个工具退出码 `1` 都是预期拒绝；只有三个案例都符合预期，
对比脚本才会以 `0` 退出。

## 如何解读结果

打开 `reports/<case>/report.json` 查看错误与摘要，或打开 `report.md` 查看各阶段。
以下预期结果也在 2026-12-02 按本文步骤重新验证：

| 案例 | 工具退出码 | 本地校验 | 提供的测试记录 | 下载字节对比 | 冒烟 |
| --- | --- | --- | --- | --- | --- |
| `normal` | 0 | `verified` | `supplied_records_checked` | `bytes_match` | `not_run` |
| `changed-local` | 1 | `failed` | `not_run` | `not_run` | `not_run` |
| `changed-download` | 1 | `verified` | `supplied_records_checked` | `failed` | `not_run` |

两个失败分别对应 `local artifact SHA-256 mismatch` 和
`supplied published artifact SHA-256 mismatch`。
执行下载对比时，`origin_verified` 仍为 `false`；
所有报告的 `release_verified` 都为 `false`。

这证明工具可以相对所提供的摘要或对照文件发现字节变化。
如果同时修改产物和声明摘要，仅本地校验仍可能通过。
工具不执行发行清单的逐文件核对，不证明记录中的测试确实针对这些字节运行过，
也不认证 commit 断言。记录摘要能保留记录字节，不能证明记录内容属实。

这三个检查均未请求 `--run-smoke`。报告中的 `smoke: not_run`
不表示第 2 步没有运行测试。若要增加冒烟执行，先阅读
[README 中的执行边界](../README.zh-CN.md#快速开始)和清单契约。
本案例不证明真实设备验收通过或已达到生产可用标准。

报告和测试记录可能含有解释器路径等本机信息。
对外分享前应审阅并整理摘要，不要原样发布日志或报告目录。
