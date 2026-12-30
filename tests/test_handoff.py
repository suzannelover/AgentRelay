"""Offline tests for the local handoff reader. All stores are isolated."""
import json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import zstandard
import handoff as h


def write(path,value):
    path.write_bytes(h.encode(value)+b'\n')


def frame(*rows):
    return zstandard.ZstdCompressor(write_content_size=False).compress(
        b''.join(h.encode(x)+b'\n' for x in rows))


class Sync(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(tmp.cleanup)
        base=Path(tmp.name).resolve()
        self.c,self.w,self.s,self.rep,self.logs=[base/x for x in ('codex','工作区','shared','reports','logs')]
        self.run=self.c/'.agent-pair'/'pair'/'v2'
        self.rec=self.w/'agent-pair/tasks/cam.md'
        self.sid='session-12345678-1234-1234-1234-123456789abc'
        self.file=self.logs/'folder'/self.sid/'session.v4.jsonl.zstd'
        for p in [self.run,self.rec.parent,self.s,self.rep,self.file.parent]:
            p.mkdir(parents=True)
        self.addCleanup(os.chdir,Path.cwd())
        os.chdir(self.c)
        for mock in (patch.object(h,'REPORTS',self.rep),patch.object(h,'SESSIONS',self.logs)):
            mock.start()
            self.addCleanup(mock.stop)
        key='2'*64
        self.report=self.rep/(key+'.jsonl')
        self.pointer=self.run/'cam.desktop'
        self.pointer.write_text(key)
        write(self.s/'pair.json',dict(version=2,pair_id='pair',state='confirmed',peer_entry='fixture',
              initiator='codex',workspaces=dict(codex=str(self.c),dsh=str(self.w))))
        self.req=self.run/(key+'.jsonl')
        write(self.req,dict(event='desktop-request',key=key,kind='new',pair='pair',task='cam',
              cwd=str(self.w),shared=str(self.s),report=str(self.report)))
        self.rows=[dict(event=e,workspaceId='test',session=self.sid,cwd=str(self.w))
                   for e in ('created','submitted','ended')]
        self.report.write_bytes(b''.join(h.encode(r)+b'\n' for r in self.rows))
        self.header=dict(type='session',id=self.sid,cwd=str(self.w),version=4)
        self.file.write_bytes(frame(self.header))
        self.n=0
        self.add('turn/start',turn=1)
        self.user('交办')
        self.add('turn/end',turn=1,reason={'kind':'completed'})
        self.rec.write_bytes('阶段一\n'.encode())

    def event(self,t,**kw):
        row=dict(seq=self.n,type=t,time=1000+self.n,data=kw)
        self.n+=1
        return row

    def append(self,data):
        with self.file.open('ab') as f:
            f.write(data)

    def add(self,t,**kw):
        self.append(frame(self.event(t,**kw)))

    def user(self,text,kind='user'):
        self.add('user/message',source=dict(kind=kind),content=[dict(type='text',text=text)])

    def read(self,limit=50):
        return h.preview(self.s,'cam',limit)[0]

    def ack(self,view,limit=50):
        return h.acknowledge(self.s,'cam',view['reviewToken'],'已确认，按新要求继续',limit)

    def test_local_discovery_does_not_need_dsh(self):
        self.file.unlink()
        self.report.unlink()
        self.assertEqual(h.tasks(),[dict(pair='pair',task='cam',sharedHint=str(self.s))])
        os.chdir(self.s)
        self.assertEqual(h.tasks(),[])

    def test_repeat_read_no_skip_and_no_duplicates_after_ack(self):
        first=self.read()
        self.assertEqual(first,self.read())
        self.assertFalse((self.run.parent/'handoff-v23').exists())
        path=Path(self.ack(first)['checkpoint'])
        self.assertNotIn('交办',path.read_text(encoding='utf8'))
        again=self.read()
        self.assertFalse(again['changed'])
        self.assertEqual(again['events'],[])
        self.assertTrue(again['previousBrief'])
        self.assertRaises(ValueError,self.ack,first)
        self.user('修改方向')
        v=self.read()
        self.assertTrue(v['newFollowup'])
        self.assertEqual([e['text'] for e in v['events']],['修改方向'])

    def test_tool_and_steering_then_complete(self):
        self.ack(self.read())
        self.add('turn/start',turn=2)
        self.add('step/start',turn=2,step=1)
        self.add('tool/call',callId='1',arguments='private')
        self.add('job/registered',jobId='active')
        self.add('agent/inbox/spliced',target='next-step',start=0,inserted=[{'source':{'kind':'user'}}])
        v=self.read()
        self.assertTrue(v['turnOpen'])
        self.assertEqual((v['pendingUserMessages'],v['unsettledJobCount'],v['activeToolCount']),(1,1,1))
        self.ack(v)
        self.add('agent/inbox/spliced',target='next-step',start=0,removedCount=1,inserted=[])
        self.user('改为 B')
        self.add('tool/result',message=dict(toolCallId='1',isError=False))
        self.add('job/settled',jobId='active',status='completed')
        self.add('turn/end',turn=2,reason={'kind':'completed'})
        v=self.read()
        self.assertEqual((v['pendingUserMessages'],v['unsettledJobCount'],v['activeToolCount']),(0,0,0))
        self.assertEqual(v['reviewFlags'],['desktop-followup-review'])

    def test_record_independent_append_rewrite_and_removal(self):
        self.ack(self.read())
        with self.rec.open('ab') as f:
            f.write('增量'.encode())
        v=self.read()
        self.assertEqual(v['taskRecord']['text'],'增量')
        self.assertEqual(v['events'],[])
        self.ack(v)
        self.rec.write_bytes(b'reset')
        v=self.read()
        self.assertEqual(v['taskRecord']['change'],'replaced')
        self.ack(v)
        self.rec.unlink()
        self.assertEqual(self.read()['taskRecord']['change'],'removed')

    def test_rewrite_or_truncate_fails_closed(self):
        self.ack(self.read())
        old=self.file.read_bytes()
        self.file.write_bytes(b'X'+old[1:])
        self.assertRaises(ValueError,self.read)
        self.file.write_bytes(old[:-1])
        self.assertRaises(ValueError,self.read)

    def test_partial_trailer(self):
        self.ack(self.read())
        tail=frame(self.event('turn/start',turn=2))
        self.append(tail[:-3])
        v=self.read()
        self.assertEqual(v['tail'],'partial')
        self.assertIsNone(v['reviewToken'])
        self.append(tail[-3:])
        self.assertTrue(self.read()['turnOpen'])

    def test_no_unreviewed_ack(self):
        old=self.read()
        self.user('new')
        self.assertRaises(ValueError,self.ack,old)
        v=self.read()
        self.rec.write_text('late')
        self.assertRaises(ValueError,self.ack,v)
        v=self.read()
        self.assertEqual(len(v['events']),4)
        with self.subTest('exclusive writer'):
            path=h.preview(self.s,'cam')[1]
            path.parent.mkdir(exist_ok=True)
            with h.locked(path):
                self.assertRaises(FileExistsError,self.ack,v)

    def test_pagination_and_boundary(self):
        seen=[]
        while True:
            v=self.read(1)
            if not v['changed']:break
            seen.extend(e['seq'] for e in v['events'])
            self.ack(v,1)
        self.assertEqual(seen,[0,1,2])

    def test_no_system_messages_or_hidden_content(self):
        self.user('hidden','runtime-context')
        self.add('assistant/message',message=dict(content=[dict(type='reasoning',text='hidden'),
                      dict(type='tool-call',arguments='hidden'),dict(type='text',text='answer token=DUMMY_VALUE')]))
        data=json.dumps(self.read())
        self.assertIn('answer',data)
        self.assertNotIn('hidden',data)
        self.assertNotIn('DUMMY_VALUE',data)

    def test_cross_project_and_traversal(self):
        self.assertRaises(ValueError,h.preview,self.s,'../cam')
        os.chdir(self.w)
        self.assertRaises(ValueError,self.read)
        os.chdir(self.c)
        self.file.write_bytes(frame(dict(self.header,cwd=str(self.c))))
        self.assertRaises(ValueError,self.read)

    def test_bad_receipt_and_shadow_session(self):
        other=self.logs/'another'/self.sid/self.file.name
        other.parent.mkdir(parents=True)
        other.write_bytes(self.file.read_bytes())
        self.assertRaises(ValueError,self.read)
        other.unlink()
        write(self.report,dict(self.rows[0],cwd=str(self.c)))
        self.assertRaises(ValueError,self.read)

    def test_sequence_gap(self):
        self.n+=1
        self.user('gap')
        self.assertRaises(ValueError,self.read)

    def test_no_model_or_message_to_dsh(self):
        with patch('subprocess.Popen',side_effect=AssertionError('unexpected process')):
            old=self.file.read_bytes(),self.report.read_bytes(),self.rec.read_bytes()
            self.ack(self.read())
            self.assertEqual(old,(self.file.read_bytes(),self.report.read_bytes(),self.rec.read_bytes()))

if __name__=='__main__':
    unittest.main()
