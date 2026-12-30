"""Agent Pair. Windows desktop DSH only. No implicit retries or credential export."""
from pathlib import Path
import argparse, datetime, hashlib, json, os, re, subprocess, sys, threading

HERE = Path(__file__).resolve().parent
SESSION = re.compile(r'session-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')
ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,95}')


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_pair(shared):
    shared = Path(shared).resolve(strict=True)
    p = load(shared / 'pair.json')
    check(p['version'] == 2 and ID.fullmatch(p['pair_id']), 'Invalid v2 identity')
    check(p['initiator'] in ('codex', 'dsh') and p['state'] in ('confirmed','pending'), 'Invalid pairing')
    paths = [shared]
    for role in ('codex','dsh'):
        value = p['workspaces'][role]
        if value is None and p['state'] == 'pending' and role != p['initiator']:
            continue
        check(value and Path(value).is_absolute(), 'Missing absolute workspace')
        root = Path(value).resolve(strict=True)
        check(root.is_dir() and all(not root.is_relative_to(q) and not q.is_relative_to(root)
                                    for q in paths), 'Invalid or overlapping workspaces')
        p['workspaces'][role] = str(root)
        paths.append(root)
    check(not p["pair_id"].endswith(".") and not Path(p["pair_id"]).is_reserved(), "Unsafe pair ID")
    if p['state'] == 'confirmed':
        check(p.get('peer_entry'), 'Missing peer confirmation')
    return {k:p[k] for k in ('version','pair_id','state','initiator','workspaces')}


def desktop():
    # Read the Desktop installation, never the global npm shim.
    ps = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    code = r"""
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$ErrorActionPreference = 'Stop'
if ($env:DSH_DESKTOP_EXE) {
 $app = $env:DSH_DESKTOP_EXE
} else {
$w = New-Object -ComObject WScript.Shell
$links = @("$([Environment]::GetFolderPath('Desktop'))\DeepSeek Harness.lnk", "$env:PUBLIC\Desktop\DeepSeek Harness.lnk", "$env:ProgramData\Microsoft\Windows\Start Menu\Programs\DeepSeek Harness.lnk", "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\DeepSeek Harness.lnk")
foreach ($lnk in $links) {
 if (Test-Path -LiteralPath $lnk) {
  $app = $w.CreateShortcut($lnk).TargetPath
  if (Test-Path -LiteralPath $app) { break }
 }
}
}
if (!$app -or !(Test-Path -LiteralPath $app)) { throw 'Desktop executable missing' }
@{app=$app;version=(Get-Item -LiteralPath $app).VersionInfo.FileVersion} | ConvertTo-Json -Compress
"""
    info = json.loads(subprocess.check_output([str(ps), '-NoProfile','-NonInteractive','-Command',code],
                                              encoding='utf-8', stderr=subprocess.PIPE, timeout=15))
    app = Path(info['app']).resolve(strict=True)
    check(app.is_file() and app.name == 'DeepSeek Harness.exe', 'Unexpected desktop application')
    cli = (app.parent / 'resources/runtime/cli/bin/dsh.cmd').resolve(strict=True)
    check(cli.is_file() and cli.is_relative_to(app.parent), 'CLI missing or outside Desktop')
    ver = re.match(r'^(\d+)\.(\d+)\.(\d+)', info['version'])
    check(ver and tuple(map(int, ver.groups())) >= (0,3,0), 'Requires DSH Desktop 0.3 or later')
    return dict(cli=str(cli), version=info['version'], provider='deepseek-account', model='deepseek-flash')


def prepare(args):
    p = read_pair(args.shared)
    check(p['state'] == 'confirmed' and p['pair_id'] == args.pair_id, 'Unconfirmed or wrong pair')
    codex, worker = (Path(p['workspaces'][k]) for k in ('codex','dsh'))
    check(Path.cwd().resolve() == worker, 'Wrong worker cwd')
    check(ID.fullmatch(args.task) and not args.task.endswith('.') and not Path(args.task).is_reserved(), 'Invalid task')
    check(not os.environ.get('DSH_HOME') or Path(os.environ['DSH_HOME']).resolve() == Path.home()/'.dsh',
          'Unexpected DSH home')
    auth, prompt = (Path(q).resolve(strict=True) for q in (args.authorization, args.prompt))
    check(all(q.is_file() and q.is_relative_to(codex) for q in (auth,prompt)), 'Inputs outside Codex')
    check(auth != prompt and auth.stat().st_size and digest(auth) == args.sha256.lower(), 'Authorization mismatch')
    proof = auth.read_text(encoding='utf-8-sig')
    check(args.pair_id in proof and args.task in proof, 'Authorization missing task or pair ID')
    text = prompt.read_text(encoding='utf-8-sig')
    check(all(x in text for x in (args.task, args.pair_id, args.sha256.lower(),
                                  'agent-pair/tasks/'+args.task+'.md')), 'Incomplete prompt')
    root = codex/'.agent-pair'/args.pair_id/'v2'
    check(root.resolve() == root, 'Redirected run directory')
    check(not (root/(args.task+'.desktop')).exists(), 'Desktop owns this task; do not launch headless')
    result = worker/'agent-pair'/'tasks'/(args.task+'.md')
    check(result.resolve() == result, 'Redirected task record')
    if args.resume:
        prev = Path(args.resume).resolve(strict=True)
        check(prev.parent == root and prev.suffix == '.jsonl', 'Foreign run')
        records = [json.loads(x) for x in prev.read_text(encoding='utf-8').splitlines()]
        old = records[0]
        check(old['task'] == args.task and old['pair'] == args.pair_id and old['cwd'] == str(worker),
              'Unrelated session')
        check(records[-1]['event'] == 'exit' and records[-1]['session'] and
              SESSION.fullmatch(records[-1]['session']) and result.is_file(), 'No closed recorded session')
        sid = records[-1]['session']
        check(sid in auth.read_text(encoding='utf-8-sig'), 'Session missing from continuation approval')
    else:
        check(not result.exists(), 'Task exists, check previous run')
        sid = None
    return root, text, sid, result


