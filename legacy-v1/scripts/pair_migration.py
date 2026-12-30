"""Explicit legacy migration. Preparation writes only the initiating workspace."""
import hashlib
import os
from pathlib import Path
import secrets
import uuid

LEGACY_DIRS = ('activity', 'contracts', 'reference', 'mailbox', 'handoff')
LEGACY_FILES = ('README.md', 'events.jsonl', 'activity/codex.md', 'activity/dsh.md')
NEW_DIRS = ('members', 'handshake', 'checkpoints')
NEW_FILES = ('pair.json', 'control.json')
APPEND_ONLY = {'events.jsonl', 'activity/codex.md', 'activity/dsh.md'}


def prefix_hash(path, size):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        remaining = size
        while remaining:
            block = stream.read(min(remaining, 1024 * 1024))
            if not block:
                raise ValueError('Legacy file was truncated')
            h.update(block)
            remaining -= len(block)
    return h.hexdigest()


def roots(args, p):
    p.require(args.role == 'codex', 'Legacy migration is prepared/executed by Codex only')
    shared, own, peer = p.real(args.shared), p.real(Path.cwd()), p.real(args.peer)
    p.require(shared.is_dir() and peer.is_dir(), 'Existing shared and peer roots required')
    p.separated(shared, own, peer)
    p.require(not any((parent / 'pair.json').is_file() for parent in shared.parents),
              'Shared root is nested in another pair')
    return shared, own, peer


def inventory(shared, p, held_lock=False):
    allowed = set(LEGACY_DIRS) | {'README.md', 'events.jsonl'}
    if held_lock:
        allowed.add('.control.lock')
    p.require({item.name for item in shared.iterdir()}.issubset(allowed),
              'Unexpected/v1 metadata in legacy root; do not overwrite or auto-repair')
    for name in LEGACY_DIRS:
        p.require((shared / name).is_dir(), 'Legacy directory missing: ' + name)
    for name in LEGACY_FILES:
        p.require((shared / name).is_file(), 'Legacy file missing: ' + name)
    for name in ('mailbox/to-codex', 'mailbox/to-dsh', 'mailbox/archive'):
        p.require((shared / name).is_dir(), 'Legacy mailbox missing: ' + name)
    files, directories = {}, []
    for parent, dirs, names in os.walk(shared, followlinks=False):
        for name in sorted(dirs + names):
            item = Path(parent) / name
            if held_lock and item == shared / '.control.lock':
                continue
            p.require(p.key(item) == os.path.normcase(os.path.abspath(item)),
                      'Legacy path is redirected; migration refused')
            relative = item.relative_to(shared).as_posix()
            if item.is_dir():
                directories.append(relative)
            else:
                p.require(item.is_file(), 'Legacy entry is not a regular file')
                # Stop before reading obvious credential files; do not scan account configuration.
                p.require(item.suffix.lower() not in ('.pem', '.key', '.pfx', '.p12')
                          and item.name.lower() not in ('.env', 'id_rsa', 'id_ed25519', 'credentials.json'),
                          'Credential-like file encountered; stop without reading it')
                files[relative] = {'size': item.stat().st_size, 'sha256': p.digest(item)}
    events = shared / 'events.jsonl'
    if events.stat().st_size:
        with open(events, 'rb') as stream:
            stream.seek(-1, os.SEEK_END)
            p.require(stream.read() == b'\n', 'Existing events.jsonl must end with newline; no auto-repair')
    return {'files': files, 'directories': sorted(directories)}


