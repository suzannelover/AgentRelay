# AgentRelay v2.3.1

**让 Codex 把关，让 DeepSeek 干活。额度用完，随时接力。切回 Codex，不用从头解释。**

<picture>
  <source media="(max-width: 640px)" srcset="assets/relay-zh-mobile.svg">
  <img src="assets/relay-zh.svg" width="100%" alt="Codex 负责方案与验收，DSH 执行批量测试。你可以直接插话，额度用完就在 DSH 继续，恢复后让 Codex 同步决定并核对结果。">
</picture>

[下载 Windows 版 ZIP](https://github.com/suzannelover/AgentRelay/archive/refs/heads/main.zip) · [快速开始](#快速开始) · [如何交接](#如何交接) · [English](README.en.md)

如果你平时用 **Codex 主导项目**，也经常打开 **DeepSeek Harness（DSH）**，你可能遇到过这样的两难。

用 ChatGPT Plus 做项目，批量测试才跑到一半，Codex 的五小时额度就用完了。你愿意让 DSH 接着干，但关键方案怎么选、最后能不能上线，你还是希望由 Codex 把关。

两个窗口一起用，最忙的反倒是你。先把 Codex 定的方案讲给 DSH，切回来又得解释 DSH 改了什么、为什么改、结果放在哪儿。漏掉一句关键决定，下一轮就可能白干。

**AgentRelay 把同一个项目在两个客户端里的工作区配对。** 你在 Codex 里定方案、拆任务、定验收标准。经你批准，任务直接出现在 DSH 的项目会话列表里。你可以随时插话或接手。等你回到 Codex，它会在授权范围内补读后续对话和进度，核对实际产物，再继续主导。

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

Codex 先读上次的交接摘要和之后新增的对话、进度，再检查样本和结果文件。这次验收有两个关键问题。**同一手机号的两笔不同订单都保留了吗？第二次导入有没有产生重复订单？**你不用翻聊天记录重新整理一份需求，也能让最终验收跟上中途改过的规则。

## 为什么值得把两个窗口连起来

| 你想省下的成本 | AgentRelay 怎么做 |
| --- | --- |
| **Codex 额度** | 把批量测试、日志整理、按既定方案修改等工作交给 DSH，关键决策和质量把关仍留在 Codex。 |
| **等额度恢复的时间** | DSH 接到的是你能直接打开的原生会话。随时查看、插话、接手，不必等到额度耗尽才切换。 |
| **来回复制和解释的时间** | 回到 Codex 时按任务增量同步，从上次确认的位置接着读。即使新开 Codex 会话，也可以沿用保存在项目里的交接摘要。 |
| **按旧方案返工的成本** | 把聊天里的改向、进度记录和实际文件放在一起核对。遇到冲突或可能还在写入的任务，先停下来确认。 |

**轻量，保留你的使用习惯。** 继续使用现有的 Codex 和 DSH 客户端，复用 DSH 已登录的 DeepSeek 账户。无需为 AgentRelay 单独申请 API Key、部署服务器或数据库，也不用把项目搬到第三个聊天界面。同步在交办收尾和续办时按需进行，无关项目静默跳过。

> 由你决定何时切换。两个账户各自计量，DSH 执行也可能消耗额度，实际节省取决于分工。同步只覆盖已授权、已关联的任务会话与记录，不会自动合并两边的全部聊天或代码。

## 快速开始

**从 v2.3 升级**　等任务结束并退出 DSH，解压到新目录，运行 `python -B -X utf8 setup_relay.py install --install-deps --upgrade`，然后按下文第 3 步自检。官方安装器会迁移旧清单和插件路径，沿用配对、回执、交接进度和原有的规则选项。遇到手动修改过的受管文件时先核对差异。已有项目不用重新配对。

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
| 共享目录 | `D:\AgentRelay-Shared\Demo` | 项目配对登记 `pair.json` |

在任一端的项目会话里发起配对。

> 请使用 AgentRelay（agent-pair）把当前项目和另一个客户端的对应项目配对。先核对双方根目录，告诉我建议的共享目录和将修改的文件。经我确认后，生成给对方的接入提示。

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

- **实测范围**　此前在 Windows、DSH Desktop `0.3.0-rc.2` 上验证了真实桌面交办、运行中从 A 改到 B 和原会话续办。增量同步使用这段真实历史离线回放，读到了只出现在聊天里的校验信息。再次读取时新增事件为零，交接摘要保留。发布包另含 41 项离线测试，覆盖安装、回滚、桌面投递、后台启动参数和增量读取。读取器依赖 DSH v4 日志格式和 Python `zstandard`，客户端升级后需要复测。
- **Gemini / Google Antigravity** 暂无内置适配。[Antigravity CLI](https://antigravity.google/docs/cli/headless/) 提供按会话编号续办的接口。可以手动沿用任务记录模板。要实现 Codex 与 Gemini、Gemini 与 DSH 的自动协作，需要适配具体客户端的项目定位、任务启动、会话恢复、权限和进度读取。仅更改 Agent 名称无法启用这些功能。

## 权限与隐私

- 配对、派发、后续对话读取分别明确范围。交办前说明模型与账户、可能费用、允许读写的路径、跟踪范围及验收方法。切换客户端不会扩大授权。
- 同一次启动授权只投递一次。超时先核查，避免重复执行。退出码或聊天中的「完成」都不能代替实际成果。
- 保持共享目录和本地插件目录仅对可信用户开放。不要把凭据、授权原文、私有会话、交接摘要或实际项目数据提交到公开仓库。

## 许可

本仓库尚未附带明确的开源许可证。使用、修改和再分发请遵循仓库所有者授予的许可。
