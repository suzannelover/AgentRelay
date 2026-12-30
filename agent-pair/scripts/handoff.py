"""Agent Pair v2.3. Local, pull-only handoff for a single registered Desktop task."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import uuid

import worker_v2 as v

REPORTS = Path.home()/'.codex'/'agent-pair-desktop'/'reports'
SESSIONS = Path.home()/'.dsh'/'sessions'
HASH = re.compile('[0-9a-f]{64}')
check = v.check


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()


def local(path):
    check(path.is_absolute() and path.resolve() == path, 'Unexpected redirected path')
    return path


def safe_id(value):
    check(isinstance(value, str) and v.ID.fullmatch(value) and not value.endswith('.')
          and not Path(value).is_reserved(), 'Invalid local identifier')
    return value


def blob(path, maximum=2*1024*1024):
    local(path)
    check(path.is_file() and path.stat().st_size <= maximum, 'Missing or oversized metadata')
    return path.read_bytes()


def obj(path):
    return json.loads(blob(path).decode('utf-8-sig'))


def tasks():
    # No DSH access. Only names from the current Codex project's own receipts.
    root = local(Path.cwd().resolve()/'.agent-pair')
    found = []
    if root.is_dir():
        for pair in sorted(root.iterdir()):
            if not pair.is_dir() or not v.ID.fullmatch(pair.name) or pair.name.endswith('.'):
                continue
            for marker in sorted(local(pair/'v2').glob('*.desktop')):
                row={'pair':safe_id(pair.name),'task':safe_id(marker.stem)}
                key=blob(marker,128).decode('ascii').strip()
                if HASH.fullmatch(key):
                    stamp=local(marker.parent/(key+'.jsonl'))
                    if stamp.is_file():
                        receipt=obj(stamp)
                        if (receipt.get('pair')==pair.name and receipt.get('task')==marker.stem
                                and receipt.get('key')==key and receipt.get('shared')):
                            row['sharedHint']=receipt['shared']
                found.append(row)
    return found


def bind(shared, task):
    shared = Path(shared).resolve(strict=True)
    local(shared/'pair.json')
    p = v.read_pair(shared)
    pair = safe_id(p['pair_id'])
    check(p['state']=='confirmed','Unconfirmed pair')
    codex,worker = (Path(p['workspaces'][k]) for k in ('codex','dsh'))
    check(Path.cwd().resolve()==codex, 'Run from the registered Codex root')
    root = local(codex/'.agent-pair'/pair/'v2')
    safe_id(task)
    key = blob(root/(task+'.desktop'),128).decode('ascii').strip()
    check(HASH.fullmatch(key), 'Invalid task pointer')
    receipt = obj(root/(key+'.jsonl'))
    report = local(REPORTS/(key+'.jsonl'))
    check(receipt['event']=='desktop-request' and receipt['key']==key and
          receipt['pair']==pair and receipt['task']==task and Path(receipt['cwd'])==worker
          and Path(receipt['report'])==report and receipt['kind'] in ('attach','new'),
          'Receipt does not match this task')
    if 'shared' in receipt:
        check(Path(receipt['shared'])==shared, 'Shared registration moved')
    raw = blob(report)
    check(raw.endswith(b'\n'), 'Desktop report still being written')
    rows = [json.loads(line) for line in raw.splitlines()]
    expected = ['attached'] if receipt['kind']=='attach' else ['created','submitted','ended']
    check(rows and [r['event'] for r in rows]==expected[:len(rows)], 'Incomplete or blocked dispatch')
    sid,ws = rows[0]['session'],rows[0]['workspaceId']
    check(v.SESSION.fullmatch(sid) and ws and all(r['session']==sid and
          r['workspaceId']==ws and Path(r['cwd'])==worker for r in rows), 'Foreign session')
    # Exact name lookup one directory below the session store. Never read other logs.
    matches = list(local(SESSIONS).glob('*/'+sid+'/session.v4.jsonl.zstd'))
    check(len(matches)==1, 'Session missing, duplicated or unsupported; no cursor advanced')
    source = local(matches[0])
    ident = dict(pair=pair,task=task,session=sid,receipt=key,workspace=ws,
                 codex=str(codex),worker=str(worker),shared=str(shared))
    state = local(root.parent/'handoff-v23'/(task+'.json'))
    record = local(worker/'agent-pair'/'tasks'/(task+'.md'))
    return ident, source, state, record, rows[-1]['event']


def clean(text):
    # Basic accidental-secret masking; never emit hidden messages, prompts or tool payloads.
    text = re.sub(r'(?i)\b(?:sk-[a-z0-9_-]{10,}|bearer\s+\S+)', '[redacted]', text)
    return re.sub(r'(?i)\b(api[_-]?key|password|token|secret)\s*[:=]\s*\S+', r'\1=[redacted]',text)


def text_of(msg):
    parts = msg.get('content',[])
    return clean(''.join(x.get('text','') for x in parts if x.get('type')=='text'))


def initial():
    return dict(seq=-1, offset=0, prefix=sha(b''), turn=0, step=0, open=False,
                outcome=None, jobs=[], tools=[], inbox={'next-step':[], 'next-turn':[]},
                userCount=0, lastUserSeq=None, lastTime=None, record=None)


def fold(state, event, delta):
    seq,t,a = event['seq'],event['type'],event['data']
    check(seq==state['seq']+1,'Session sequence gap or duplicate')
    state.update(seq=seq, lastTime=event.get('time'))
    def emit(kind, **kw):
        delta.append(dict(seq=seq,time=event.get('time'),turn=state['turn'],kind=kind,**kw))
    if t=='turn/start':
        state.update(turn=a['turn'],step=0,open=True,outcome=None)
        emit('turn-start')
    elif t=='step/start':
        state['step']=a['step']
    elif t=='turn/end':
        state.update(open=False,outcome=a['reason']['kind'])
        emit('turn-end',reason=state['outcome'])
    elif t=='agent/inbox/spliced':
        q = state['inbox'][a['target']]
        start,n = a['start'],a.get('removedCount',0)
        check(0<=start<=len(q) and 0<=n<=len(q)-start,'Invalid inbox splice')
        q[start:start+n] = [x.get('source',{}).get('kind')=='user' for x in a['inserted']]
        if any(q):
            emit('pending-input',target=a['target'])
    elif t=='user/message' and a.get('source',{}).get('kind')=='user':
        state['userCount']+=1
        state['lastUserSeq']=seq
        emit('user',text=text_of(a),afterInitial=state['userCount']>1,
             nonText=sum(x.get('type')!='text' for x in a['content']))
    elif t=='assistant/message':
        text = text_of(a['message'])
        if text.strip():
            emit('assistant',text=text)
    elif t in ('tool/call','job/registered'):
        if t=='tool/call':
            state['tools'].append(a['callId'])
        else:
            state['jobs'].append(a['jobId'])
    elif t in ('tool/result','job/settled'):
        if t=='tool/result':
            key,bag = a['message']['toolCallId'],state['tools']
            if a['message'].get('isError'):
                emit('tool-error',step=state['step'])
        else:
            key,bag = a['jobId'],state['jobs']
            if a.get('status')!='completed':
                emit('job-ended',status=a.get('status'))
        if key in bag:
            bag.remove(key)


def header(data, ident):
    check(data.get('type')=='session' and data['version']==4 and
          data['id']==ident['session'] and Path(data['cwd'])==Path(ident['worker'])
          and not data.get('parentSession') and not data.get('delegationDepth'),
          'Wrong session, version, parent or workspace')


def frames(f, size):
    """Yield only complete Zstandard frames within the point-in-time file boundary."""
    import zstandard
    decoder = zstandard.ZstdDecompressor()
    pending = b''
    while pending or f.tell()<size:
        z=decoder.decompressobj()
        raw,plain=bytearray(),bytearray()
        while True:
            block=pending or f.read(min(16384,size-f.tell()))
            if not block:
                return
            plain.extend(z.decompress(block))
            pending=z.unused_data
            raw.extend(block[:len(block)-len(pending)])
            check(len(plain)<=128*1024*1024, 'Oversized frame')
            if z.eof:
                yield raw,plain
                break


def advance(source, ident, state, delta, limit):
    # Verify compressed history to detect replacement, but decode only the tail.
    pos=state['offset']
    need_header = pos==0
    digest=hashlib.sha256()
    with source.open('rb') as f:
        size=os.fstat(f.fileno()).st_size
        check(size>=pos,'Truncated history')
        while f.tell()<pos:
            chunk=f.read(min(1024*1024,pos-f.tell()))
            check(chunk,'Short history')
            digest.update(chunk)
        check(digest.hexdigest()==state['prefix'],'Replaced or rewritten history')
        page_chars=0
        capped=False
        for frame,plain in frames(f,size):
            check(plain.endswith(b'\n'),'Unsupported partial JSON frame')
            for line in plain.splitlines():
                row=json.loads(line)
                if need_header:
                    header(row,ident)
                    need_header=False
                else:
                    fold(state,row,delta)
            digest.update(frame)
            state.update(offset=state['offset']+len(frame),prefix=digest.hexdigest())
            page_chars+=len(plain)
            if len(delta)>=limit or page_chars>=8*1024*1024 or sum(len(x.get('text','')) for x in delta)>=32000:
                capped=True
                break
        check(state['offset']>0,'No complete session header yet')
        check(os.fstat(f.fileno()).st_size>=size,'Concurrent log truncation')
    return 'more' if capped and state['offset']<size else ('partial' if state['offset']<size else 'complete')

def progress(path, state):
    old=state['record']
    if not path.exists():
        state['record']=None
        return {'change':'removed' if old else 'missing'}
    data=blob(path,4*1024*1024)
    now={'bytes':len(data),'sha256':sha(data)}
    state['record']=now
    if old==now:
        return {'change':'unchanged'}
    append=old and len(data)>old['bytes'] and sha(data[:old['bytes']])==old['sha256']
    tail=data[old['bytes']:] if append else data
    return {'change':'appended' if append else ('replaced' if old else 'initial'),
            'text':clean(tail.decode('utf-8-sig')),'sha256':now['sha256']}


def preview(shared, task, limit=50):
    ident,source,path,record,phase=bind(shared,task)
    previous=obj(path) if path.exists() else None
    if previous is not None:
        check(previous['format']==23 and previous['identity']==ident,'Session binding changed')
        check(sha(encode(previous['cursor']))==previous['checksum'],'Damaged cursor')
        state=previous['cursor']
    else:
        state=initial()
    start=state.copy()
    delta=[]
    tail=advance(source,ident,state,delta,limit)
    progress_delta=progress(record,state)
    pending=sum(sum(q) for q in state['inbox'].values())
    flags=[]
    if tail!='complete':
        flags.append(tail)
    if state['open'] or state['jobs'] or state['tools'] or pending:
        flags.append('unfinished-or-pending')
    if state['outcome']!='completed':
        flags.append('no-successful-close')
    if phase not in ('ended','attached'):
        flags.append('dispatch-not-closed')
    if (local(path.parent.parent/'v2'/(task+'.running'))).exists():
        flags.append('worker-lock-present')
    if not state['record'] or not state['record']['bytes']:
        flags.append('no-task-record')
    later=state['userCount']>1
    if progress_delta['change'] in ('replaced','removed'):
        flags.append('record-review')
    if later:
        flags.append('desktop-followup-review')
    dirty=(start['offset']!=state['offset'] or start['record']!=state['record']
           or not previous or previous['phase']!=phase)
    revision=previous['revision'] if previous else 0
    signed=dict(format=23,identity=ident,cursor=state,phase=phase,revision=revision+1,
                checksum=sha(encode(state)))
    token=sha(encode(signed)) if dirty and tail!='partial' else None
    view=dict(task=task,session=ident['session'],previousBrief=previous['brief'] if previous else None,
              lastReviewed=previous['reviewedAt'] if previous else None,
              fromSeq=start['seq']+1 if state['seq']>start['seq'] else None,throughSeq=state['seq'],changed=dirty,tail=tail,
              dispatch=phase,lastEventTime=state['lastTime'],turn=state['turn'],step=state['step'],
              turnOpen=state['open'],lastOutcome=state['outcome'],pendingUserMessages=pending,
              activeToolCount=len(state['tools']),unsettledJobCount=len(state['jobs']),
              followupSeen=later,newFollowup=any(x['kind']=='user' and x['afterInitial'] for x in delta),
              reviewFlags=flags,events=delta,taskRecord=progress_delta,reviewToken=token)
    return view,path,signed


@contextmanager
def locked(path):
    lock=path.with_suffix('.lock')
    local(lock)
    with lock.open('x',encoding='utf8') as stream:
        stream.write(str(os.getpid()))
    try:
        yield
    finally:
        lock.unlink()


def acknowledge(shared, task, token, brief, limit=50):
    check(HASH.fullmatch(token) and 1<=len(brief.strip())<=3000,'Need review token and compact cumulative brief')
    ident,_,path,_,_=bind(shared,task)
    path.parent.mkdir(parents=True,exist_ok=True)
    local(path)
    with locked(path):
        view,checked,signed=preview(shared,task,limit)
        check(checked==path and signed['identity']==ident and token==view['reviewToken'],
              'Stale, incomplete or already reviewed. Read again before acknowledgement')
        signed.update(brief=clean(brief.strip()),reviewedAt=datetime.now(timezone.utc).isoformat())
        tmp=path.with_suffix('.'+uuid.uuid4().hex+'.tmp')
        with tmp.open('xb') as f:
            f.write(encode(signed))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
    return dict(reviewedThrough=view['throughSeq'],tail=view['tail'],session=view['session'],
                checkpoint=str(path),verifyAgain=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='action',required=True)
    sub.add_parser('tasks')
    for action in ('read','ack'):
        q=sub.add_parser(action)
        q.add_argument('--shared',required=True)
        q.add_argument('--task',required=True)
        q.add_argument('--limit',type=int,default=50)
        if action=='ack':
            q.add_argument('--token',required=True)
            q.add_argument('--brief',required=True)
    a=p.parse_args()
    if a.action=='tasks':
        return tasks()
    check(1<=a.limit<=500,'Limit must be 1 to 500 events')
    if a.action=='read':
        return preview(a.shared,a.task,a.limit)[0]
    return acknowledge(a.shared,a.task,a.token,a.brief,a.limit)


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf8')
    try:
        print(json.dumps(main(),ensure_ascii=False,indent=2))
    except Exception as error:
        # No raw log records or arbitrary exception text in diagnostics.
        reason=type(error).__name__
        if type(error) is ValueError and len(str(error))<125:
            reason=str(error)
        if isinstance(error,ImportError):
            reason='Python zstandard unavailable'
        print(json.dumps(dict(status='blocked',reason=reason),ensure_ascii=False))
        sys.exit(2)
