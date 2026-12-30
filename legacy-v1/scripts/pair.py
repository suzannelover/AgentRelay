#!/usr/bin/env python3
"""Local Agent Pair v1. No networking, installs, daemon, or implicit DSH calls."""
import argparse
import contextlib
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import uuid

VERSION = 1
ROLES = ('codex', 'dsh')


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def real(path):
    return Path(path).expanduser().resolve()


def key(path):
    return os.path.normcase(str(real(path)))


def inside(path, root):
    try:
        return os.path.commonpath([key(path), key(root)]) == key(root)
    except ValueError:
        return False


def separated(*paths):
    for i, a in enumerate(paths):
        for b in paths[i + 1:]:
            require(not inside(a, b) and not inside(b, a),
                    f'Paths overlap after resolution: {a} / {b}')


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def ref(path):
    path = real(path)
    require(path.is_file(), f'Not a file: {path}')
    return {'path': str(path), 'sha256': digest(path)}


def check_ref(item):
    require(isinstance(item, dict) and isinstance(item.get('path'), str), 'Invalid file ref')
    require(Path(item['path']).is_absolute(), 'Ref must be absolute')
    require(re.fullmatch(r'[a-fA-F0-9]{64}', item.get('sha256', '')) is not None, 'Invalid SHA256')
    require(digest(item['path']).lower() == item['sha256'].lower(), f'Hash mismatch: {item["path"]}')
    return real(item['path'])


