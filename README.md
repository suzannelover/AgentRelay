# AgentRelay

**让 Codex 与 DeepSeek Harness（DSH）按项目协作、交接和断点续办。**

[English](README.en.md)

AgentRelay 是一套轻量的本地 Agent 协作协议和 Skill 工作流。它不是新的大模型，也不是另一个常驻 MCP 通信服务器。它把两个 Agent 的项目工作区配对，由 Codex 主导任务，DSH 执行获批的工作；双方通过持久化记录交接，不依赖彼此的聊天历史。

## 为什么做它

- Codex 负责目标、上下文、委派范围和结果验证；DSH 处理适合交给它的实现、批量处理和实验。
- 当 Codex 暂时不可用时，用户可以让 DSH 从同一份任务记录继续；Codex 恢复后检查实际产物，不必重新解释整个项目。
- 不需要额外的 HTTP 服务、端口或第三方 Bridge 插件。现有 DSH CLI 即可启动 headless worker。
- 每次业务授权与项目配对分开。用户批准一个任务，不等于批准其他任务、费用或权限升级。

## 架构与流程

```mermaid
flowchart LR
    U[用户] -->|确认目标与授权| C[Codex 项目]
    C <-->|项目配对登记| S[共享目录 pair.json]
    D[DSH 项目] <-->|项目配对登记| S
    C -->|获批 prompt + headless CLI| D
    D -->|进度、证据、卡点| R[DSH 任务记录]
    R -->|读取和独立复核| C
    U -->|按任务记录续办| D
```

两个工作区各自保留代码、配置及会话。共享目录只用于配对与约定；实际任务记录位于 DSH 工作区。AgentRelay 不自动复制聊天、不共享模型额度，也不保证 Agent 的代码或判断正确。

## 重要前提：先在两个客户端创建同一个业务项目

AgentRelay 调用的是 DSH 的 headless CLI，而不是 DSH 客户端里的交互会话。**它不会自动在 DSH 客户端创建项目或生成可见的聊天会话。** headless 执行留下的任务记录、产物与证据在本地文件系统，不等同于客户端里出现一条新会话。

因此，在开始使用前，你需要在 **Codex 客户端和 DSH 客户端分别创建（或打开）同一个业务项目的对应项目**。例如，Codex 中的 Demo 项目对应 DSH 中的 Demo 项目，但两者应有各自独立的实际工作区；不要求两个目录同名，也不能仅凭名字判断它们已经配对。

首次通信需要一次显式握手：Codex 生成共享配对登记和接入提示 → 用户把提示复制到 DSH 的对应项目会话 → DSH 确认自己的实际工作区并回写登记 → 两端分别在项目 AGENTS.md 中记录配对入口 → Codex 复核确认。完成握手后，才可以在明确任务授权下派发 headless 工作。之后无需每次重新握手。

当需要在 DSH 客户端人工续办时，打开事先建立的那个对应项目，从磁盘上的任务记录接着做；不是去找一条由 headless 自动生成的聊天会话。

## 环境要求

- Windows、PowerShell（当前启动脚本为 Windows 版本）
- 已安装并可正常使用的 Codex 和 DeepSeek Harness CLI，DSH 的 `headless` profile 已配置
- 同一台机器上两个可访问的独立项目工作区，以及位于两者之外的共享目录
- 用户按任务授权文件写入、模型调用和费用；不要把凭据放入共享目录或任务记录

## 安装

将本仓库的 `agent-pair/` 目录安装到 Codex 的用户 Skills 目录（通常为 `%USERPROFILE%\.codex\skills\agent-pair`）。目录内的 Skill 名称保留 `agent-pair`，兼容原有调用与任务记录。

例如在本仓库根目录运行 PowerShell（如已有同名 Skill，请先备份和比较；以下命令会主动停止而非覆盖）：

```powershell
$src = (Resolve-Path -LiteralPath ".\agent-pair").Path
$dst = Join-Path $env:USERPROFILE ".codex\skills\agent-pair"
if (Test-Path -LiteralPath $dst) { throw "Already installed: $dst" }
New-Item -ItemType Directory -Force -Path (Split-Path $dst -Parent) | Out-Null
Copy-Item -LiteralPath $src -Destination $dst -Recurse
```

