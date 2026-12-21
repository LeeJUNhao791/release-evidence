[English](README.md) · [简体中文](README.zh-CN.md)

# Release Evidence

[![CI](https://img.shields.io/github/actions/workflow/status/LeeJUNhao791/release-evidence/tests.yml?branch=main&label=CI)](https://github.com/LeeJUNhao791/release-evidence/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/LeeJUNhao791/release-evidence?include_prereleases&label=Release)](https://github.com/LeeJUNhao791/release-evidence/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

将预期完整 Git commit、发布文件 SHA-256 与提供的测试记录放在同一份本地证据报告中核对；可选比较单独下载的发布包，或运行明确声明且已审阅授权的 Python 冒烟脚本。**需要 Python 3.11+，仅依赖标准库** — 不登录账号、不联网抓取、不上传文件，也不会创建 GitHub 发布或标签。

> [!IMPORTANT]
> **哈希一致不等于构建来源证明，也不能认证下载来源。**
> 测试记录是调用方提供的断言（检查哈希、commit 一致性与零退出码），不会由本工具重新运行。报告中的 `release_verified` 始终为 `false`，各项检查状态单独标记。

![Release Evidence 通过与失败对比演示](docs/assets/release-evidence-demo.svg)

![release-evidence 15 秒离线 CLI 演示：篡改下载包拦截并阻止冒烟执行（退出码 1）、字节一致与冒烟通过（退出码 0）及拒绝覆盖已有输出目录（退出码 2）](docs/assets/release-evidence-demo.gif)

*编辑后的 15 秒终端回放，渲染自与 [tests/test_release_evidence.py](tests/test_release_evidence.py) 一致的合成夹具上的真实离线 CLI 输出（不联网抓取；`release_verified` 始终为 `false`）。详见[脱敏完整输出](docs/assets/release-evidence-demo-transcript.txt)与[渲染脚本](docs/assets/render_demo.py)。*

## 快速开始

按[清单规范](skills/release-evidence/references/manifest.md)准备 JSON 清单与真实测试记录，并从你要检查的发布版本独立取得预期完整小写 Git commit（40 或 64 位十六进制）：

```sh
python skills/release-evidence/scripts/release_evidence.py --manifest /path/to/manifest.json --expected-commit FULL_COMMIT --output /path/to/new-report
```

- **核对公开下载包（`--published-artifact`）**：先从对应发布地址匿名手动下载公开发布文件，再传入 `--published-artifact /path/to/download.zip`。`bytes_match` 仅表示所提供字节的 SHA-256 与本地构建一致（`origin_verified` 始终为 `false`），工具不抓取 URL，也不验证文件来源。
- **可选冒烟执行（`--run-smoke`）**：仅在你已审阅源码并明确授权运行脚本后，才添加 `--run-smoke`。程序会在新临时目录中校验并解压受限 ZIP（压缩包 `<= 64 MiB`、条目 `<= 1000`、解压总大小 `<= 128 MiB`；拒绝路径穿越、符号链接/特殊文件、加密、重复或大小写冲突路径以及文件/目录同名冲突），再以 `python -I` 运行声明脚本并限制超时（`1–60` 秒）与 `smoke.log` 大小（`<= 1 MiB`）。
- **未传 `--run-smoke` 时不会执行产物中提供的代码。** 即使包含解压校验与 `python -I`，**这也不是安全沙箱**：冒烟脚本仍以当前用户权限与主机环境运行，不可用于不可信脚本或会派生后台子进程的命令。

## 报告阶段与退出码

`report.json` 记录精确哈希、命令、参数与错误详情，`report.md` 提供简明状态表。已有输出目录绝不会被覆盖。

| 阶段字段 | 通过状态 | 检查内容与边界 |
| --- | --- | --- |
| `local_validation` | `verified` | 校验清单格式（`v1`）、commit 匹配、本地产物 SHA-256（`<= 64 MiB`）与测试记录摘要 |
| `test_evidence` | `supplied_records_checked` | 校验 1–100 条 JSON 记录的 commit、非空 `command` 与 `exit_code == 0`（**不会**重跑命令） |
| `download` | `bytes_match` | 对比单独提供的 `--published-artifact` 与本地产物 SHA-256（`origin_verified` 仍为 `false`） |
| `smoke` | `verified` | 仅在 `--run-smoke` 下以 `-I` 运行声明的 `{python}` `.py` 脚本并检查退出码 0、超时与日志上限 |
| `release_verified` | `false`（始终） | 永不为 `true`；仅字节或记录匹配不代表源码溯源或完整发布验收 |

| 退出码 | 含义 |
| --- | --- |
| `0` | 本次**请求的**检查均通过（未请求的阶段保持 `not_run`；不代表完整发布验收通过） |
| `1` | 检查失败并已写入 `report.json` / `report.md`；前序不匹配或失败会阻止后续阶段（`not_run`） |
| `2` | 命令行参数错误或无法创建新输出目录（已有目录内容不会被修改） |

## 作为便携 Agent 技能使用

完整复制 [`skills/release-evidence`](skills/release-evidence) 目录到你的 Agent 技能目录，或直接引用其中的 [SKILL.md](skills/release-evidence/SKILL.md)。目录已包含 `SKILL.md`、`references/manifest.md` 、`scripts/release_evidence.py` 与 `LICENSE`，不会修改任何全局配置。

## 开发、CI 与社区规范

```sh
python -m unittest discover -s tests -v
```

测试全部使用本地生成的夹具，不连接任何远程发布服务。[CI 工作流](.github/workflows/tests.yml) 已配置在 Windows 与 Linux 上运行 Python 3.11 和 3.13；**已配置 CI 不代表远程 CI 已经运行**。

- 规范与清单契约：[SPEC.md](SPEC.md) · [skills/release-evidence/references/manifest.md](skills/release-evidence/references/manifest.md)
- 变更记录：[CHANGELOG.md](CHANGELOG.md)
- 社区与安全：[CONTRIBUTING.md](CONTRIBUTING.md) · [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) · [SECURITY.md](SECURITY.md) · [LICENSE](LICENSE)

## 下载预发布版

[源码包、独立技能包下载说明与 EdgeEval 试用案例](docs/public-preview.md)。

[复现公开包检查：真实测试记录、正常 ZIP 与篡改副本](docs/case-study.zh-CN.md)。