def readj(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def new_text(path, text):
    with open(path, 'x', encoding='utf-8', newline='\n') as stream:
        stream.write(text)
        stream.flush()
        os.fsync(stream.fileno())


def newj(path, value):
    new_text(path, json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def replacej(path, value):
    temp = Path(str(path) + '.' + uuid.uuid4().hex + '.tmp')
    newj(temp, value)
    os.replace(temp, path)


@contextlib.contextmanager
def lock(path):
    # No stale-lock expiry: absence of a parent PID does not prove workers stopped.
    path = Path(path)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise ValueError(f'Lock exists; do not auto-remove: {path}')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump({'pid': os.getpid(), 'at': now()}, stream)
        yield
    finally:
        path.unlink()


class Pair:
    def __init__(self, root):
        self.root = real(root)
        self.cfg = readj(self.root / 'pair.json')
        require(self.cfg.get('version') == VERSION, 'Unsupported protocol; do not migrate automatically')
        require(key(self.cfg['shared']) == key(self.root), 'Shared root moved or mismatched')
        separated(self.root, *self.cfg['workspaces'].values())
        for child in ('pair.json', 'control.json', 'members', 'handshake', 'mailbox/to-codex',
                      'mailbox/to-dsh', 'activity', 'activity/codex.md', 'activity/dsh.md',
                      'checkpoints', 'contracts', 'reference',
                      'events.jsonl', '.control.lock'):
            require(inside(self.root / child, self.root), 'Shared protocol path redirects outside shared root')
            require(key(self.root / child) == os.path.normcase(os.path.abspath(self.root / child)),
                    'Protocol path is redirected; refuse directory/file alias')

    def guard(self, role):
        require(role in ROLES, 'Unknown role')
        require(key(Path.cwd()) == key(self.cfg['workspaces'][role]), 'Run from your registered workspace ROOT')
        member = readj(self.root / 'members' / (role + '.json'))
        self.member_valid(role, member)

    def member_valid(self, role, item):
        require(item['pair_id'] == self.cfg['pair_id'] and item['role'] == role, 'Member belongs to another pair/role')
        require(key(item['workspace']) == key(self.cfg['workspaces'][role]), 'Member workspace changed')
        require(re.fullmatch('[a-f0-9]{64}', item['nonce']) is not None, 'Invalid challenge nonce')

    def control(self):
        value = readj(self.root / 'control.json')
        require(value['pair_id'] == self.cfg['pair_id'], 'Control belongs to another pair')
        return value

    def event(self, actor, event, **fields):
        value = dict(ts=now(), pair_id=self.cfg['pair_id'], actor=actor, event=event, **fields)
        with open(self.root / 'events.jsonl', 'a', encoding='utf-8', newline='\n') as stream:
            stream.write(json.dumps(value, ensure_ascii=False) + '\n')
            stream.flush()
            os.fsync(stream.fileno())

    def save(self, value):
        value['updated_at'] = now()
        replacej(self.root / 'control.json', value)

    def owned(self, role, idle=False):
        value = self.control()
        require(value['owner'] == role, 'This role is not the current orchestrator')
        require(value['offer'] is None, 'Handoff pending; no dispatch until accepted')
        if idle:
            require(value['active'] is None, 'Unclosed task blocks this action')
        return value

    def local(self, role):
        path = real(self.cfg['workspaces'][role]) / '.agent-pair' / self.cfg['pair_id']
        require(inside(path, self.cfg['workspaces'][role]), 'Local protocol directory escapes workspace')
        return path

    def answer(self, role):
        other = 'dsh' if role == 'codex' else 'codex'
        member_path = self.root / 'members' / (other + '.json')
        item = readj(member_path)
        self.member_valid(other, item)
        response = dict(pair_id=self.cfg['pair_id'], role=role, peer=other,
                        peer_member=ref(member_path),
                        response=hashlib.sha256(item['nonce'].encode()).hexdigest())
        path = self.root / 'handshake' / (role + '.json')
        if path.exists():
            require(readj(path) == response, 'Existing handshake conflicts; do not overwrite')
        else:
            newj(path, response)

    def handshake(self):
        missing = []
        for role in ROLES:
            path = self.root / 'members' / (role + '.json')
            if not path.exists():
                missing.append('member:' + role)
            else:
                self.member_valid(role, readj(path))
        for role in ROLES:
            path = self.root / 'handshake' / (role + '.json')
            if not path.exists():
                missing.append('response:' + role)
                continue
            response = readj(path)
            other = 'dsh' if role == 'codex' else 'codex'
            require(response['pair_id'] == self.cfg['pair_id'] and response['role'] == role
                    and response['peer'] == other, 'Stale or foreign handshake')
            peer_path = check_ref(response['peer_member'])
            require(key(peer_path) == key(self.root / 'members' / (other + '.json')), 'Wrong peer ref')
            expected = hashlib.sha256(readj(peer_path)['nonce'].encode()).hexdigest()
            require(response['response'] == expected, 'Challenge response mismatch')
        return {'file_verified': not missing, 'missing': missing}

    def status(self):
        value = self.control()
        cli = value.get('cli_verified')
        if cli:
            check_ref(cli['evidence'])
        return dict(pair_id=self.cfg['pair_id'], shared=str(self.root),
                    workspaces=self.cfg['workspaces'], owner=value['owner'],
                    offer=value['offer'], active=value['active'],
                    recoveries=value.get('recoveries', []),
                    cli_verified=cli, **self.handshake())


def approved(args):
    require(args.user_approved, 'Explicit user approval required; flag does not replace actual consent')


def initialize(args):
    approved(args)
    shared, own, peer = real(args.shared), real(Path.cwd()), real(args.peer)
    require(peer.is_dir(), 'Peer workspace must exist; do not create it')
    separated(shared, own, peer)
    require(shared.parent.is_dir(), 'Shared parent must already exist')
    require(not any((parent / 'pair.json').is_file() for parent in shared.parents),
            'Shared root would be nested in another pair shared root')
    init_lock = shared.parent / ('.' + shared.name + '.agent-pair-init.lock')
    with lock(init_lock):
        require(not shared.exists() or (shared.is_dir() and not any(shared.iterdir())),
                'Shared root is nonempty; join or stop, never overwrite')
        shared.mkdir(exist_ok=True)
        other = 'dsh' if args.role == 'codex' else 'codex'
        cfg = dict(version=VERSION, pair_id='pair-' + uuid.uuid4().hex,
                   shared=str(shared), workspaces={args.role: str(own), other: str(peer)},
                   created_at=now(), profile='headless')
        for folder in ('members', 'handshake', 'mailbox/to-codex', 'mailbox/to-dsh',
                       'activity', 'checkpoints', 'contracts', 'reference'):
            (shared / folder).mkdir(parents=True, exist_ok=True)
        newj(shared / 'pair.json', cfg)
        newj(shared / 'control.json', dict(pair_id=cfg['pair_id'], owner='codex', offer=None,
                                         active=None, cli_verified=None, created_at=now()))
        for role in ROLES:
            new_text(shared / 'activity' / (role + '.md'), '# ' + role + ' activity (append-only)\n')
        new_text(shared / 'events.jsonl', '')
        new_text(shared / 'README.md', SHARED_RULES)
        newj(shared / 'members' / (args.role + '.json'), dict(pair_id=cfg['pair_id'], role=args.role,
              workspace=str(own), nonce=secrets.token_hex(32), joined_at=now()))
        pair = Pair(shared)
        with lock(shared / '.control.lock'):
            pair.event(args.role, 'initialized')
    return pair.status()


SHARED_RULES = '''# Agent Pair v1 — 用户批准的初始化规则

每次开工先读本文件、pair.json、双方 activity 尾部与本次获准契约，再核对新检查点和消息。
Codex 默认编排，DSH 执行；用户可批准交接。未经批准不得扩大任务、输入、费用或写权限。
双方工作区各自可写、对方只读。产物/原始证据留在各自工作区。
contracts/、reference/、本 README 和 pair.json 初始化后仅用户维护，Agent 不自行改写。
mailbox/to-dsh 仅 Codex 新建，to-codex 仅 DSH 新建；不覆盖、不删除历史。
activity/<自己>.md 仅追加；对方只读。checkpoints/<自己>.json 可更新，只保存指针。
members/、handshake/ 仅各端新建。events.jsonl 仅追加。
control.json 和 .control.lock 是获批协议管理例外，仅脚本持锁修改，不包含业务产物。
消息带 pair_id、task_id、seq、from/to、kind、summary、refs(绝对路径+SHA256)、reply_to、hop<=6、deadline。
summary 仅结论/请求/卡点，最长400字；正文和原始证据用指针，不复制进消息。
不读、不打印、不传输凭据。不使用 RPC 桥接。建目录/下载/起服务等先说明并获批。
任务契约含 cwd/objective/allowed_inputs/forbidden/write_scope/acceptance/evidence_required，批准后由用户落库。
同一任务的用户授权在两端共同生效：当前主导方记录来源并传递，执行端核验后直接执行，不要求用户在另一端重复批准。契约和审批记录用同一 authorization_id 关联，只在范围/费用变化或来源无法核实时由主导方统一询问。
DSH 收尾：保存获准证据、追加自己的 activity、发 reply 指向产物与哈希；不回调 Codex 派活。
进程退出不是验收通过；Codex 独立复核并留证据。无后台自动监听、无自动超时抢占。
主导权通过 offer/accept，异常恢复由用户确认；未关闭任务阻止交接。
目录协议不是 OS 权限控制。协议变更须用户批准，不在旧共享区自动升级。
'''


def join(args):
    approved(args)
    pair = Pair(args.shared)
    require(pair.cfg['pair_id'] == args.pair_id, 'Pair ID mismatch')
    require(key(Path.cwd()) == key(pair.cfg['workspaces'][args.role]), 'Join from your workspace ROOT')
    with lock(pair.root / '.control.lock'):
        path = pair.root / 'members' / (args.role + '.json')
        if path.exists():
            pair.member_valid(args.role, readj(path))
        else:
            newj(path, dict(pair_id=pair.cfg['pair_id'], role=args.role,
                           workspace=str(real(Path.cwd())), nonce=secrets.token_hex(32), joined_at=now()))
        pair.answer(args.role)
        pair.event(args.role, 'joined')
    return pair.status()


def valid_id(value):
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,100}', value or '') is not None,
            'Invalid task/run ID')
    return value