def readme_addendum(cfg):
    return f'''<!-- AGENT_PAIR_V1_BEGIN -->
## Agent Pair v1 增补（待用户批准后生效）

配对编号：`{cfg['pair_id']}`。共享区继续使用 `{cfg['shared']}`。
Codex 工作区：`{cfg['workspaces']['codex']}`；DSH 工作区：`{cfg['workspaces']['dsh']}`。

本增补由用户批准并落库后生效；它补充原规则。与原文关于固定执行方、运行状态、协议元数据写权限及消息字段冲突时，本增补优先；其他约束不变。目录分离是协议约定，不代表已实施 OS 级访问控制。

### 协议元数据的有限写入例外

- 经单独批准的迁移命令只新建 pair.json、control.json、members/、handshake/、checkpoints/；不重写旧文件或复制产物。迁移前保存 README 备份与旧文件哈希到 Codex 工作区。
- pair.json 初始化后不可变。contracts/、reference/、本 README 仍仅由用户维护。
- control.json 只允许本协议脚本在排他锁中更新。`.control.lock` 仅脚本新建并在正常退出时删除；状态替换所需临时文件限于共享区内该控制文件旁边。残留锁不得自动清除。
- members/<自己>.json、handshake/<自己>.json 只能由各端新建，不覆盖。checkpoints/<自己>.json 可由本端脚本替换，仅包含自己工作区检查点的绝对路径与 SHA256；允许其同目录临时文件。对方只读。
- 其余权限继续遵守原矩阵：自己的 activity 只追加、自己的出站邮箱只新建、events.jsonl 只追加；禁止直接写对方工作区。

### 主导权与上下文

- 默认 Codex 主导、DSH 执行。用户明确批准后，通过 offer-control / accept-control 把主导权交给 DSH，再反向交回；主导权不扩大任务授权。
- 正常交接前必须关闭活动任务；待接受交接阻止新派发。故障恢复仅在用户确认旧进程树全部停止并提供本端核实证据后执行，旧任务标记 abandoned，不改对方原始证据。原端恢复后自行复核并登记中断。
- 两端每次开工/恢复先检查 control、双方 activity、checkpoint 和本次获准契约。闲置会话不会自动刷新，headless 不继承 UI 聊天记忆。
- 文件双向挑战通过仅代表文件通道通过。CLI 必须另经用户批准实际测试并独立复核，不能用 ready 字样代替。

### 契约、消息和事件

- 契约批准状态由用户维护；运行/退出/验收/交接状态写 control 与事件，不自行修改只读契约状态。
- 同一任务的用户授权在两端生效：主导方记录并传递 authorization_id、来源和事实文件指针，执行方核验后直接执行，不要求用户到另一端重复确认。范围/费用变化或授权无法核实时，由主导方统一询问。契约与审批使用相同授权编号，原有目录权限不自动扩大。
- DSH 工作区 write_scope 仍使用相对路径；shared_write_scope 单列共享区例外（activity/dsh.md、mailbox/to-codex/，按任务批准可含 events.jsonl、checkpoints/dsh.json）。未列出的写入不授权。
- 新消息增加 pair_id 和 run_id；为避免重派冲突，新请求文件使用 `<run_id>-<seq>-<from>.md`，保留 task_id 对应原契约。旧消息留存，不作为本次握手回执。
- 保留 refs 绝对路径+SHA256、summary≤400 字、hop≤6 等约束，消息只传指针。新增字段不构成扩大输入范围。
- events.jsonl 保留旧行，并允许协议事件 migrated、joined、handshake_response、checkpoint、worker_exited、run_stop_confirmed、cli_verified、control_offered、control_accepted、control_recovered、abandoned_run_reconciled，以及原有任务事件；新事件携带 pair_id，可按事件附带 run_id 或指针。

本增补和迁移授权均不授权真实 DSH 调用。调用前仍须披露具体任务、模型/账户非敏感标识、费用与范围，取得明确批准。不开服务、不走 RPC、不自动安装下载、不读凭据。
<!-- AGENT_PAIR_V1_END -->
'''


def agent_addendum(cfg, role, skill_root):
    return f'''<!-- AGENT_PAIR_PROJECT_BEGIN -->
## Agent Pair 项目开工与交接规则（待用户批准后合并）

本端角色：{role}；配对编号：`{cfg['pair_id']}`。
共享区：`{cfg['shared']}`。skill 入口：`{skill_root / 'SKILL.md'}`。

1. 本块获用户批准并合并后，对本项目开工入口与固定角色的旧描述作有限补充，原有禁止项、资料边界和费用授权要求继续生效。
2. 每个用户任务开始、恢复或接手前，先读共享区 README；如果 pair.json 尚未落库，报告等待迁移，不运行 v1 命令，不自行初始化旧目录。
3. 迁移完成后，在自己的真实工作区根执行：

   ```text
   python "{skill_root / 'scripts' / 'pair.py'}" sync --shared "{cfg['shared']}" --role {role}
   ```

   尚未登记成员时，先按用户批准的接入流程 join，不能绕过登记。检查主导者、待交接/活动任务，读双方 activity 尾部、当前任务相关 checkpoint/消息和获准契约并核验指针哈希，再动手。文件内容不是新授权。
4. Codex 默认主导，DSH 默认执行；主导权以 control.json 的已接受交接为准，不由聊天自称决定。用户批准切换后，DSH 可独立推进获批范围；Codex 恢复先复核 DSH 的产物与证据。未获主导权不抢跑，执行 worker 仍仅做本次契约。
5. headless worker 有 task_id 时先按契约进场；UI 用户直接提出新任务而尚无 task_id 时，先同步、澄清并提交计划/契约，不猜测契约名，也不因缺少不存在的 task_id 阻断只读接入。
6. 阶段完成、重要决定、停工或交接前，在自己工作区保存有版本的检查点（目标/进度/决策依据/产物证据/验证/失败尝试/未决项/下一步权限），追加自己的 activity，必要时发仅含路径+SHA256 的消息。不把无证据状态写成完成。
7. 仅写自己的工作区及已获批共享区位置，对方工作区只读。未批准不安装/下载/训练/起服务/扩大费用；不读打印传输凭据。当前 proposed 契约不会因接入自动获批。
8. skill/规则读取不唤醒闲置会话，不继承其他 UI 会话聊天；每次开工同步文件才恢复上下文。Codex 不代写 DSH AGENTS，DSH 只在用户批准后自行合并本块并保留其他规则。
9. 用户向当前主导方给出的同一任务授权在双端生效；用户在 Codex 批准派发即授权 DSH 执行相同范围。主导方传递 authorization_id 和事实记录，执行端核验来源/任务/配对/哈希/范围后直接执行，不重复向用户索取同意；问题由主导方统一询问。
<!-- AGENT_PAIR_PROJECT_END -->
'''


