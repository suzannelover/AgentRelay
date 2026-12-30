"""Agent Pair v2.3. Submit once to the local Desktop host or attach a closed v2.1 run."""
import argparse, hashlib, json, os, sys, time, uuid
from pathlib import Path
import worker_v2 as v

HOME=Path.home()/'.codex'/'agent-pair-desktop'
check=v.check


def connected():
    check(HOME.resolve()==HOME, 'Redirected plugin home')
    info=v.load(HOME/'ready.json')
    check(info.get('version')==22 and info.get('catalog') is True and info['provider']=='deepseek-account'
          and info['model']=='deepseek-flash', 'Incorrect desktop plugin')
    return info


def paths(key):
    check(len(key)==64 and all(ch in '0123456789abcdef' for ch in key),'Bad receipt id')
    return HOME/'inbox'/(key+'.json'), HOME/'reports'/(key+'.jsonl')


def build(a):
    p=v.read_pair(a.shared)
    check(p['pair_id']==a.pair_id and p['state']=='confirmed','Wrong pair')
    c,w=(Path(p['workspaces'][k]) for k in ('codex','dsh'))
    check(w==Path.cwd().resolve() and not HOME.is_relative_to(w),'Wrong workspace')
    check(v.ID.fullmatch(a.task) and not a.task.endswith('.') and not Path(a.task).is_reserved(),'Invalid task')
    receipt=Path(a.authorization).resolve(strict=True)
    check(receipt.is_relative_to(c) and v.digest(receipt)==a.sha256,'Receipt mismatch')
    proof=receipt.read_text(encoding='utf-8-sig')
    check(a.task in proof and a.pair_id in proof,'Unbound authorization')
    job=dict(kind=a.action,approved=a.approved,pair=a.pair_id,task=a.task,version=22,
             codex=str(c),worker=str(w),shared=str(Path(a.shared).resolve()),
             authorization=str(receipt),create=a.create_project,title=a.title)
    root=c/'.agent-pair'/a.pair_id/'v2'
    check(root.resolve()==root,'Redirected run directory')
    if a.action=='attach':
        log=Path(a.previous).resolve(strict=True)
        check(log.parent==root and log.suffix=='.jsonl','Foreign log')
        events=[json.loads(line) for line in log.read_text(encoding='utf8').splitlines()]
        first,end=events[0],events[-1]
        check(first['task']==a.task and first['pair']==a.pair_id and Path(first['cwd'])==w
              and end['event']=='exit' and v.SESSION.fullmatch(end['session'])
              and end['session'] in proof,'Missing authorization or closed run')
        job.update(previous=str(log),session=end['session'])
    else:
        a.resume=None
        _,text,_,_=v.prepare(a)
        job.update(prompt=str(Path(a.prompt).resolve()),promptHash=hashlib.sha256(text.encode()).hexdigest())
    return root,job


def publish(a):
    root,job=build(a)
    key=a.sha256
    target,report=paths(key)
    info=connected()
    check(v.desktop()['version']==a.version,'Recheck desktop version')
    check(not report.exists() and not target.exists(),'Already submitted; inspect status only')
    root.mkdir(exist_ok=True,parents=True)
    lock=root/(a.task+'.running')
    check(not lock.exists(),'Active headless worker')
    stamp=root/(key+'.jsonl')
    job.update(boot=info['boot'],expires=int(time.time()*1000)+60000)
    dest=root/(a.task+'.desktop')
    check(not dest.exists(),'Desktop task already assigned')
    with stamp.open('x',encoding='utf8') as f:
        f.write(json.dumps(dict(event='desktop-request',key=key,kind=a.action,pair=a.pair_id,
             task=a.task,cwd=job['worker'],shared=job['shared'],promptHash=job.get('promptHash'),report=str(report)))+'\n')
    with dest.open('x') as f:
        f.write(key)
    check(not lock.exists(),'Concurrent headless worker, check run and assignment locally')
    temp=target.with_name(str(uuid.uuid4())+'.tmp')
    with temp.open('x',encoding='utf-8') as f:
        json.dump(job,f)
    temp.rename(target)
    print(json.dumps({'event':'published','key':key,'report':str(report)}),flush=True)
    return follow(key,a.wait)


def follow(key,wait):
    _,report=paths(key)
    until=time.monotonic()+wait
    i=0
    while True:
        if report.is_file():
            lines=report.read_text(encoding='utf8').splitlines(keepends=True)
            for raw in lines[i:]:
                if not raw.endswith('\n'):
                    break
                row=json.loads(raw)
                print(json.dumps(row),flush=True)
                i+=1
                if row['event']=='blocked':
                    return 1
                if row['event']=='attached':
                    return 0
                if row['event']=='ended':
                    return 0 if row['reason']=='completed' and row['turns']==1 else 1
        if time.monotonic()>=until:
            print('No terminal receipt yet. Inspect Desktop and status; do not resubmit.')
            return 3
        time.sleep(0.75)


def refresh(key):
    """Only re-announce an existing, attached session. Never invokes a model."""
    target,report=paths(key)
    check(v.load(report)['event']=='attached','Only a completed attach can be refreshed')
    temp=target.with_name(str(uuid.uuid4())+'.tmp')
    ticket={'boot':connected()['boot'],'expires':int(time.time()*1000)+60000}
    with temp.open('x') as f:
        json.dump(ticket,f)
    temp.rename(target.with_suffix('.refresh'))
    print('Refresh requested. Verify the project sidebar.')
    return 0


def main():
    p=argparse.ArgumentParser(description=__doc__)
    subs=p.add_subparsers(required=True,dest='action')
    subs.add_parser('inspect')
    ref=subs.add_parser('refresh')
    ref.add_argument('--sha256',required=True,type=str.lower)
    ref.add_argument('--approved',action='store_true',required=True)
    for op in ('new','attach','status'):
        s=subs.add_parser(op,help='Initial dispatch only. For handoff use handoff.py read' if op=='status' else None)
        s.add_argument('--wait',type=int,default=0 if op=='status' else 90)
        s.add_argument('--sha256',required=True,type=str.lower)
        if op=='status':
            continue
        for name in ('pair-id','shared','task','version','authorization','prompt' if op=='new' else 'previous'):
            s.add_argument('--'+name,required=True)
        s.add_argument('--approved',required=True,action='store_true')
        s.add_argument('--create-project',action='store_true')
        s.add_argument('--title')
    a=p.parse_args()
    if a.action=='inspect':
        print(json.dumps({**v.desktop(), 'plugin':connected()['version']}))
        return 0
    if a.action=='refresh':
        return refresh(a.sha256)
    if a.action=='status':
        return follow(a.sha256,a.wait)
    return publish(a)


if __name__=='__main__':
    try:
        sys.exit(main())
    except (KeyError,IndexError,ValueError,TypeError,OSError) as e:
        sys.exit('Agent Pair Desktop stopped: '+str(e))