def own_file(pair, role, path):
    path = real(path)
    require(inside(path, pair.cfg['workspaces'][role]) and path.is_file(), 'Evidence/checkpoint must be your own workspace file')
    return path


def load_contract(path):
    text = Path(path).read_text(encoding='utf-8-sig')
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        try:
            import yaml
        except ImportError:
            raise ValueError('Existing PyYAML needed for non-JSON YAML; do not auto-install')
        value = yaml.safe_load(text)
    require(isinstance(value, dict), 'Contract must be an object')
    return value


def approval(pair, path):
    value = readj(path)
    for field in ('approved_by', 'approved_at', 'purpose', 'contract', 'inputs', 'model',
                  'account_label', 'cost_estimate', 'scope', 'deadline'):
        require(value.get(field) is not None and value.get(field) != '', f'Missing approval: {field}')
    for field in ('approved_at', 'deadline'):
        stamp = dt.datetime.fromisoformat(value[field].replace('Z', '+00:00'))
        require(stamp.tzinfo is not None, f'{field} needs timezone')
        if field == 'deadline':
            require(stamp > dt.datetime.now(dt.timezone.utc), 'Approval expired')
    require(value['purpose'] in ('task', 'cli-smoke'), 'Unknown purpose')
    require(isinstance(value['inputs'], list), 'inputs must be a list')
    execution = value.get('execution_sandbox', {'mode': 'workspace-write', 'scope': 'one-run'})
    require(isinstance(execution, dict) and execution.get('mode') in ('workspace-write', 'danger-full-access'),
            'Unsupported execution sandbox mode')
    require(execution.get('scope') == 'one-run', 'Execution permission must be limited to one run')
    if execution['mode'] == 'danger-full-access':
        require(execution.get('full_host_write_acknowledged') is True
                and execution.get('approved_by') == value['approved_by'],
                'Full-host write permission requires explicit user acknowledgement in the same authorization')
    auth = value.get('authorization')
    require(isinstance(auth, dict), 'Missing single-source user authorization record')
    require(auth.get('schema') == 'agent-pair-single-source/v1', 'Unknown authorization schema')
    valid_id(auth.get('authorization_id'))
    require(auth.get('pair_id') == pair.cfg['pair_id'], 'Authorization belongs to another pair')
    require(auth.get('received_by') == 'codex', 'Headless dispatch must carry user authorization received by Codex')
    require(isinstance(auth.get('applies_to'), list) and len(auth['applies_to']) == 2
            and set(auth['applies_to']) == set(ROLES), 'The same authorization must apply to both roles')
    evidence = check_ref(auth.get('evidence'))
    require(inside(evidence, pair.cfg['workspaces']['codex']), 'User authorization record must be in Codex workspace')
    contract_path = check_ref(value['contract'])
    require(inside(contract_path, pair.root / 'contracts') or
            inside(contract_path, pair.cfg['workspaces']['codex']),
            'Contract must be in shared contracts/ or the authorizing Codex workspace')
    contract = load_contract(contract_path)
    for field in ('task_id', 'status', 'approved_by', 'cwd', 'objective', 'allowed_inputs',
                  'forbidden', 'write_scope', 'acceptance', 'evidence_required'):
        require(contract.get(field), f'Missing contract: {field}')
    valid_id(contract['task_id'])
    require(auth.get('task_id') == contract['task_id'], 'Authorization task mismatch')
    require(contract.get('authorization_id') == auth['authorization_id'], 'Contract/approval authorization ID mismatch')
    require(contract['approved_by'] == value['approved_by'], 'User approval attribution mismatch')
    require(contract['status'] == 'approved', 'Contract is not approved')
    require(key(contract['cwd']) == key(pair.cfg['workspaces']['dsh']), 'Contract cwd mismatch')
    for field in ('allowed_inputs', 'forbidden', 'write_scope', 'acceptance', 'evidence_required'):
        require(isinstance(contract[field], list) and contract[field], f'{field} must be a nonempty list')
    for item in contract['write_scope']:
        require(isinstance(item, str) and item.strip(), 'Invalid write scope')
        # Handle both separators even when validating on a non-Windows test host.
        clean = item.replace('\\', '/')
        require(not clean.startswith('/') and not re.match(r'^[A-Za-z]:', clean)
                and '..' not in clean.split('/'), 'Write scope must be workspace-relative, without ..')
        require(inside(real(pair.cfg['workspaces']['dsh']) / item, pair.cfg['workspaces']['dsh']), 'Write scope escapes workspace')
    shared_scope = contract.get('shared_write_scope', [])
    require(isinstance(shared_scope, list), 'shared_write_scope must be a list')
    allowed = {'activity/dsh.md', 'mailbox/to-codex/', 'events.jsonl', 'checkpoints/dsh.json'}
    require(set(shared_scope).issubset(allowed) and {'activity/dsh.md', 'mailbox/to-codex/'}.issubset(shared_scope),
            'Explicit bounded shared write exceptions required')
    roots = [pair.root, *map(real, pair.cfg['workspaces'].values())]
    for item in value['inputs']:
        input_path = check_ref(item)
        require(any(inside(input_path, root) for root in roots), 'Input outside paired roots; revise protocol before expanding')
    return value, contract