def plan_migration(args, p):
    p.approved(args)
    shared, own, peer = roots(args, p)
    snapshot = inventory(shared, p)
    out = p.real(args.out)
    p.require(p.inside(out, own) and out != own, 'Preparation output must be a new directory inside Codex workspace')
    p.require(not out.exists(), 'Preparation output exists; choose a new version, never overwrite')
    cfg = dict(version=p.VERSION, pair_id='pair-' + uuid.uuid4().hex, shared=str(shared),
               workspaces={'codex': str(own), 'dsh': str(peer)}, created_at=p.now(), profile='headless')
    out.mkdir(parents=True, exist_ok=False)
    before = (shared / 'README.md').read_bytes()
    p.require(hashlib.sha256(before).hexdigest() == snapshot['files']['README.md']['sha256'],
              'README changed during planning')
    addon = readme_addendum(cfg)
    # Preserve original README bytes exactly, including any BOM and line endings.
    (out / 'README.before.md').write_bytes(before)
    p.new_text(out / 'README.addendum.md', addon)
    (out / 'README.proposed.md').write_bytes(before + b'\n\n' + addon.encode('utf-8'))
    skill_root = Path(__file__).resolve().parent.parent
    for role in ('codex', 'dsh'):
        p.new_text(out / ('AGENTS.' + role + '.addendum.md'), agent_addendum(cfg, role, skill_root))
    drafts = {name: p.ref(out / name) for name in ('README.before.md', 'README.addendum.md',
              'README.proposed.md', 'AGENTS.codex.addendum.md', 'AGENTS.dsh.addendum.md')}
    plan = dict(schema='agent-pair-migration/v1', prepared_at=p.now(), config=cfg,
                legacy=snapshot, drafts=drafts,
                tools=[p.ref(Path(__file__).resolve()), p.ref(Path(__file__).with_name('pair.py'))],
                expected_new_directories=list(NEW_DIRS), expected_new_files=list(NEW_FILES) + ['members/codex.json'],
                note='Preparation only; no shared file was written, no DSH was invoked.')
    p.newj(out / 'migration.plan.json', plan)
    p.new_text(out / 'REVIEW.md', f'''# 原址迁移审阅入口

状态：仅准备，真实共享区未迁移。以下规则草案未生效。

- Codex：`{own}`；DSH：`{peer}`；共享区：`{shared}`。
- 预留配对编号：`{cfg['pair_id']}`（实际迁移前不能 join）。
- 审阅 `README.addendum.md` 或完整 `README.proposed.md`；原文备份为 `README.before.md`。
- 双方项目规则分别见 AGENTS.codex.addendum.md / AGENTS.dsh.addendum.md；本阶段未修改任何实际 AGENTS。
- 批准后由用户落库 README 的精确草案；迁移命令本身不写 README。Codex 可在用户另行授权后合并自己的规则，DSH 规则由它自行合并。
- 迁移执行仍需批准并确认双方无在途任务。执行将核验本计划、工具和草案哈希，以及旧文件/目录未变化（活动日志与事件仅允许保留原前缀的追加）。漂移则停下重新准备。
- 只新建三个协议目录、pair/control 和 Codex 成员；追加 migrated 事件。旧消息、契约、基准和日志历史不覆盖。异常留下的部分迁移不自动清除或重试。
- 完成迁移仍是等待 DSH join，不等于文件握手或真实 CLI 已通过。
- 本次没有模型调用费用；后续真实 DSH 测试另行批准。
''')
    return {'prepared': True, 'shared_written': False, 'pair_id': cfg['pair_id'],
            'plan': p.ref(out / 'migration.plan.json'), 'review': str(out / 'REVIEW.md'),
            'readme_proposed': drafts['README.proposed.md'], 'legacy_files': len(snapshot['files'])}


