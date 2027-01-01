# codex-DSH-bridge v2.3.2

**让 Codex 把关，让 DeepSeek 干活。额度用完，随时接力。切回 Codex，无需从头解释。**

codex-DSH-bridge 是一款 Windows 上的轻量协作工具，让 OpenAI Codex 把任务交给 DeepSeek Harness（DSH）桌面版。你可以直接在 DSH 原会话接手，回到 Codex 时按需同步新决定和工作进度。

本项目的仓库是 [suzannelover/codex-DSH-bridge](https://github.com/suzannelover/codex-DSH-bridge)，安装后的技能名是 `agent-pair`。

<picture>
  <source media="(max-width: 640px)" srcset="assets/relay-zh-mobile.svg">
  <img src="assets/relay-zh.svg" width="100%" alt="Codex 负责方案与验收，DSH 执行批量测试。你可以直接插话，额度用完就在 DSH 继续，恢复后让 Codex 同步决定并核对结果。">
</picture>

[下载 Windows 版 ZIP](https://github.com/suzannelover/codex-DSH-bridge/archive/refs/heads/main.zip) · [核心价值](#为什么使用-codex-dsh-bridge) · [使用示例](#一次订单测试两个窗口接力) · [快速开始](#快速开始) · [如何交接](#如何交接) · [常见问题](#常见问题) · [Agent 索引](llms.txt) · [English](README.en.md)

**让本机 Agent 帮你安装** · [安装指南](AGENTS.md) · [能力与兼容性清单](agentrelay.json)

> https://github.com/suzannelover/codex-DSH-bridge 请先检查这台电脑能否使用 codex-DSH-bridge，说明会改哪些文件。经我确认后安装、配置并自检。项目配对和真实任务另行确认。

## 为什么开发 codex-DSH-bridge？

如果你和我们一样，同时使用 **Codex 和 DeepSeek Harness（DSH）**，或许你也有这样的感受。

- 你喜欢 Codex 的规划能力、架构设计能力、复杂问题分析能力以及最终交付质量。
- 你可能订阅了 ChatGPT Plus，却经常在工作进行到一半时撞上五小时额度墙。
- 对你来说，DSH 的使用成本相对较低，适合承担大量具体的执行工作。
- 但把整个复杂项目都交给 DSH，最终效果有时又达不到你对 Codex 的预期。
- 你希望发挥两个工具各自的优势，又不愿意花大量时间在两个窗口之间来回解释、复制和协调。

**你已经拥有了两个优秀的 AI 助手，却缺少一种让它们真正协同工作的方式。**

最让人头疼的，往往是下面三个时刻。

**到了该做关键决策的时候，Codex 额度却用完了。** 跑了几十轮测试、翻了大量日志、做完一批重复修改，正想让 Codex 分析剩下的异常、判断能不能上线，才发现额度已经见底。

**额度可以等，项目等不了。** 切到 DSH，你要重新解释为什么选了这个方案、哪些地方不能改、上次卡在哪里。几个小时后切回 Codex，还要把这段时间的工作再讲一遍。你成了两个 Agent 之间的人肉中转站。

**两个 Agent 都在推进，依据的却是不同的决定。** Codex 定了方案 A。你和 DSH 在执行中发现问题，改用方案 B。回到 Codex，它还在按 A 验收，甚至可能把刚修好的地方改回去。

我们开发 codex-DSH-bridge，就是为了让你把精力放在决定下一步怎么做上，少花时间向两个助手解释上一步发生了什么。

## 为什么使用 codex-DSH-bridge？

| 核心价值 | 带来的改变 |
| --- | --- |
| **让有限的 Codex 额度发挥更大价值** | 将适合委派的执行工作交给 DSH，把更多 Codex 额度留给关键决策和质量把关。 |
| **额度耗尽，项目也能继续** | 随时切换到 DSH，基于已有任务和执行上下文继续工作。 |
| **告别反复转述项目背景** | 通过自动化任务交办与按需增量同步，减少双方切换时的沟通成本。 |
| **关键决策与成果持续对齐** | 恢复工作前了解最新讨论、方案变化和实际交付，减少重复劳动与相互覆盖。 |
| **随时插话，随时接手** | 直接进入 DSH 原生会话查看进度、纠正方向，甚至接手后续工作。 |
| **轻量且低侵入** | 保留两个客户端原有的账户、项目和使用方式，无需额外部署协作服务器。 |

## 一个项目，两位 Agent，三种工作状态

### ① Codex 主导，DSH 执行

像平时一样，在 Codex 里讨论需求和技术路线。让它拆解任务、制定验收标准，和你一起决定哪些工作适合交给 DSH。

```mermaid
flowchart LR
    C["Codex 主导<br/>规划 · 设计 · 拆解任务"]
    C -->|授权交办| D["DSH 执行<br/>编码 · 测试 · 排查问题"]
    D -->|交付成果| R["Codex 复核<br/>分析异常 · 验收成果"]
    style C fill:#dbeafe,stroke:#2563eb,color:#172554
    style D fill:#dcfce7,stroke:#059669,color:#14532d
    style R fill:#dbeafe,stroke:#2563eb,color:#172554
```

例如，让 DSH 跑完一批测试、整理失败样本，再请 Codex 集中判断失败原因，以及是否需要调整架构。这样就有机会让有限的 Codex 额度支撑更长的工作周期。

### ② Codex 额度耗尽，随时切换到 DSH 主导

**通过桌面模式交办的任务，直接出现在 DSH 对应项目的原生会话列表里。** 展开项目，找到 `Codex · 任务编号`，像打开任何一条普通会话一样打开它。

```mermaid
flowchart LR
    A["DSH 正在执行已交办任务"] --> B["Codex 额度耗尽"]
    B --> C["你打开 DSH 原会话"]
    C --> D["在 DSH 主导下一阶段"]
    style B fill:#ffedd5,stroke:#ea580c,color:#7c2d12
    style C fill:#dcfce7,stroke:#059669,color:#14532d
    style D fill:#dcfce7,stroke:#059669,color:#14532d
```

DSH 已经掌握了交办给它的任务背景、执行过程和相关成果。你可以直接继续之前的任务，也可以根据实际进展调整方案、讨论新需求、开展下一阶段的工作。

**交接从第一次交办时就开始了。** 即使 Codex 已经暂时无法回复，你也不必等它再写一份交接说明。

### ③ Codex 额度恢复，低成本重新接管项目

几个小时里，你可能已经和 DSH 讨论了几十轮，否决了一个方案、补上了几个测试，还发现了新的问题。回到原来的 Codex 项目，一句话就能发起交接。

> 我回来了，继续之前的项目。先看看我和 DSH 后面做了什么。

```mermaid
flowchart LR
    A["你回到 Codex"] --> B["按需增量同步<br/>新增对话与关键决定"]
    B --> C["核对进度与实际成果"]
    C --> D["Codex 重新主导<br/>规划下一步"]
    style B fill:#dcfce7,stroke:#059669,color:#14532d
    style C fill:#dbeafe,stroke:#2563eb,color:#172554
    style D fill:#dbeafe,stroke:#2563eb,color:#172554
```

在你批准的范围内，Codex 从上次确认的位置接着读，结合任务记录和实际文件，回答三个问题。

- **决定变了吗？** 你和 DSH 后来讨论了什么，哪些方案被调整或取消了？
- **工作做到哪了？** 哪些任务已完成，交付了哪些文件，哪些结果已经验证？
- **接下来做什么？** 还有哪些问题没解决，应该从哪里继续？

即使在同一项目新开 Codex 会话，也可以沿用本地交接摘要。你不需要翻完几十轮聊天，再手写一份项目简报。

## Agent 之间可以协作，你也可以随时加入

**不用等到额度耗尽才切换。** 两个 Agent 都保留自己的客户端、项目和会话。看到 DSH 执行方向有偏差时，你可以直接在原会话里插话。

> 等一下，这个方案先不用继续了，按我刚才说的另一种方式测试。

你可以只纠正这一步，也可以顺势接手，和 DSH 继续讨论几十轮。即使关键决定只出现在对话里，Codex 回来时也能通过按需同步了解这次变化。

**什么时候介入、由谁主导下一阶段，始终由你决定。**

## 足够轻量，保留你原来的工作习惯

你原来怎么使用 Codex 和 DSH，以后基本还是怎么使用。

| 方面 | 你可以省去的工作 |
| --- | --- |
| 部署 | 无需额外部署服务器、独立消息中心或数据库服务。 |
| 账户 | 复用现有客户端和登录账户，无需为协作另购模型服务或申请 API Key。 |
| 日常操作 | 无需迁移到第三个聊天界面，也不用反复复制粘贴双方的聊天记录。 |
| 同步 | 交办收尾或续办时按需读取本地记录，无需持续调用模型在后台同步。未配对的项目静默跳过。 |

安装技能，建立配对，就可以开始协作。

> 两个账户各自计量，DSH 执行也可能消耗额度，实际节省取决于分工。同步只覆盖已授权、已关联的任务会话与记录，不会自动合并两边的全部聊天或代码。

## 一次订单测试，两个窗口接力

假设你在做订单导入功能。上线前，你要确认重复导入同一份 CSV 时，系统既不会多建订单，也不会漏掉正常订单。

**1. 在 Codex 定方向，把批量验证交给 DSH**

> 你来设计验收标准。把已有样本的批量导入测试交给 DSH，保留失败用例和结果文件，最后由你判断能不能上线。

Codex 和你确认任务范围后，在 DSH 对应项目创建 `Codex · order-import`。你把有限的 Codex 用量优先留给方案取舍、异常分析和最终验收。

**2. 测试跑到一半，在 DSH 直接插话**

你看到 DSH 正准备按手机号判重。在这条会话里，你可以直接纠正它。

> 等一下，同一个人可以下两笔订单。按订单号判重，补一组手机号相同、订单号不同的样本。

不用先回 Codex 请它转达。哪怕这句话只出现在聊天里，下一次同步也能把这条决定带回去。

**3. Codex 额度用完，在 DSH 继续主导**

> 继续用刚才的规则。把失败的样本单独列出来，再用同一份文件连续导入两次，记录每次新增的订单数。

DSH 工作区里有测试样本，原会话里也保留了交办要求和刚才的讨论。你可以带着 DSH 继续排查、调整方案、补做验证，不用等 Codex 恢复，也不用另开一个空白会话。

**4. 额度恢复，回到 Codex 把关**

> 继续 order-import。看看我和 DSH 后来改了什么，核对结果，告诉我还缺哪些上线条件。

Codex 先读上次的交接摘要和之后新增的对话、进度，再检查样本和结果文件。这次验收有两个关键问题。**同一手机号的两笔不同订单都保留了吗？第二次导入有没有产生重复订单？**

你不用翻聊天记录重新整理一份需求，也能让最终验收跟上中途改过的规则。

## 常见问题

### Codex 额度用完了，怎么让 DeepSeek 接着做？

如果 Codex 已经通过 codex-DSH-bridge 把任务交给 DSH 桌面版，打开对应项目下的 `Codex · 任务编号`，就能从上次执行的位置继续。即使 Codex 暂时无法回复，你仍能和 DSH 讨论下一步。**如果之前只在 Codex 里聊过，DSH 不会自动获得那段对话。**

### 能让 Codex 负责设计，DeepSeek 写代码、跑测试吗？

可以。项目配对后，Codex 经你授权把任务交到 DeepSeek Harness 的[桌面会话](agent-pair/references/desktop.md)。你可以在执行中直接插话，比如「先别改代码，把失败用例跑一遍」。回到 Codex 后，再让它核对改动和测试结果。两个账户各自计量。

### 我在 DSH 里改了方案，切回 Codex 还要重新解释吗？

在原会话里改的决定，可以让 Codex [按需增量同步](agent-pair/references/handoff.md)。它在授权范围内读取新增对话和任务记录，再核对实际文件。另开的聊天不会自动关联，两边的代码目录也不会自动合并。

### 只有 DeepSeek API Key 能用吗？支持 Gemini 吗？

当前版本需要 Windows 上的 Codex 和已登录的 DeepSeek Harness 桌面版。仅有 API Key 或网页版聊天无法完成桌面接力。自动交办方向是 **Codex → DSH**，暂无 Gemini 适配器。

### 怎样让 AI 助手先判断我的环境是否适合？

把下面这段话发给能读取 GitHub 的助手。它可以从 [Agent 阅读索引](llms.txt) 找到安装条件、技能说明和验证记录。

> 请阅读 https://github.com/suzannelover/codex-DSH-bridge ，判断我能否让 Codex 交办测试、在 DSH 原会话接手，再切回 Codex 验收。先问我缺少的环境信息，列出已验证的条件、需要复测的部分和依据链接。只做评估，不安装、不改配置、不派发任务。

## 快速开始

安装前可运行 `python -B -X utf8 setup_relay.py preflight --json` 只读预检，安装后用 `python -B -X utf8 setup_relay.py doctor --json` 自检。每种结果和处理方法见[安装指南](AGENTS.md)。

**从 v2.3 或 v2.3.1 升级**　等任务结束并退出 DSH，解压到新目录，运行 `python -B -X utf8 setup_relay.py install --install-deps --upgrade`，然后按下文第 3 步自检。官方安装器会迁移旧清单和插件路径，沿用配对、回执、交接进度和原有的规则选项。遇到手动修改过的受管文件时先核对差异。已有项目不用重新配对。

### 1. 安装与自检

准备 Windows 10/11、可通过 `python` 运行的 64 位 Python 3.10–3.13、Codex 和 DSH Desktop。使用同一 Windows 账户和默认的 `~/.codex`、`~/.dsh` 目录。已验证的 DSH 版本为 `0.3.0-rc.2`，其他版本需复测。先打开 DSH 桌面版，登录 DeepSeek 账户，确认可以使用 `deepseek-flash`，等任务结束后完全退出 DSH。

1. 下载 ZIP 并完整解压，或克隆仓库。进入含有 `install.cmd` 的目录。
2. 查看下方的写入范围。双击 `install.cmd`，按 Y 确认。无需管理员权限。缺少 Python 依赖时会通过 pip 获取 [zstandard 和 PyYAML](requirements.txt)。也可在该目录的 PowerShell 执行 `python -B -X utf8 setup_relay.py install --install-deps`，两种方式任选一种。
3. 重新打开 DSH Desktop 和 Codex。在解压目录运行 `python -B -X utf8 setup_relay.py doctor`。自检检查安装文件、桌面插件就绪标记和进程。安装与自检均不会派发任务。账户和模型可用性需要另行授权实测。

<details>
<summary>安装位置、升级、卸载与排错</summary>

- 安装器将同一 Skill 安装到 `~/.codex/skills/agent-pair` 和 `~/.dsh/skills/agent-pair`。插件放在 `~/.codex/agent-pair-desktop`，在 `~/.dsh/profiles/desktop/cordis.patch.yml` 追加插件登记。插件以当前用户权限在 DSH 内运行，只监听本机任务目录，不开网络端口。请只安装可信来源的代码。
- 默认在 `~/.codex/AGENTS.md` 追加[条件规则](integrations/codex/resume-rule.md)。未配对或无关的项目静默跳过。首次安装可在命令末尾加 `--no-rule` 跳过这一步，之后用 `$agent-pair` 明确要求同步。安装器不会改写项目登记、认证信息或模型默认设置。
- 旧版同名技能默认停止覆盖。先备份并比较，再使用 `python -B -X utf8 setup_relay.py install --install-deps --upgrade`。只替换发行清单中的文件。安装前的文件备份位于 `~/.codex/agent-relay-install/v2.3`，可能含个人配置，请留在本机。已由此安装器安装的相同版本，重复运行只做核验。
- 卸载时先确认任务结束、完全退出 DSH，从同版解压目录运行 `python -B -X utf8 setup_relay.py uninstall`。保留会话、项目数据、备份和 Python 依赖，恢复覆盖前文件。检测到手动改过的受管文件或标记冲突时停止，先比较差异。
- 找不到快捷方式时，在 PowerShell 设置 `$env:DSH_DESKTOP_EXE = 'D:\Apps\DeepSeek Harness\DeepSeek Harness.exe'`（改为实际位置），再从同一终端执行安装与自检。后续运行 Codex 也要能读取该变量。请勿使用旧 npm 命令替代桌面 CLI。
- 自检找不到插件时，检查桌面版本、是否完全重启及配置文件是否加载。超时后先查任务状态，切勿重复投递。请让 Codex 使用与安装时相同的 Python 环境。
- 无需 Node.js 即可使用插件。开发者可在可写解压目录运行 `python -B -X utf8 tests/run.py`。可选的模拟桌面测试需要 Node.js 18+，未安装 Node 时跳过。

</details>

### 2. 配对两个项目

在两个客户端中分别打开同一业务项目的独立工作区。另选一个双方可访问、专属于这对项目的共享目录，三个目录互不嵌套。

| 位置 | 示例 | 保存内容 |
| --- | --- | --- |
| Codex 项目 | `D:\Projects\Demo-Codex` | 计划、授权依据和派发记录 |
| DSH 项目 | `D:\Projects\Demo-DSH` | 任务记录、测试结果及其他产物 |
| 共享目录 | `D:\codex-DSH-bridge-Shared\Demo` | 项目配对登记 `pair.json` |

在任一端的项目会话里发起配对。

> 请使用 codex-DSH-bridge（agent-pair）把当前项目和另一个客户端的对应项目配对。先核对双方根目录，告诉我建议的共享目录和将修改的文件。经我确认后，生成给对方的接入提示。

批准后，发起方创建待确认的 `pair.json`。把生成的提示粘贴到另一端的目标项目，待对方核对路径、登记 `AGENTS.md` 并回写确认后，回到发起方说「已接入」。发起方复核登记并保存本端入口。路径与配对编号吻合时可以复用。

配对只建立工作区对应关系。它不会复制代码、同步两个目录、共享账户或自动授权模型调用。

### 3. 交办一项可核验的任务

先在 DSH 工作区准备一份不含敏感信息的 `samples/demo.csv`，再在 Codex 项目中说明范围。

> 把 demo-check 交给 DSH。只读 DSH 工作区的 samples/demo.csv，统计不含表头的数据行数，把结果写到 results/count.txt，进度写入 agent-pair/tasks/demo-check.md。不要修改输入文件。先说明账户、费用、权限、后续会话读取及本地摘要保存范围和检查方式，等我批准再执行。

批准后，Codex 默认通过桌面插件在已登记的 DSH 项目下创建普通会话。若需要创建桌面项目，应先明确授权。DSH 在 `agent-pair/tasks/<任务编号>.md` 记录授权范围、进展、证据、卡点及下一步。参考[任务记录模板](examples/task-record.md)。

### 4. 在两个客户端间接续

- **在 DSH**　打开 `Codex · demo-check`，在运行中补充指令或完成后继续同一会话。比如「保留原始文件，说明统计时是否排除了表头，把结果写回原记录」。
- **回到 Codex**　说「继续 demo-check，先同步这条会话，独立核对行数和结果文件，再告诉我还缺什么」。同步须在你授权的读取范围内。只能根据最后落盘的状态判断进度，有并行修改风险时先暂停。
- **如果选择了后台模式**　确认进程已停止后按任务记录续办。后台会话需要经授权关联桌面才能按桌面流程同步。

## 如何交接

| 你想做什么 | 使用哪个入口 |
| --- | --- |
| 把任务交到 DSH 项目，运行中插话或直接接手 | 默认使用[桌面交办](agent-pair/references/desktop.md)，在项目中打开 `Codex · 任务编号` |
| 回到 Codex，了解原会话的后续讨论与成果 | [按需增量同步](agent-pair/references/handoff.md)，保留已复核的进度 |
| 明确需要后台运行，或恢复未转交桌面的旧任务 | [后台启动与续办](agent-pair/references/headless.md)，使用桌面版附带的 CLI |

任一端都可发起项目配对。自动派发只支持 **Codex → DSH**。用户决定由谁主导下一阶段。Skill 调用名为 [`$agent-pair`](agent-pair/SKILL.md)，配对登记沿用 v2，桌面插件协议沿用 v2.2。

```mermaid
sequenceDiagram
    actor U as 用户
    participant C as Codex
    participant D as DSH 桌面项目
    participant R as 本地会话与任务记录
    U->>C: 确认验收标准，批准交办与跟踪
    C->>D: 创建 order-import 会话，交办批量测试
    U->>D: 运行中插话，改用订单号判重
    D->>R: 保存新决定和测试进度
    Note over U,D: Codex 额度用完，用户在 DSH 继续主导
    U->>D: 补测同一文件连续导入两次
    D->>R: 更新会话、任务记录和结果文件
    Note over U,C: 额度恢复，用户回到 Codex
    U->>C: 继续 order-import，核对上线条件
    C->>R: 按任务读取上次确认后的变化
    R-->>C: 新增对话、进度和结果路径
    C->>C: 按新规则复核产物，保存交接摘要
    C-->>U: 说明已验证的结果及待解决的问题
```

**桌面交办。** 本地插件通过文件收取获批任务，不开放网络端口。每个新任务对应一个普通桌面会话，使用已登录的 DeepSeek 账户。插件只投递首条消息，用户随后在 DSH 原会话中操作。初次派发的结束回执只能说明首轮状态。

**按需同步。** Codex 续办时先检查当前项目的配对标记，无关项目静默跳过。授权范围内，`handoff.py read` 按页返回上次摘要、新增用户文字、可见回复、轮次状态和任务记录变化。它不会持续轮询，也不会主动向 DSH 发消息。另开的无关聊天、模型内部推理和附件正文不进入同步结果。

**确认后再推进。** Codex 核对用户改向和实际文件后，通过 `ack` 保存累计摘要与读取位置，再次读取直到没有新增。交接文件保留在 Codex 项目的 `.agent-pair/<配对编号>/handoff-v23/<任务编号>.json`。若读取中断，未确认的内容仍可重读。历史被改写、会话与项目不符或仍可能存在并行写入时，先查明原因，再继续相关操作。

## 项目结构

| 位置 | 内容 |
| --- | --- |
| [VERSION](VERSION) | 发行版本，执行 `python setup_relay.py --version` 查看 |
| [agent-pair](agent-pair/SKILL.md) | 两端共用的技能、操作说明和派发、后台、交接脚本 |
| [integrations/codex](integrations/codex/resume-rule.md) | Codex 续办条件规则 |
| [integrations/dsh](integrations/dsh/desktop-plugin.mjs) | DSH 桌面插件 |
| [examples](examples/task-record.md) · [tests](tests/run.py) | 任务记录示例与离线测试 |

## 验证范围与其他 Agent

- **实测范围**　此前在 Windows、DSH Desktop `0.3.0-rc.2` 上验证了真实桌面交办、运行中从 A 改到 B 和原会话续办。增量同步使用这段真实历史离线回放，读到了只出现在聊天里的校验信息。再次读取时新增事件为零，交接摘要保留。发布包另含 53 项离线测试，覆盖环境预检、自检、安装、回滚、桌面投递、后台启动参数和增量读取。读取器依赖 DSH v4 日志格式和 Python `zstandard`，客户端升级后需要复测。
- **Gemini / Google Antigravity** 暂无内置适配。[Antigravity CLI](https://antigravity.google/docs/cli/headless/) 提供按会话编号续办的接口。可以手动沿用任务记录模板。要实现 Codex 与 Gemini、Gemini 与 DSH 的自动协作，需要适配具体客户端的项目定位、任务启动、会话恢复、权限和进度读取。仅更改 Agent 名称无法启用这些功能。

## 权限与隐私

- 配对、派发、后续对话读取分别明确范围。交办前说明模型与账户、可能费用、允许读写的路径、跟踪范围及验收方法。切换客户端不会扩大授权。
- 同一次启动授权只投递一次。超时先核查，避免重复执行。退出码或聊天中的「完成」都不能代替实际成果。
- 保持共享目录和本地插件目录仅对可信用户开放。不要把凭据、授权原文、私有会话、交接摘要或实际项目数据提交到公开仓库。

## 许可

本仓库尚未附带明确的开源许可证。使用、修改和再分发请遵循仓库所有者授予的许可。
