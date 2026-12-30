# AgentRelay

**让 Codex 与 DeepSeek Harness（DSH）以项目为单位协作，并在额度受限时接续工作。**

[English](README.en.md)

AgentRelay 是一套轻量的本地 Agent 协作协议和 Skill 工作流。它把同一业务项目在两个客户端中的独立工作区配对，利用 DSH 原生 headless CLI 派发任务，并以持久化的任务记录承接进度。它不是新的模型、常驻通信服务或第三方 RPC/MCP Bridge。

## 核心设计

| 机制 | AgentRelay 的约定 |
| --- | --- |
| 双向握手 | Codex 或 DSH 均可发起首次项目接入；每对项目拥有独立共享目录。 |
| 主导权可切换 | 默认由 Codex 规划、委派和验收；用户也可以让 DSH 在自己的项目中独立主导，之后再交回 Codex。 |
| 单向自动调用 | 仅 Codex → DSH headless CLI。DSH 不通过本机制启动或反向调用 Codex。 |
| 持久化交接 | DSH 工作区中的任务记录包含授权、目标、进度、证据、卡点和下一步。双方根据文件恢复工作，不依赖共享聊天记忆。 |
| 权限边界 | 项目接入不等于业务授权。单次获批任务在原范围内跨端沿用；新增范围、费用或运行权限单独确认。 |

主导权切换是由用户触发的工作流，不是自动故障转移，也不需要额外的调度器。设计目标是减少 Codex 的重复探索、人工转述和维护成本，而不是保证每次调用都能节省额度。

## 架构

```mermaid
flowchart TB
    U[用户：选择主导者并授权任务]
    C[Codex 项目]
    D[DSH 交互项目]
    S[独立共享目录 pair.json]
    H[DSH headless 进程]
    R[DSH 项目任务记录及产物]
    U --> C
    U --> D
    C <-->|首次握手| S
    D <-->|首次握手| S
    C -->|获批任务：单向 CLI 调用| H
    H -->|写入进展、证据、卡点| R
    D <-->|手动接续、记录新进展| R
    R -->|恢复额度后读取、复核、接手| C
```

## 重要前提：两个客户端都先建立对应项目

在 Codex 和 DSH 客户端分别创建或打开同一个业务项目的对应项目，两边持有各自的实际工作区。目录不必同名；不能仅凭项目名判断已配对。共享目录必须独立于两边工作区，并专属于这一对项目，不与其他配对混用。

首次接入时，无论由 Codex 还是 DSH 发起，都应主动询问用户指定通信空间，并可根据实际工作区推荐一个独立的目录。例如：

| 用途 | 示例路径 |
| --- | --- |
| Codex 工作区 | `D:\Projects\Codex-Demo` |
| DSH 工作区 | `D:\Projects\DSH-Demo` |
| 推荐共享通信空间 | `D:\AgentRelay-Shared\Demo` |

以上是示例，并非固定地址。发起方应检查共享目录不等于、包含或位于任一工作区之内，同时检查是否已被其他项目配对占用、双方是否可访问。用户确认路径及创建计划后才能创建或复用；不覆盖已有无关内容。接收方握手时核对同一地址，不能另选一个共享目录。

**Codex 启动的是 DSH 的独立 headless 进程，不是 DSH 客户端中的交互会话。** 它不会自动在 DSH 客户端创建可见项目或会话，也不会自动刷新已有聊天的上下文。headless 的产物和进度通过磁盘记录保留，所以需要提前建立对应项目，以便用户日后在 DSH 客户端中接续。

## 安装与使用前准备

当前提供 Windows PowerShell 启动脚本。需自行安装并配置 Codex、DeepSeek Harness CLI 和 DSH 的 headless profile；确认各自可用、共享目录对双方可读。无需额外部署 HTTP/MCP 服务。以下是本地安装步骤，不会自动下载模型、配置账户或启动任务。

1. 克隆仓库（或从 GitHub 下载 ZIP 后解压）。

```powershell
git clone https://github.com/suzannelover/AgentRelay.git
Set-Location AgentRelay
```

2. 将本仓库的 `agent-pair/` 复制至 Codex 用户 Skills 目录。保留现有内部调用名 agent-pair 和磁盘记录路径，兼容已接入的项目。若已存在同名 Skill，先比较、备份，不直接覆盖。

```powershell
$src = (Resolve-Path -LiteralPath ".\agent-pair").Path
$dst = Join-Path $env:USERPROFILE ".codex\skills\agent-pair"
if (Test-Path -LiteralPath $dst) { throw "Already installed: $dst" }
New-Item -ItemType Directory -Force -Path (Split-Path $dst -Parent) | Out-Null
Copy-Item -LiteralPath $src -Destination $dst -Recurse
```

3. 在 DSH 端使用同一份 `SKILL.md`；如该 DSH 版本支持用户 Skill 目录，确认实际目录后复制同一 Skill（不要覆盖已有规则）。无法加载 Skill 时，可以由首次接入提示指导 DSH 完成项目登记。重新打开对应项目会话后，Codex 可调用 `$agent-pair`，DSH 可以通过自然语言提出接入请求。

4. 用 `Get-Command dsh` 和 `dsh --profile headless --help` 确认本机命令及 profile 选项可用；这不代表模型调用已成功。需要真实执行验证时，先单独授权小任务。