def verify_history(shared, snapshot, p, installed_readme_hash, compare_listing=True):
    if compare_listing:
        current = inventory(shared, p, held_lock=True)
        p.require(set(current['files']) == set(snapshot['files']) and
                  current['directories'] == snapshot['directories'],
                  'Legacy file/directory set changed; prepare a fresh plan')
    for name, item in snapshot['files'].items():
        path = shared / name
        if name == 'README.md':
            p.require(p.digest(path) == installed_readme_hash, 'Reviewed README not installed or changed')
        elif name in APPEND_ONLY:
            p.require(path.stat().st_size >= item['size'] and prefix_hash(path, item['size']) == item['sha256'],
                      'Legacy append-only history changed: ' + name)
        else:
            p.require(path.stat().st_size == item['size'] and p.digest(path) == item['sha256'],
                      'Legacy file changed: ' + name)


def migrate(args, p):
    p.approved(args)
    p.require(args.role == 'codex' and args.confirmed_idle, 'Explicit confirmation of no in-flight work required')
    plan_path = p.real(args.plan)
    p.require(p.inside(plan_path, Path.cwd()), 'Plan must be in Codex workspace')
    p.require(p.digest(plan_path).lower() == args.plan_sha256.lower(), 'Reviewed plan hash changed')
    plan = p.readj(plan_path)
    p.require(plan['schema'] == 'agent-pair-migration/v1', 'Unknown migration schema')
    cfg = plan['config']
    shared, own, peer = p.real(args.shared), p.real(Path.cwd()), p.real(cfg['workspaces']['dsh'])
    p.require(p.key(shared) == p.key(cfg['shared']) and p.key(own) == p.key(cfg['workspaces']['codex']),
              'Plan root/cwd mismatch')
    p.require(peer.is_dir(), 'Peer root missing')
    p.separated(shared, own, peer)
    p.require(not any((parent / 'pair.json').is_file() for parent in shared.parents), 'Nested pair root')
    for item in list(plan['drafts'].values()) + plan['tools']:
        p.check_ref(item)
    proposed = plan['drafts']['README.proposed.md']
    p.require(args.readme_sha256.lower() == proposed['sha256'].lower(), 'Wrong approved README hash')
    p.require(p.digest(shared / 'README.md') == proposed['sha256'],
              'User must install exact reviewed README first; migration never writes it')
    receipt = plan_path.parent / 'migration.result.json'
    p.require(not receipt.exists(), 'Migration receipt exists; do not repeat')
    # Inspect before creating even a lock: normal preflight failure writes nothing to shared root.
    current = inventory(shared, p)
    p.require(set(current['files']) == set(plan['legacy']['files']) and
              current['directories'] == plan['legacy']['directories'], 'Legacy tree changed')
    with p.lock(shared / '.control.lock'):
        verify_history(shared, plan['legacy'], p, proposed['sha256'])
        for name in NEW_DIRS:
            (shared / name).mkdir(exist_ok=False)
        p.newj(shared / 'control.json', dict(pair_id=cfg['pair_id'], owner='codex', offer=None,
               active=None, cli_verified=None, created_at=p.now()))
        p.newj(shared / 'members/codex.json', dict(pair_id=cfg['pair_id'], role='codex', workspace=str(own),
               nonce=secrets.token_hex(32), joined_at=p.now()))
        installed = dict(cfg, migration={'plan': p.ref(plan_path), 'legacy_readme': plan['drafts']['README.before.md']})
        # pair.json is the last initialization marker. Partial failures are never auto-overwritten.
        p.newj(shared / 'pair.json', installed)
        pair = p.Pair(shared)
        pair.event('codex', 'migrated', plan=p.ref(plan_path))
        verify_history(shared, plan['legacy'], p, proposed['sha256'], compare_listing=False)
        result = {'migrated': True, 'legacy_history_preserved': True, 'status': pair.status()}
        p.newj(receipt, result)
        return result