def run_dir(pair, run_id):
    path = pair.local('codex') / 'runs' / valid_id(run_id)
    require(inside(path, pair.cfg['workspaces']['codex']), 'Run directory escapes Codex workspace')
    return path


def prepare(pair, args):
    approved(args)
    require(args.role == 'codex', 'Only Codex dispatches headless workers')
    ctl = pair.owned(args.role, idle=True)
    require(pair.handshake()['file_verified'], 'Complete file handshake first')
    source = own_file(pair, args.role, args.approval)
    value, contract = approval(pair, source)
    authorization_id = value['authorization']['authorization_id']
    require(authorization_id not in ctl.get('used_authorizations', []),
            'This single-call authorization ID was already consumed; do not duplicate execution')
    approval_id = hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()
    require(approval_id not in ctl.get('used_approvals', []), 'This one-call approval was already consumed; obtain renewed approval')
    require(value['purpose'] == 'cli-smoke' or ctl['cli_verified'] is not None, 'Run an approved CLI smoke test first')
    if ctl['cli_verified']:
        check_ref(ctl['cli_verified']['evidence'])
    run_id = contract['task_id'] + '-' + uuid.uuid4().hex[:10]
    folder = run_dir(pair, run_id)
    folder.mkdir(parents=True, exist_ok=False)
    newj(folder / 'approval.json', value)
    prompt = '\n'.join([
        '你是本项目一次性 DSH worker，不继承 UI 会话记忆。只执行本次已批准契约，不新增任务。',
        '用户已经在 Codex 主导方批准本任务；这份授权对 Codex 和 DSH 同时生效，无需用户在 DSH 再批准一次。',
        f'先核验本次审批快照 {folder / "approval.json"} 及 authorization_id={authorization_id}。',
        '用户授权事实记录：' + json.dumps(value['authorization']['evidence'], ensure_ascii=False) + '；核对 pair/task/来源/哈希及范围后直接执行。',
        '只有授权缺失、哈希不符、过期或实际操作超出原范围时，在回执向 Codex 报告卡点，由主导方统一找用户确认；不再要求用户切换会话重复同意。',
        f'实际 cwd 必须为 {pair.cfg["workspaces"]["dsh"]}；先核对本地 AGENTS.md 和共享区 README.md。',
        f'共享区：{pair.root}；pair_id：{pair.cfg["pair_id"]}；run_id：{run_id}。',
        f'进场读取并核验契约：{value["contract"]["path"]} SHA256={value["contract"]["sha256"]}。',
        f'读取 {pair.root / "activity/codex.md"} 尾部和 {pair.root / "activity/dsh.md"} 尾部。',
        f'读取本次请求 {pair.root / "mailbox/to-dsh" / (run_id + "-1-codex.md")} 并核验 refs。',
        '除本次标准调度材料（本地规则、共享规则/配对状态、双方活动尾部、本次请求/审批/授权事实记录及契约）外，只读取 allowed_inputs；输入文件指针：' + json.dumps(value['inputs'], ensure_ascii=False),
        '遵循 write_scope/shared_write_scope、禁止项和验收要求；不读/打印/传输凭据，不安装下载起服务。',
        '收尾三件：产物与命令/退出码/获准原始证据留自己工作区；追加 activity/dsh.md（做了什么/产出/下一步）；',
        '在 mailbox/to-codex 新建 reply（pair_id/task_id/seq/from/to/kind/summary/refs绝对路径+SHA256/reply_to/hop<=6/deadline）。',
        '消息只传指针、不复制正文；不能完成如实说明。禁止再向 Codex 派活。',
    ]) + '\n'
    new_text(folder / 'prompt.txt', prompt)
    request = pair.root / 'mailbox/to-dsh' / (run_id + '-1-codex.md')
    refs = [value['contract'], ref(folder / 'prompt.txt'), ref(folder / 'approval.json'), value['authorization']['evidence']]
    lines = ['---', 'pair_id: ' + pair.cfg['pair_id'], 'task_id: ' + contract['task_id'],
             'run_id: ' + run_id, 'seq: 1', 'from: codex', 'to: dsh', 'kind: request',
             'summary: 执行已批准契约；任务输入及启动说明见refs，不扩大授权。', 'refs:']
    for item in refs:
        lines += ['  - path: ' + json.dumps(item['path'], ensure_ascii=False), '    sha256: ' + item['sha256']]
    lines += ['reply_to: null', 'hop: 1', 'deadline: ' + json.dumps(value['deadline']), '---', '']
    new_text(request, '\n'.join(lines))
    state = dict(run_id=run_id, pair_id=pair.cfg['pair_id'], purpose=value['purpose'],
                 authorization_id=authorization_id,
                 execution_sandbox_mode=value.get('execution_sandbox', {}).get('mode', 'workspace-write'),
                 phase='prepared', approval=ref(folder / 'approval.json'), prompt=ref(folder / 'prompt.txt'),
                 request=ref(request), created_at=now())
    newj(folder / 'state.json', state)
    ctl['active'] = dict(run_id=run_id, phase='prepared', state=str(folder / 'state.json'))
    ctl.setdefault('used_approvals', []).append(approval_id)
    ctl.setdefault('used_authorizations', []).append(authorization_id)
    pair.save(ctl)
    pair.event(args.role, 'request_sent', run_id=run_id, request=ref(request))
    return state


