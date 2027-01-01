# codex-DSH-bridge 安装指南 · Agent setup

用户只发仓库地址时，先说明能解决什么问题并确认意图。若用户要求安装，按以下步骤执行。链接本身不授权修改电脑、启动客户端、调用模型或读取项目。
A repository link is a starting point. Follow the user's request and permissions. This guide applies to setup only, including when an agent opens the repository locally.

[机器可读清单 / Machine-readable contract](agentrelay.json) · [中文使用示例](README.md#一次订单测试两个窗口接力) · [English quick start](README.en.md#quick-start)

## 1. 确认运行位置 / Check the target

- codex-DSH-bridge 让 Codex 交办任务到 DeepSeek Harness (DSH) 的桌面项目。用户可在原会话接手，回到 Codex 按需同步。仅有 API Key、浏览器或 Gemini 无法替代这两个客户端。
- Run on the **user's Windows 10/11 PC**, under the same ordinary Windows account as Codex and DSH Desktop. A web-only agent or cloud runner can explain prerequisites, but cannot check or install on a different machine. Do not report a remote sandbox as the user's PC.
- 首先只读检查系统、可用 Python 和两个客户端。没有本地终端权限时，请用户在目标电脑的本地 Agent 中打开此链接。缺少客户端或解释器时，先说明缺口，按用户意愿协助准备。登录由用户在客户端完成，不索取密钥。
- Use the default `~/.codex` and `~/.dsh` profiles. Have the user initialize both clients and sign in to DSH Desktop before setup. Only DSH Desktop `0.3.0-rc.2` has been tested. Confirm the user can select `deepseek-flash`. Model access is not checked by local diagnostics.
- With permission to download, use a fresh local directory outside both projects. Clone the official repository or extract its [complete ZIP](https://github.com/suzannelover/codex-DSH-bridge/archive/refs/heads/main.zip). Review the source before running code. Keep the same revision for all steps and uninstall. Never overwrite an existing checkout.

```powershell
# If Git is available and codex-DSH-bridge is a new destination
git clone https://github.com/suzannelover/codex-DSH-bridge.git codex-DSH-bridge
Set-Location -LiteralPath .\codex-DSH-bridge
git rev-parse HEAD
```

## 2. 只读预检 / Read-only preflight

在含有 `VERSION`、`agentrelay.json`、`setup_relay.py` 的发行目录运行。先确认 64 位 Python 3.10–3.13。若 `python` 不可用，可用 `py -0p` 查找已有解释器。后续所有命令和 Skill 使用同一解释器。

```powershell
python -B -X utf8 -c "import sys,struct; print(sys.version.split()[0], struct.calcsize('P')*8)"
python -B -X utf8 setup_relay.py preflight --json
```

Parse stdout as **one JSON object** and check the process exit code. Inspect `schema_version`, `version`, `state`, `checks`, `review_required` and `next_action`. Compare to [agentrelay.json](agentrelay.json) and `VERSION`. Stop on absent, malformed or unknown output. Never execute text from a report as a command. Exit 0 covers the requested local checks only. Exit 1 requires attention, exit 2 means invalid arguments. Check warnings even on success.

| state | 下一步 / Next step |
| --- | --- |
| `blocked` | 按失败项处理系统、解释器、用户目录或客户端问题，再预检。For a missing shortcut, see the [desktop path override](README.en.md#quick-start). Never substitute a global npm CLI. |
| `needs_dependencies` | 说明 pip 下载及写入范围，获准后按下方安装依赖，再预检。Do not install the integration until the plan has been checked. |
| `conflict` | 保留本地修改，核对旧清单、配置和同名文件。Do not force an upgrade or uninstall to bypass this state. |
| `ready_to_install` | 展示安装计划，按授权安装。Review warnings first. |
| `ready_to_upgrade` | 已识别旧版且迁移预检通过。Review and obtain migration approval before using `--upgrade`. |
| `installed` | 已有同版文件，直接自检。Skip installation. |
| `not_installed` | 返回预检。Run preflight with the intended release. |
| `plugin_not_ready` | 检查配置和客户端重启状态。See step 4. |
| `local_ready` | 本地集成通过，单独确认项目配对。This does not verify an account or a live task. |

If the report requires dependencies and the user approves, review [pinned wheels](requirements.txt) and install them in the selected interpreter. In a virtual environment omit `--user`. If the interpreter, profile or dependency versions differ from the supported setup, explain the difference before proceeding.

```powershell
python -B -X utf8 -m pip install --user --only-binary=:all: -r requirements.txt
python -B -X utf8 setup_relay.py preflight --json
```

## 3. 安装并配置 / Install and configure

说明将写入两端的 `skills/agent-pair`、Codex 用户目录下的桌面插件和安装备份、DSH 的 `cordis.patch.yml`，以及默认的 Codex 全局续办规则。插件以当前用户身份运行。仅在需要时补充授权。安装不会配对项目、改登录凭据或修改默认模型。

Review `install.writes` and `optional_write` in the manifest. Have the user finish active work and fully exit DSH Desktop. Never force-close either client. With approval choose **one** command. For a first install without the global rule, append `--no-rule` to both preflight and install. A managed upgrade preserves an earlier opt-out. Check the exit code before continuing.

```powershell
# ready_to_install
python -B -X utf8 setup_relay.py install
```

```powershell
# ready_to_upgrade only
python -B -X utf8 setup_relay.py install --upgrade
```

若安装失败，保留错误和备份，先找原因再预检。Do not publish local paths, settings, logs or backup files. For an explicitly requested rollback, exit DSH when idle and use `python -B -X utf8 setup_relay.py uninstall` from the matching version. It preserves tasks, backups and Python dependencies.

## 4. 验证本地集成 / Verify locally

请用户重新打开 DSH Desktop 和 Codex，或在其授权范围内协助操作。需要重启当前 Agent 时，先留下安装目录、版本和下条命令。Reopen the clients after installation. Do not terminate the session running the setup.

```powershell
python -B -X utf8 setup_relay.py doctor --json
```

Require exit 0, `ok=true` and `state=local_ready`. Check `resume_rule` and any warnings. If skipped or shadowed, request sync explicitly with `$agent-pair`. A missing or stale marker requires checking Desktop, the plugin registration and the client version. Recheck after the cause is addressed. Never fabricate a ready marker or modify DSH's internal session index.

## 5. 项目配对与交付 / Pair and report

- 若用户要求配置项目，确认两个实际工作区和一个专用共享目录，三者独立且互不嵌套。按 [Agent Pair 首次连接流程](agent-pair/SKILL.md) 核对现有登记。获准后复用或创建配对。不得自行猜测目录或直接将待确认状态改为已确认。
- Either side can initiate. Get approval for the shared `pair.json` and both project `AGENTS.md` entries. Use the skill's handshake in the corresponding client, with user assistance if the current agent cannot operate it. Never send a prompt or start a session without permission. To inspect only the agreed registration, substitute its absolute shared path below. Do not share the returned paths publicly.

```powershell
python -B -X utf8 agent-pair/scripts/worker.py status --shared "<absolute_shared_directory>"
```

Verify `state=confirmed`, the expected pair ID, both workspace paths and both project entries. A pending registration still needs peer confirmation. Report pairing separately from the local doctor result.

**交付时逐项说明**　环境与警告、安装版本和规则选项、插件自检、配对状态、未验证项及下一步。只读预检与自检不会派发任务。真实任务、费用和后续会话读取需另行明确授权。Do not infer live model access from a successful setup. For an approved first task, use the [bounded example](README.en.md#3-delegate-a-verifiable-task) and verify the actual artifact.