## 快速开始

### 1. 任一端发起握手

在 Codex 或 DSH 的目标项目中的任意会话中说：

> 使用 AgentRelay（agent-pair）把当前项目与对方 Agent 的对应项目建立协作。识别当前项目根目录，说明拟使用的独立共享目录和需更新的文件，经我批准后生成对方接入提示。

- 发起方确认当前工作区、对方角色及已知路径；询问用户指定共享目录（可提供推荐地址），取得接入授权后创建配对登记 `pair.json`（唯一配对编号、双方工作区、发起方、待确认状态）。
- 发起方提供一段可直接复制的提示。用户把提示粘贴到另一端的目标项目会话。接收方核对配对编号、双方路径及冲突，登记自己的 `AGENTS.md` 和实际路径，回写确认状态。
- 用户回到发起方说「已接入」，发起方读取共享登记并复核对方确认，在自己的 `AGENTS.md` 中登记入口。

**谁先握手，不决定谁主导。** 默认仍是 Codex。已有双方接入证据且路径吻合时直接沿用，不需要每次任务都重新握手。文件握手只验证接入约定，不等于实时连接或成功执行过模型调用。

### 2. Codex 主导，按需派发给 DSH

Codex 负责目标拆解、上下文、风险和验收；适合交给 DSH 的较大、有边界的任务由用户明确授权后派发。说明目标、输入、写入范围、模型/账户的非敏感标识、费用、风险与验收要求。获批范围由 DSH 沿用，无需重复业务授权。

```powershell
# 示例路径；替换为真实已授权且已配对的目录。
Set-Location -LiteralPath "C:\Projects\DSH-Demo"
& "$env:USERPROFILE\.codex\skills\agent-pair\scripts\launch-worker.ps1" `
  -PromptPath "C:\Projects\Codex-Demo\handoff\task-001.md" `
  -Workspace "C:\Projects\DSH-Demo" `
  -PermissionMode workspace-write
```

启动器核对工作目录、读取 UTF-8 任务提示，并调用 `dsh --profile headless`。每次运行是独立进程；默认 `workspace-write`，不自动提权。同一次授权不重复启动任务。

### 3. 保存可接续的任务记录

DSH 在自己的 `agent-pair/tasks/<任务编号>.md` 中维护一份续办记录，包含目标、授权依据、输入与写入范围、已完成事项、证据、卡点及下一步。参考[任务记录模板](examples/task-record.md)。

在阶段结束或退出前更新记录；Codex 读取同一记录并根据任务风险独立复核产物。退出码不是验收证据。原始产物留在各自工作区，共享目录仅用于配对与约定。

### 4. DSH 接手主导，Codex 恢复后重新接手

例如 Codex 耗尽额度时：

1. 先确认此前 headless 执行已经结束，避免并行重复修改。
2. 打开已配对的 DSH 客户端项目，说「按任务记录续办 task-001」。DSH 读取原授权和进度，继续同一任务；用户也可在 DSH 中明确授权新的工作并让其独立主导。
3. DSH 将新进展、产物、验证结果、卡点与下一步留在同一份任务记录中。新增业务范围另行授权。
4. Codex 恢复额度后，用户在 Codex 对应项目中说「读取 task-001 的记录和实际产物，核对最新状态后继续主导」。Codex 从文件接手，无需用户重述 DSH 做过的事情。

DSH 不反向启动 Codex，也不会自动更新其聊天记录。若新增工作尚未形成任务记录，先在 DSH 工作区留下可定位的记录再交接。主导权变更不扩大授权。

## 权限与失败处理

- 已获批业务范围不因切换 Agent 而自动扩大。运行时权限与业务批准是两件事。
- headless 权限请求不会自动出现在 DSH 或 Codex 的交互会话。若受阻，记录具体操作、路径、原因和断点；由用户决定在哪个交互会话重新发起并处理实际审批。不绕过权限。
- 两边工作区各自保留资料、配置和会话；除明确授权的接入写入外，不应擅自修改对方工作区。不在共享目录或记录中放入凭据。
- 任务记录可能过期；恢复前确认旧进程已停止并核验实际产物。AgentRelay 不是实时双向聊天、自动进程监听、跨 Agent 安全沙箱或额度共享机制。

## 仓库目录

```text
agent-pair/           AgentRelay 的实际 Skill 与启动器
  SKILL.md            项目配对、派发、续办和复核约定
  agents/openai.yaml  Skill 显示与调用提示
  scripts/            Windows headless 启动器
examples/             通用任务记录模板
```

仓库中的历史协议材料并非 AgentRelay 日常工作流所需，不需要安装或运行。

## 验证及使用边界

- 发布版 Windows 启动器已在隔离模拟 DSH 命令中验证 cwd、参数与默认权限。
- 双向发起握手与用户触发的主导权交接是协作约定；不能据此宣称两个方向均已完成本发布版的真实端到端测试。
- 没有宣称对所有 Codex / DSH 客户端版本进行兼容性测试或安全审计。CLI 更新后建议重新验证最小授权任务。
- 仓库提供通用化机制和示例，不包含实际业务记录、媒体、模型、账号凭据或业务授权文件。

## 许可

本仓库当前公开可查看和下载，暂未附带明确的开源许可证。涉及使用、修改或再分发权利，请以仓库所有者授予的许可为准。