def run_task(pair, args):
    approved(args)
    require(args.role == 'codex', 'Only Codex launches this wrapper')
    folder = run_dir(pair, args.run_id)
    with lock(pair.root / '.control.lock'):
        ctl = pair.owned('codex')
        require(pair.handshake()['file_verified'], 'File handshake no longer valid')
        require(ctl['active'] and ctl['active']['run_id'] == args.run_id, 'Not the active run')
        state = readj(folder / 'state.json')
        require(state['phase'] == 'prepared', 'Already started or uncertain; do not retry')
        check_ref(state['approval'])
        check_ref(state['prompt'])
        check_ref(state['request'])
        launch_approval, _ = approval(pair, folder / 'approval.json')
        permission_mode = launch_approval.get('execution_sandbox', {}).get('mode', 'workspace-write')
        require(os.name == 'nt', 'CLI launcher v1 supports Windows only')
        shell = shutil.which('powershell.exe')
        require(shell, 'Windows PowerShell not found')
        launcher = Path(__file__).with_name('launch-worker.ps1')
        # The task is a file argument to a fixed PS script, never interpolated shell code.
        command = [shell, '-NoLogo', '-NoProfile', '-NonInteractive', '-File', str(launcher),
                   '-PromptPath', str(folder / 'prompt.txt'), '-Workspace', pair.cfg['workspaces']['dsh'],
                   '-PermissionMode', permission_mode]
        state.update(phase='starting', started_at=now(), wrapper_pid=os.getpid())
        replacej(folder / 'state.json', state)
        ctl['active']['phase'] = 'starting'
        pair.save(ctl)
        try:
            proc = subprocess.Popen(command, cwd=pair.cfg['workspaces']['dsh'],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except OSError:
            state['phase'] = 'uncertain'
            replacej(folder / 'state.json', state)
            ctl['active']['phase'] = 'uncertain'
            pair.save(ctl)
            raise
        state.update(phase='running', launcher_pid=proc.pid)
        replacej(folder / 'state.json', state)
        ctl['active']['phase'] = 'running'
        pair.save(ctl)
        pair.event('codex', 'running', run_id=args.run_id, launcher_pid=proc.pid)
    # No lock while waiting. Another client may inspect status but cannot dispatch/take over.
    code = proc.wait()
    with lock(pair.root / '.control.lock'):
        ctl = pair.owned('codex')
        require(ctl['active'] and ctl['active']['run_id'] == args.run_id, 'Active run changed unexpectedly')
        state.update(phase='exited' if code == 0 else 'uncertain', exit_code=code, exited_at=now())
        replacej(folder / 'state.json', state)
        ctl['active']['phase'] = state['phase']
        pair.save(ctl)
        pair.event('codex', 'worker_exited', run_id=args.run_id, exit_code=code)
    return state


def operate(args):
    if args.action in ('plan-migration', 'migrate'):
        from pair_migration import plan_migration, migrate
        return (plan_migration if args.action == 'plan-migration' else migrate)(args, sys.modules[__name__])
    if args.action == 'init':
        return initialize(args)
    if args.action == 'join':
        return join(args)
    pair = Pair(args.shared)
    if args.action == 'status':
        return pair.status()
    pair.guard(args.role)
    if args.action == 'sync':
        result = pair.status()
        result['activity'] = {}
        result['checkpoints'] = {}
        for role in ROLES:
            path = pair.root / 'activity' / (role + '.md')
            with open(path, 'rb') as stream:
                stream.seek(max(0, path.stat().st_size - 16384))
                result['activity'][role] = stream.read().decode('utf-8', errors='replace')[-8000:]
            pointer = pair.root / 'checkpoints' / (role + '.json')
            if pointer.exists():
                item = readj(pointer)
                require(item['pair_id'] == pair.cfg['pair_id'] and item['role'] == role, 'Foreign checkpoint')
                require(inside(item['ref']['path'], pair.cfg['workspaces'][role]), 'Checkpoint escapes role workspace')
                check_ref(item['ref'])
                result['checkpoints'][role] = item
        inbox = pair.root / 'mailbox' / ('to-' + args.role)
        result['inbox'] = [ref(p) for p in sorted(inbox.glob('*.md'), key=lambda p: p.stat().st_mtime)[-30:]]
        result['note'] = 'Read task-relevant refs yourself; no UI session injection or new authorization.'
        return result
    if args.action == 'run-task':
        return run_task(pair, args)
    with lock(pair.root / '.control.lock'):
        if args.action == 'finish-handshake':
            pair.answer(args.role)
            pair.event(args.role, 'handshake_response')
            return pair.status()
        if args.action == 'record':
            require(0 < len(args.summary) <= 400, 'Summary must be 1..400 characters')
            require('\n' not in args.summary and '\r' not in args.summary, 'Summary must be one line')
            item = dict(pair_id=pair.cfg['pair_id'], role=args.role, at=now(),
                        ref=ref(own_file(pair, args.role, args.checkpoint)))
            replacej(pair.root / 'checkpoints' / (args.role + '.json'), item)
            path = pair.root / 'activity' / (args.role + '.md')
            with open(path, 'a', encoding='utf-8', newline='\n') as stream:
                stream.write('\n## ' + now() + '\n' + args.summary + '\n检查点：' +
                             item['ref']['path'] + '\nSHA256: ' + item['ref']['sha256'] + '\n')
            pair.event(args.role, 'checkpoint', ref=item['ref'])
            return item
        if args.action == 'prepare-task':
            return prepare(pair, args)
        if args.action == 'offer-control':
            approved(args)
            ctl = pair.owned(args.role, idle=True)
            require(args.target != args.role, 'Target must be the other role')
            require(pair.handshake()['file_verified'], 'Handshake incomplete')
            offer = dict(id=uuid.uuid4().hex, source=args.role, target=args.target, at=now())
            ctl['offer'] = offer
            pair.save(ctl)
            pair.event(args.role, 'control_offered', offer=offer)
            return offer
        if args.action == 'accept-control':
            approved(args)
            require(pair.handshake()['file_verified'], 'Handshake no longer valid')
            ctl = pair.control()
            offer = ctl['offer']
            require(ctl['active'] is None, 'Unclosed task blocks handoff')
            require(offer and offer['id'] == args.offer_id and offer['target'] == args.role, 'Wrong handoff offer')
            ctl.update(owner=args.role, offer=None)
            pair.save(ctl)
            pair.event(args.role, 'control_accepted', offer_id=args.offer_id)
            return pair.status()
        if args.action == 'recover-control':
            approved(args)
            require(args.confirmed_stopped and args.reason.strip(), 'User must confirm full process tree stopped and give reason')
            require(pair.handshake()['file_verified'], 'Handshake incomplete')
            ctl = pair.control()
            evidence = ref(own_file(pair, args.role, args.evidence))
            old = ctl['owner']
            recovery = dict(id=uuid.uuid4().hex, previous=old, target=args.role, at=now(),
                            reason=args.reason, stopped_evidence=evidence, abandoned=ctl['active'])
            ctl.setdefault('recoveries', []).append(recovery)
            ctl['active'] = None
            ctl.update(owner=args.role, offer=None)
            pair.save(ctl)
            pair.event(args.role, 'control_recovered', recovery=recovery)
            return pair.status()
        if args.action == 'reconcile-run':
            approved(args)
            require(args.role == 'codex', 'Only Codex may reconcile its own run record')
            pair.owned('codex', idle=True)
            ctl = pair.control()
            recoveries = [r for r in ctl.get('recoveries', []) if r.get('abandoned')
                          and r['abandoned']['run_id'] == args.run_id]
            require(recoveries, 'No explicitly abandoned run to reconcile')
            path = run_dir(pair, args.run_id) / 'state.json'
            state = readj(path)
            require(state['phase'] != 'closed', 'Run already closed')
            state.update(phase='closed', verdict='failed', recovery_id=recoveries[-1]['id'],
                         evidence=ref(own_file(pair, args.role, args.evidence)), closed_at=now())
            replacej(path, state)
            pair.event(args.role, 'abandoned_run_reconciled', run_id=args.run_id)
            return state
        if args.action in ('resolve-run', 'close-task'):
            approved(args)
            require(args.role == 'codex', 'Codex owns these run records; do not write its workspace from DSH')
            ctl = pair.control()
            require(ctl['owner'] == args.role, 'Only current owner may resolve/close')
            require(ctl['active'] and ctl['active']['run_id'] == args.run_id, 'Not active run')
            folder = run_dir(pair, args.run_id)
            state = readj(folder / 'state.json')
            if args.action == 'resolve-run':
                require(args.confirmed_stopped and args.reason.strip(), 'Confirm full process tree stopped and explain')
                state.update(phase='stopped_confirmed', stopped_at=now(), stop_reason=args.reason)
                ctl['active']['phase'] = state['phase']
                event = 'run_stop_confirmed'
            else:
                require(state['phase'] in ('exited', 'stopped_confirmed'), 'Run must exit or be explicitly confirmed stopped')
                require(args.verdict != 'passed' or (state.get('exit_code') == 0 and state['phase'] == 'exited'),
                        'Cannot pass an interrupted or failed process')
                evidence = ref(own_file(pair, args.role, args.evidence))
                state.update(phase='closed', verdict=args.verdict, evidence=evidence, closed_at=now())
                ctl['active'] = None
                event = 'verdict_submitted'
            replacej(folder / 'state.json', state)
            pair.save(ctl)
            pair.event(args.role, event, run_id=args.run_id)
            return state
        if args.action == 'verify-cli':
            approved(args)
            require(args.role == 'codex', 'Codex independently verifies CLI smoke')
            ctl = pair.owned('codex', idle=True)
            state = readj(run_dir(pair, args.run_id) / 'state.json')
            require(state['purpose'] == 'cli-smoke' and state['phase'] == 'closed'
                    and state['verdict'] == 'passed' and state.get('exit_code') == 0,
                    'Need closed, passing, actual CLI smoke run')
            evidence = ref(own_file(pair, args.role, args.evidence))
            require(evidence == state['evidence'], 'Use the independently reviewed smoke evidence')
            ctl['cli_verified'] = dict(run_id=args.run_id, at=now(), evidence=evidence)
            pair.save(ctl)
            pair.event(args.role, 'cli_verified', evidence=evidence)
            return pair.status()
        raise ValueError('Unknown action')


def parser():
    root = argparse.ArgumentParser(description=__doc__)
    commands = root.add_subparsers(dest='action', required=True)
    actions = ('init', 'join', 'status', 'finish-handshake', 'sync', 'record', 'offer-control',
               'accept-control', 'recover-control', 'prepare-task', 'run-task', 'resolve-run',
               'close-task', 'verify-cli', 'reconcile-run', 'plan-migration', 'migrate')
    for action in actions:
        p = commands.add_parser(action)
        p.add_argument('--shared', required=True)
        if action != 'status':
            p.add_argument('--role', choices=ROLES, required=True)
        if action in ('init', 'join', 'offer-control', 'accept-control', 'recover-control',
                      'prepare-task', 'run-task', 'resolve-run', 'close-task', 'verify-cli', 'reconcile-run',
                      'plan-migration', 'migrate'):
            p.add_argument('--user-approved', action='store_true')
        if action in ('init', 'plan-migration'):
            p.add_argument('--peer', required=True)
        if action == 'plan-migration':
            p.add_argument('--out', required=True)
        if action == 'migrate':
            p.add_argument('--plan', required=True)
            p.add_argument('--plan-sha256', required=True)
            p.add_argument('--readme-sha256', required=True)
            p.add_argument('--confirmed-idle', action='store_true')
        if action == 'join':
            p.add_argument('--pair-id', required=True)
        if action == 'record':
            p.add_argument('--checkpoint', required=True)
            p.add_argument('--summary', required=True)
        if action == 'offer-control':
            p.add_argument('--target', choices=ROLES, required=True)
        if action == 'accept-control':
            p.add_argument('--offer-id', required=True)
        if action in ('recover-control', 'resolve-run'):
            p.add_argument('--confirmed-stopped', action='store_true')
            p.add_argument('--reason', required=True)
        if action == 'prepare-task':
            p.add_argument('--approval', required=True)
        if action in ('run-task', 'resolve-run', 'close-task', 'verify-cli', 'reconcile-run'):
            p.add_argument('--run-id', required=True)
        if action in ('close-task', 'verify-cli', 'recover-control', 'reconcile-run'):
            p.add_argument('--evidence', required=True)
        if action == 'close-task':
            p.add_argument('--verdict', choices=('passed', 'failed'), required=True)
    return root


def main():
    args = parser().parse_args()
    try:
        result = operate(args)
    except (ValueError, OSError, KeyError, TypeError) as error:
        print(json.dumps({'ok': False, 'error': str(error)}, ensure_ascii=False))
        return 2
    print(json.dumps({'ok': True, 'result': result}, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
