# 桌面交办与接手

v2.3 保留本派发协议。status 只查首轮交办。Codex 复核或续办前按 [按需增量同步](handoff-v23.md) 获取同一会话后续对话与任务进展。

Windows，DSH Desktop 0.3.0-rc.2，Python 3.10+。项目按绝对根目录匹配，已有桌面项目沿用它的名称和编号。每个新任务在目标项目中创建独立的标准会话，标题为「Codex · 任务编号」。请选择有意义的简短英文任务编号，支持字母、数字、短横线、下划线与点。接手和后续对话保留在桌面端。

## 检查与授权

- 先读双方项目入口、核实配对、计划写入位置和运行版本。$scripts 指本技能 scripts 目录，$shared 为实际登记目录。版本变化时复查兼容性。inspect 只查看文件，不启动服务。ready 信息可能过期，须确认桌面端在运行。
- 账户为已登录的 DeepSeek 账户，模型 deepseek-flash，DSH 界面可显示为 DeepSeek-V4.1-Flash。插件只选择本条会话的模型，权限限 workspace-write。用户授权必须覆盖本轮任务、输入输出、状态跟踪、读取结果和费用风险。没有授权不要派发。首次打开或需新增桌面项目时单独确认范围。
- $auth 是 Codex 工作区内保存的真实授权依据，带配对编号、任务编号及范围。$prompt 是同工作区的 UTF-8 任务说明，包含这两个编号、授权路径、小写 SHA256、约束、验收标准和 agent-pair/tasks/<任务编号>.md。只允许向 DSH 提供已授权内容。需提供同哈希授权副本时先纳入范围。

```powershell
python -B "$scripts\worker_v2.py" status --shared $shared
python -B "$scripts\desktop.py" inspect
```

## 已批准的桌面任务

$version 使用已核实的桌面完整版本，$dshRoot 为登记的 DSH 根目录，所有文件用绝对路径。从 Codex 发起，实际工作目录切到 DSH 根目录。仅当批准了创建项目才将 $extra 设为 @('--create-project','--title',$name)。一个授权仅投递一次。

```powershell
$sha = (Get-FileHash -LiteralPath $auth -Algorithm SHA256).Hash.ToLowerInvariant()
$extra = @()
Push-Location -LiteralPath $dshRoot
try {
  python -B "$scripts\desktop.py" new --approved --shared $shared --pair-id $pairId --task $task --authorization $auth --sha256 $sha --version $version --prompt $prompt @extra
} finally {
  Pop-Location
}
```

- 只读跟进用 `python -B "$scripts\desktop.py" status --sha256 $sha --wait 60`。返回 3 表示等待期结束，禁止重复投递。created 是已建立项目会话，submitted 是已收取输入，ended 是本轮结束，blocked 表示遇阻。核对工作目录、workspaceId、session、reason、任务文件和实际结果。用户在桌面继续说话后，不把之后的结果冒充原轮次的证据。
- 切换到 DSH，展开对应项目，打开「Codex · 任务编号」。运行中可查看进度和停止按钮。用户可以自行补充说明或停止后再发消息。用户接管后不要自动补发或用 headless 接管。插件只派发首条，用户后续消息走 DSH 自己的输入框。状态文件只覆盖初次交办。
- 历史 v2.1 会话仅在用户授权、原执行已停止且无其他写入者的情况下关联。用同一组参数，把 new 换为 attach，把 --prompt $prompt 换为 --previous $previousLog。授权还要写明已有 Session ID。旧日志必须来自对应项目并有 exit 记录。关联不向模型发消息。已关联但侧栏未更新时，在已获准的显示核验范围内用 `python -B "$scripts\desktop.py" refresh --approved --sha256 $sha`。旧会话首次可显示为「未命名」，打开后核对标题和历史。
- Codex 侧 .agent-pair/<配对编号>/v2/ 保存授权编号对应的派发记录和任务 .desktop 标志。桌面插件在 ~/.codex/agent-pair-desktop/，仅在 DSH 桌面端运行，使用本地 inbox 和 reports，不开放端口。授权哈希只校验内容，不能证明身份。该目录属本地信任边界，不共享给其他账户或当作项目目录。异常中断时保留记录查明状态，不自动清锁。
- 需要卸载时先确认任务已结束，退出 DSH 桌面版。经用户批准后从下载的同版发行目录运行 python setup_relay.py uninstall。保留本地历史、任务记录与用户后续设置。
