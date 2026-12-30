# 协议 v1

同机文件协议，无 RPC、端口和常驻服务。每次写操作须符合实际用户授权；命令行批准标志只是记录，不是权限凭据。

## 共享区

新共享区初始化时一次批准创建：README.md、不可变 pair.json、脚本控制的 control.json、members/、handshake/、mailbox/to-codex/、mailbox/to-dsh/、activity/codex.md、activity/dsh.md、checkpoints/、contracts/、reference/、events.jsonl。

README/contracts/reference 初始化后仅用户维护；member/handshake/消息新建不覆盖；自己的 activity 只追加；自己的 checkpoint 指针可更新。control 和锁是有限协议元数据例外，只由脚本在锁中更新。原始证据仍在各自 workspace。哈希只证明内容一致，不证明执行正确或来源可信。

脚本每次检查实际 workspace/cwd、链接后路径、配对归属。init 拒绝非空共享区，不自动清理失败现场/迁移旧协议。一个配对只能绑定一对根目录，换目录需要新配对。

## 命令

以下 `<tool>` 为 `python <skill>/scripts/pair.py`，角色命令在自己 workspace 根执行：

```text
<tool> status --shared <root>
<tool> finish-handshake --shared <root> --role codex
<tool> sync --shared <root> --role codex
<tool> record --shared <root> --role codex --checkpoint <自己的文件> --summary "完成内容；产出；下一步"
<tool> offer-control --shared <root> --role codex --target dsh --user-approved
<tool> accept-control --shared <root> --role dsh --offer-id <id> --user-approved
<tool> recover-control --shared <root> --role dsh --reason "用户确认旧主导不可用且进程树已停" --evidence <自己工作区的核实记录> --confirmed-stopped --user-approved
```

初始化两端都登记实际 workspace 和随机挑战；join 回应发起端；发起端 finish 回应另一端。status 复核 pair_id、路径、两个挑战回应及成员文件哈希，旧 pair 的回执不可复用。

## 任务批准记录

契约必含 task_id、status=approved、approved_by、authorization_id、cwd、objective、allowed_inputs、forbidden、write_scope、acceptance、evidence_required。authorization_id 指向主导方收到的同一次用户授权；approved_by 是用户身份，不伪造 DSH 的二次同意。write_scope 为 DSH workspace 相对路径，禁止绝对路径和 `..`；shared_write_scope 明列共享写入例外，至少 `activity/dsh.md`、`mailbox/to-codex/`，如需事件则加 `events.jsonl`，不得授权改 contracts/reference。

可提供 JSON 格式 `.yaml`；普通 YAML 使用现有 PyYAML，无库则拒绝，不自行安装。

已获用户批准的具体任务契约可位于 Codex 自己工作区（冻结为绝对路径+SHA256），或本共享区 contracts/。两种来源均须同一真实用户授权和哈希核验；无需用户手动搬运契约，也不授予 Agent 写共享 contracts/reference 的权限。不得以 DSH 工作区契约替代 Codex 的授权来源。

用户批准后在 Codex workspace 保存 launch approval JSON：

```json
{
  "approved_by": "user",
  "approved_at": "<真实时间，带时区>",
  "purpose": "task",
  "execution_sandbox": {"mode": "workspace-write", "scope": "one-run"},
  "authorization": {
    "schema": "agent-pair-single-source/v1",
    "authorization_id": "<本次用户授权的唯一编号>",
    "pair_id": "<当前pair_id>",
    "task_id": "<契约task_id>",
    "received_by": "codex",
    "applies_to": ["codex", "dsh"],
    "evidence": {"path": "<Codex工作区的授权事实记录>", "sha256": "<SHA256>"}
  },
  "contract": {"path": "<shared>/contracts/<task>.yaml", "sha256": "<SHA256>"},
  "inputs": [{"path": "<获准文件>", "sha256": "<SHA256>"}],
  "model": "<披露的模型，未知则明写并获用户接受>",
  "account_label": "<非敏感标识，或用户接受未知>",
  "cost_estimate": "<估计，或用户接受无法估计>",
  "scope": "一次CLI唤醒、状态查询、等待与结果读取；不含新增任务/资源",
  "deadline": "<带时区的截止时间>"
}
```

