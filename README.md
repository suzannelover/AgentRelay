# AgentRelay

[English](README.en.md) · [快速开始](#快速开始) · [任务记录模板](examples/task-record.md) · [Skill](agent-pair/SKILL.md)

**让 Codex 交办，让你在 DeepSeek Harness（DSH）接手，再把最新决定和进度带回 Codex。**

比如你让 Codex 把一项测试交给 DSH。测试跑到一半，你在 DSH 里取消方案 A，改用方案 B，又补了一轮验证。第二天回到 Codex，你只想说一句「继续昨天的测试」。AgentRelay 要解决的就是这一步交接，避免 Codex 沿着已经取消的方案继续做。

> [!IMPORTANT]
> **当前仓库提供 v2 基础版。** 下载后可以配对项目、通过 DSH 命令行在后台交办、按任务记录接续工作。下文同时介绍已在本地验证的 **v2.3 完整版**。桌面插件、`desktop.py` 和 `handoff.py` 尚未随本仓库提供。只复制这里的 Skill 无法启用桌面接手或对话增量同步。

## 选择适合你的工作方式

| 能力 | 仓库 v2 基础版 | 本地 v2.3 完整版 |
| --- | --- | --- |
| Codex 或 DSH 发起项目配对 | 支持 | 支持，沿用 v2 登记 |
| Codex 经批准交办给 DSH | 独立 headless 进程 | 默认进入对应桌面项目，保留后台路径 |
| 在 DSH 找到任务 | 从任务编号和文件定位 | 在项目侧栏打开 `Codex · 任务编号` |
| 改变执行方向 | 等后台执行停止后按记录续办 | 可在原会话运行时插话，或结束后继续对话 |
| Codex 恢复工作 | 读取任务记录，复核产物 | 额外读取新增对话、运行进度和上次交接摘要 |
| DSH 自动反向调用 Codex | 不支持 | 不支持 |

项目名是 **AgentRelay**，Skill 调用名保留为 `$agent-pair`。你可以在任一端主导下一阶段工作。自动派发目前只支持 **Codex → DSH**，切换主导者由你决定。

## 快速开始

以下步骤适用于仓库中的 **v2 基础版**。准备 Windows、PowerShell、Codex 和已配置好 `headless` profile 的 DSH CLI。桌面端已登录时，仍需单独确认该 profile 可以认证。模型调用可能消耗账户额度。

### 1. 安装 Skill

```powershell
git clone https://github.com/suzannelover/AgentRelay.git
Set-Location AgentRelay
$src = (Resolve-Path -LiteralPath '.\agent-pair').Path
$dst = Join-Path $HOME '.codex\skills\agent-pair'
if (Test-Path -LiteralPath $dst) { throw "Already installed: $dst" }
New-Item -ItemType Directory -Force -Path (Split-Path $dst -Parent) | Out-Null
Copy-Item -LiteralPath $src -Destination $dst -Recurse
Get-Command dsh
```

已有同名 Skill 时先比较并备份，避免覆盖定制或更新的版本。DSH 支持用户 Skill 时，可将同一目录复制到它实际使用的技能目录。若无法加载 Skill，可按下一步的接入提示完成登记。重新打开项目会话后使用。找到 `dsh` 命令仅说明入口存在，首次实测请使用单独授权的无敏感数据小任务。

### 2. 配对两个项目

在两个客户端中分别打开同一业务项目的独立工作区。另选一个双方可访问、专属于这对项目的共享目录，三个目录互不嵌套。

| 位置 | 示例 | 保存内容 |
| --- | --- | --- |
| Codex 项目 | `D:\Projects\Demo-Codex` | 计划、授权依据和派发记录 |
| DSH 项目 | `D:\Projects\Demo-DSH` | 任务记录、测试结果及其他产物 |
| 共享目录 | `D:\AgentRelay-Shared\Demo` | 项目配对登记 `pair.json` |

在任一端的项目会话里发起配对。

> 请使用 AgentRelay（agent-pair）把当前项目和另一个客户端的对应项目配对。先核对双方根目录，告诉我建议的共享目录和将修改的文件。经我确认后，生成给对方的接入提示。

批准后，发起方创建待确认的 `pair.json`。把生成的提示粘贴到另一端的目标项目，待对方核对路径、登记 `AGENTS.md` 并回写确认后，回到发起方说「已接入」。发起方复核登记并保存本端入口。路径与配对编号吻合时可以复用。

配对只建立工作区对应关系。它不会复制代码、同步两个目录、共享账户或自动授权模型调用。

### 3. 交办一项可核验的任务

在 Codex 项目里给出明确的输入、边界和验收条件。

> 把 demo-check 交给 DSH。只读 DSH 工作区的 samples/demo.csv，统计数据行数，把结果写到 results/count.txt，进度写入 agent-pair/tasks/demo-check.md。不要修改输入文件。先说明账户、费用、权限和检查方式，等我批准再执行。

批准后，Codex 从登记的 DSH 根目录运行 [PowerShell 启动器](agent-pair/scripts/launch-worker.ps1)，默认使用 `workspace-write`。后台进程独立运行。DSH 在 `agent-pair/tasks/<任务编号>.md` 中记录目标、授权范围、进展、证据、卡点及下一步。可直接使用[任务记录模板](examples/task-record.md)。

### 4. 在两个客户端之间接续工作

- **转到 DSH**　确认后台进程已停止，在对应项目说「按任务记录续办 demo-check，保留已完成的结果，把新增决定和进度写回原记录」。
- **回到 Codex**　说「继续 demo-check，先读最新记录，独立核对输入行数和输出文件，再告诉我还有什么没完成」。

基础版依靠文件交接。只在聊天里说过的变更需要补进记录。后台进程的权限请求不会自动转到桌面输入框，遇阻时请保留断点，确认进程状态后再处理。

## v2.3 完整版如何接手

以下为本地实现的工作流程。v2.2 增加了桌面会话，v2.3 在同一会话上增加按需增量同步。

```mermaid
sequenceDiagram
    actor U as 用户
    participant C as Codex
    participant D as DSH 桌面项目
    participant R as 本地会话与任务记录
    U->>C: 批准交办及跟踪范围
    C->>D: 在对应项目创建任务会话
    U->>D: 运行中取消 A，改用 B
    D->>R: 保存对话、执行进度与成果路径
    U->>D: 在原会话追加一轮验证
    D->>R: 更新历史和任务记录
    U->>C: 继续昨天的测试
    C->>R: 按任务读取未核对的变化
    R-->>C: 新增消息、状态和记录变化
    C->>C: 复核产物，保存摘要与读取位置
    C-->>U: 说明最新决定、证据及下一步
```

**桌面交办。** 本地插件通过文件收取获批任务，不开放网络端口。每个新任务对应一个普通桌面会话，使用已登录的 DeepSeek 账户。插件只投递首条消息，用户随后在 DSH 原会话中操作。初次派发的结束回执只能说明首轮状态。

**按需同步。** Codex 续办时先检查当前项目的配对标记，无关项目静默跳过。授权范围内，`handoff.py read` 按页返回上次摘要、新增用户文字、可见回复、轮次状态和任务记录变化。它不会持续轮询，也不会主动向 DSH 发消息。另开的无关聊天、模型内部推理和附件正文不进入同步结果。

**确认后再推进。** Codex 核对用户改向和实际文件后，通过 `ack` 保存累计摘要与读取位置，再次读取直到没有新增。交接文件保留在 Codex 项目的 `.agent-pair/<配对编号>/handoff-v23/<任务编号>.json`。若读取中断，未确认的内容仍可重读。历史被改写、会话与项目不符或仍可能存在并行写入时，先查明原因，再继续相关操作。

## 验证范围与其他 Agent

- **仓库基础版**的 Windows 启动器使用模拟 DSH 命令检查过工作目录、参数和默认权限。请在自己的环境中验证 CLI 版本与认证。
- **本地完整版**在 Windows、DSH Desktop `0.3.0-rc.2` 上验证了真实桌面交办、运行中从 A 改到 B 和原会话续办。增量同步使用这段真实历史离线回放，读到了只出现在聊天里的校验信息。再次读取时新增事件为零，交接摘要保留。两端各通过同一组 28 项自动化测试。读取器依赖 DSH v4 日志格式和 Python `zstandard`，客户端升级后需要复测。
- **Gemini / Google Antigravity** 暂无内置适配。[Antigravity CLI](https://antigravity.google/docs/cli/headless/) 提供按会话编号续办的接口。可以手动沿用任务记录模板。要实现 Codex 与 Gemini、Gemini 与 DSH 的自动协作，需要适配具体客户端的项目定位、任务启动、会话恢复、权限和进度读取。仅更改 Agent 名称无法启用这些功能。

## 权限与隐私

- 配对、派发、后续对话读取分别明确范围。交办前说明模型与账户、可能费用、允许读写的路径、跟踪范围及验收方法。切换客户端不会扩大授权。
- 同一次启动授权只投递一次。超时先核查，避免重复执行。退出码或聊天中的「完成」都不能代替实际成果。
- 保持共享目录和本地插件目录仅对可信用户开放。不要把凭据、授权原文、私有会话、交接摘要或实际项目数据提交到公开仓库。

## 许可

本仓库尚未附带明确的开源许可证。使用、修改和再分发请遵循仓库所有者授予的许可。
