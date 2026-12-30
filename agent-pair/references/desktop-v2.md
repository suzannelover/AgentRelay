# Windows 桌面版派发与复核

适用于 Python 3.10+ 和带有 headless、账户登录、JSON 事件和会话恢复的 DSH 桌面版。已实测 0.3.0-rc.2。升级后重新核对兼容性。

## 派发前

- 在 Codex 侧核对双方项目入口、配对编号和真实根目录。脚本只校验登记数据，无法代替阅读用户授权及检查对方是否已完成握手。
- 以下命令中 $scripts 为本技能 scripts 目录的绝对路径，$shared 为登记目录。inspect 只读桌面或开始菜单快捷方式及版本信息，不启动 DSH。若版本、程序位置、提供商或模型异常，停止并说明。禁止用 npm 的旧 dsh 代替。
- 需要单独说明用户账户、费用、数据范围和风险。账户通道由官方插件选择，登录失效或额度不足时停止。不读取、输出或复制凭据。account.yml 仅作本次进程的 --patch 参数。它不改变全局 profile。
- 当前启动器只支持 workspace-write。授权证据与提示文件均保存在 Codex 工作区。记录配对编号、任务编号、真实用户授权及每轮对应的操作，按原文计算 SHA256。授权哈希用于校验内容和避免重复派发，不能证明用户身份。每轮一份真实授权依据，不可仅改文件绕过限制。
- 提示写明 pair_id、任务编号、授权依据路径和小写哈希、允许读取的材料、工作目录、写入清单、完成标准、禁止项和 agent-pair/tasks/<任务编号>.md。若无法跨根目录读授权，可在获批范围内给 DSH 放置同哈希的授权副本。任务编号使用英文、数字、点、下划线和连字符。

```powershell
python -B "$scripts\worker_v2.py" status --shared $shared
python -B "$scripts\worker_v2.py" inspect
```

## 经明确批准后执行一次

$version 使用核实并获批的完整版本，$auth、$prompt 使用绝对路径，$dshRoot 为登记的 DSH 工作区。新任务不传 --resume。仅当批准继续时，把上一轮完整 jsonl 的绝对路径放入 $previousLog，将上一轮 session 编号写入本轮授权记录，并把 $more 改成 @('--resume', $previousLog)。续办也要先核查任务记录及旧执行停止证据。

```powershell
$sha = (Get-FileHash -LiteralPath $auth -Algorithm SHA256).Hash.ToLowerInvariant()
$more = @()
Push-Location -LiteralPath $dshRoot
try {
    python -B "$scripts\worker_v2.py" run --approved --shared $shared --pair-id $pairId --task $task --prompt $prompt --authorization $auth --sha256 $sha --version $version @more
    $workerExit = $LASTEXITCODE
} finally {
    Pop-Location
}
```

## 复核

- 在 Codex 的 .agent-pair/<pair_id>/v2/<授权哈希>.jsonl 检查 start、session、final、exit。只保留必要状态，不复制模型思考、工具内容和最终答复。DSH 本身会保留会话。异常中断时先核实实际进程和任务记录，不能根据时间自动清锁、重试或开启新任务。
- 退出码 0 仅表示进程完成、事件一致且任务记录非空。独立核对任务文件、授权范围和实际交付物。续办还需比对前后内容及会话编号。记录缺失、项目不符、会话失配或登录受阻时报告具体断点。桌面端项目侧栏是否可见要另查，不写 workspace.json。