purpose=cli-smoke 用于另行批准的真实最小测试；purpose=task 要求之前验证过 CLI。inputs 为获准实际文件，不含凭据；地址等文字不必伪造文件。prepare/run 都复核批准文件、契约与输入哈希、有效期；一次调用审批在 prepare 后消耗，不可用同一批准文件重复派发，取消或失败后重派需新批准。Agent 仍需核查业务范围，脚本不替用户批准。

用户只在当前主导端批准一次；执行端不需要再次同意。该次授权经主导方记录后覆盖 prepare/run/跟踪/结果读取和验收，多个 --user-approved 标志不代表需要多次询问。范围不明或变化时由主导方统一询问。authorization 与契约的 pair/task/id/用户归属必须一致，事实文件在 Codex 工作区且哈希匹配；一次调用授权 ID 也只能消耗一次，修改时间戳不能变成新授权。详细边界见 authorization.md。

execution_sandbox 默认 workspace-write，仅作用一次子进程；不能自动升级。用户在主导端明确批准更大的主机写权限后，可设置 mode=danger-full-access，并记录 full_host_write_acknowledged=true、approved_by 与原授权用户一致。这不会改永久 profile，也不能在 OS 层按契约目录限制写入；详见 authorization.md 的运行时权限说明。一次 headless 执行可能包含多轮模型请求，费用不能按“单个API请求”承诺。

```text
<tool> prepare-task --shared <root> --role codex --approval <JSON> --user-approved
<tool> run-task --shared <root> --role codex --run-id <id> --user-approved
<tool> close-task --shared <root> --role codex --run-id <id> --verdict passed --evidence <Codex复核文件> --user-approved
<tool> verify-cli --shared <root> --role codex --run-id <已关闭smoke的id> --evidence <同一复核文件> --user-approved
```

启动资料在 Codex `.agent-pair/<pair_id>/runs/<run_id>/`，包括批准快照、prompt、request 指针、授权编号、状态及复核指针。request 包含用户授权事实文件的指针，只传路径/哈希，不复制任务正文。headless 入口核验同一授权后读取 README/DSH AGENTS、契约、双方 activity 尾部、request 和冻结输入，直接执行并收尾。标准调度材料是本次规则/配对状态/活动尾部/请求/审批/授权事实/契约；它们不授予读取其他任意资料的权限，额外输入仍受 allowed_inputs 限制。

run-task 是前台包装器，执行工具可返回 session 以并行其他工作；它记录 PID/时间/退出码，不收集模型 stdout/stderr。异常、中断保留活动状态；经用户确认整个进程树停止后，`resolve-run --confirmed-stopped --reason ... --user-approved`，再复核并 close。不凭包装器 PID 消失推断所有子进程停止，不自动重试。

CLI 测试复核应含随机挑战回应、实际 cwd、规则读取结果、结果文件哈希及退出码。verify-cli 仅验证运行记录/证据指针齐全，不代替独立判断。活动任务即使退出也须 close 才能交接。

## 中断与主导权

offer 后暂停派发，target 核验用户向原主导方给出的同一次交接批准后 accept，无需再找用户确认。反向同理。旧主导不可用时，经用户确认旧进程树已停止，目标才能带自己的核实证据 recover；旧活动任务在 control 的 recoveries 中标记为 abandoned，并清除调度占用，不写对方工作区。超时不能自行接管。Codex 后续恢复主导时，对 abandoned 的运行执行 `reconcile-run --shared <root> --role codex --run-id <id> --evidence <自己的复核记录> --user-approved`，仅登记中断失败，不能伪装成功。文件锁残留不自动删除，向用户说明后处理。

没有闲置 UI 会话自动刷新；每次入口 sync。只有项目 AGENTS 持续开工规则已安装生效，才能承诺下一条普通用户任务先同步。上下文不完整则明确停在缺失项，不编造项目历史。