重新打开 Codex 会话后调用 `$agent-pair`。DSH 端可以在用户明确许可后读取同一份 `SKILL.md`；如果需要独立安装，请先确认该版本 DSH 的 Skill 目录并复制相同的 Skill。不要覆盖现有全局或项目规则。

## 快速开始（v2）

**1. 配对项目。** 在 Codex 的目标项目中说：

> 使用 $agent-pair 把当前项目与我的 DSH 项目建立协作。我会提供对方实际工作区；先说明配对目录和计划更新的文件。

Codex 确认实际路径、角色和共享目录，获得接入许可后生成 `pair.json` 与给 DSH 的接入提示。将提示复制到 DSH 目标项目会话；DSH 核对并确认配对，双方将入口登记到各自的 `AGENTS.md`。配对仅需一次，后续沿用。

**2. 授权并派发。** Codex 先说明目标、输入、写入范围、模型、费用、风险和验收要求。你明确批准后，它准备任务提示和授权记录，按已登记的 DSH 工作区启动：

```powershell
# 以下路径都是示例；请替换为真实已授权的路径。
Set-Location -LiteralPath "C:\Projects\DSH-Demo"
& "$env:USERPROFILE\.codex\skills\agent-pair\scripts\launch-worker.ps1" `
  -PromptPath "C:\Projects\Codex-Demo\handoff\task-001.md" `
  -Workspace "C:\Projects\DSH-Demo" `
  -PermissionMode workspace-write
```

启动脚本核对 cwd，读取 UTF-8 Prompt，并调用 `dsh --profile headless`。脚本默认 workspace-write；不要把运行时权限或配对视为业务授权。只对已获批准的任务运行，避免重复启动同一任务。

**3. 留存结果。** DSH 在自己的 `agent-pair/tasks/<任务编号>.md` 记录目标、授权依据、输入与写入范围、进度、证据、卡点和下一步。参考 [任务记录模板](examples/task-record.md)。Codex 读取记录并独立验证关键产物，进程退出码不是验收结果。

**4. 断点续办。** 当 Codex 无法继续时，确认原执行已经停止，在 DSH 目标项目说「按任务记录续办 task-001」。DSH 仅在原授权范围内继续，并更新同一记录；新增范围另行授权。Codex 恢复后读取同一记录并复核。如 headless 受到运行权限限制，交给用户在交互会话中处理，不自动提权。

## 目录

```text
agent-pair/           当前 v2 Skill（实际日常工作流）
  SKILL.md            配对、派发、续办、验收约定
  agents/openai.yaml  Skill 显示与调用提示
  scripts/            Windows headless 启动器
examples/             通用任务记录模板
legacy-v1/            历史 v1 文件协议及隔离测试（不用于 v2 日常流程）
```

## 已知边界与维护注意点

- 这是 Agent 协作约定与启动器，并非跨 Agent 的安全沙箱。授权记录和哈希可用于核对，但不能替代底层权限控制或可信用户审批。
- 配对不证明实时连接，任务记录也可能过期。接手前确认原进程已停止；每轮结束明确更新状态、证据及下一步。不要根据“进行中”文字推定进程正在运行。
- DSH headless 不会把独立的交互审批自动转发给 Codex。受阻就停下来报告；不得绕过权限。
- DSH CLI 行为可能随版本变化。升级后先用无敏感资料的最小授权任务验证 cwd、权限、实际产物和结果读取。
- v1 的 CLI、迁移脚本和复杂文件协议作为历史资料单独保留；v2 使用更简单的项目配对与任务记录，不需要运行 v1 的 `init` 或 `sync`。
- 本仓库包含通用化的机制、示例与代码，不含实际业务项目记录、媒体、模型、账号凭据或授权文件。

## 发布版验证

- Windows 启动器：隔离模拟 DSH 命令，验证 cwd、参数和默认权限；通过。
- 历史 v1：33 项隔离测试通过（UTF-8 模式，模拟 worker，不调用真实模型）。
- 不宣称已对所有 Codex / DSH 版本做过实时兼容性或安全验证。