def command(info, sid):
    env = os.environ.copy()
    env.update(DSH_PERMISSION_MODE='workspace-write', AP_CLI=info['cli'], AP_PATCH=str(HERE/'account.yml'))
    # Only fixed flags and a validated UUID reach cmd. Task text travels over stdin.
    cmd = (r'""%AP_CLI%" --profile headless --patch "%AP_PATCH%" --json '
           r'--permission-mode workspace-write --approval-policy ask')
    if sid:
        check(SESSION.fullmatch(sid), 'Bad session id')
        cmd += ' --session-id '+sid
    cmd += ' -"'
    shell = str(Path(os.environ['SystemRoot'])/'System32/cmd.exe')
    return subprocess.list2cmdline([shell])+' /d /v:off /s /c '+cmd, env


def monitor(stream, expected, emit):
    sid = reason = None
    malformed = False
    for raw in stream:
        try:
            e = json.loads(raw)
            kind = e['type']
            if kind == 'session':
                check(not sid and SESSION.fullmatch(e['sessionId']) and
                      (not expected or expected == e['sessionId']) and
                      Path(e['cwd']).resolve() == Path.cwd().resolve(), 'Session mismatch')
                sid = e['sessionId']
                emit('session', session=sid)
            elif kind == 'final':
                check(sid and not reason and e['sessionId'] == sid, 'Final mismatch')
                obj = e.get('reason') or {}
                reason = obj.get('kind')
                check(reason in ('completed','error','aborted'), 'Unknown outcome')
                code = (obj.get('error') or {}).get('code','')
                emit('final', reason=reason, code=code if re.fullmatch('[A-Z0-9_]{1,60}',code) else None)
            elif kind in ('status','tool_call','tool_result'):
                emit(kind)
        except (ValueError, KeyError, TypeError, AttributeError, OSError):
            malformed = True
    return sid, reason == 'completed' and not malformed


def run(args):
    root, text, expected, result = prepare(args)
    info = desktop()
    check(info['version'] == args.version, 'Version changed; recheck Desktop')
    cmd, env = command(info, expected)
    root.mkdir(parents=True, exist_ok=True)
    lock = root/(args.task+'.running')
    with lock.open('x', encoding='utf-8') as guard:
        guard.write(str(os.getpid()))
    # A crash leaves a lock for manual verification. A receipt is never retried.
    log = root/(args.sha256.lower()+'.jsonl')
    proc = None
    try:
        check(not (root/(args.task+'.desktop')).exists(), 'Desktop owns this task')
        with log.open('x',encoding='utf-8') as f:
            def emit(event, **data):
                row = json.dumps(dict(event=event, time=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                      **data), ensure_ascii=True)
                print(row, file=f, flush=True)
                print(row, flush=True)
            emit('start', pair=args.pair_id, task=args.task, cwd=str(Path.cwd().resolve()), **info,
                 authorization=args.sha256.lower(), prompt=hashlib.sha256(text.encode()).hexdigest(),
                 resume=expected, permission='workspace-write')
            proc = subprocess.Popen(cmd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            errors = []
            def diagnostics():
                for line in proc.stderr:
                    match = re.match(rb'^dsh: ([A-Z0-9_]{2,60}):',line)
                    if match and len(errors)<4:
                        errors.append(match[1].decode('ascii'))
            thread = threading.Thread(target=diagnostics, daemon=True)
            thread.start()
            def feed():
                try:
                    with proc.stdin:
                        proc.stdin.write(text.encode('utf-8'))
                except BrokenPipeError:
                    pass
            writer = threading.Thread(target=feed, daemon=True)
            writer.start()
            sid, ok = monitor(proc.stdout, expected, emit)
            rc = proc.wait()
            thread.join()
            writer.join()
            recorded = result.resolve() == result and result.is_file() and result.stat().st_size > 0
            emit('exit', rc=rc, session=sid, stream_ok=ok, record=recorded, diagnostics=errors)
            return 0 if rc == 0 and ok and recorded else 1
    finally:
        if proc is None or proc.poll() is not None:
            lock.unlink()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    subs = p.add_subparsers(dest='action',required=True)
    subs.add_parser('inspect')
    subs.add_parser('status').add_argument('--shared', required=True)
    r = subs.add_parser('run')
    for name in ('shared','pair-id','task','prompt','authorization','sha256','version'):
        r.add_argument('--'+name, required=True)
    r.add_argument('--resume')
    r.add_argument('--approved', action='store_true', required=True)
    a = p.parse_args()
    if a.action == 'status':
        print(json.dumps(read_pair(a.shared), ensure_ascii=True))
        return 0
    if a.action == 'inspect':
        print(json.dumps(desktop(),ensure_ascii=True))
        return 0
    return run(a)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        sys.exit('Agent Pair stopped: '+str(exc))

