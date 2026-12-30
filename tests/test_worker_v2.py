"""Offline checks. No DSH process, account or actual project files."""
import json, os, sys, tempfile, unittest
from pathlib import Path
from argparse import Namespace
from unittest.mock import patch
import worker_v2 as w

SID='session-12345678-1234-1234-1234-123456789abc'


class Protocol(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name).resolve()
        self.c, self.d, self.s = [root/x for x in ('codex','worker','shared')]
        for p in (self.c, self.d, self.s):
            p.mkdir()
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.d)
        self.cfg = dict(version=2, initiator='codex', state='confirmed', pair_id='test',
                        peer_entry='test', workspaces={'codex':str(self.c),'dsh':str(self.d)})
        self.save()
        auth = self.c/'approval'
        auth.write_text('offline test trial '+SID)
        prompt = self.c/'prompt'
        prompt.write_text('test agent-pair/tasks/trial.md '+w.digest(auth))
        self.a = Namespace(shared=self.s, pair_id='test', task='trial', authorization=auth,
                           prompt=prompt, sha256=w.digest(auth), resume=None,version='test')
        env = patch.dict(os.environ, {'DSH_HOME':str(Path.home()/'.dsh')})
        env.start()
        self.addCleanup(env.stop)

    def save(self):
        (self.s/'pair.json').write_text(json.dumps(self.cfg))

    def test_pair(self):
        self.assertFalse(w.prepare(self.a)[2])
        self.cfg['state']='pending'
        self.save()
        self.assertRaises(ValueError,w.prepare,self.a)

    def test_overlap(self):
        self.cfg['workspaces']['dsh']=str(self.c)
        self.save()
        self.assertRaises(ValueError,w.prepare,self.a)

    def test_wrong_cwd(self):
        os.chdir(self.c)
        self.assertRaises(ValueError,w.prepare,self.a)

    def test_changed_receipt(self):
        self.a.authorization.write_text('changed')
        self.assertRaises(ValueError,w.prepare,self.a)

    def test_misplaced_prompt(self):
        self.a.prompt=self.d/'prompt'
        self.a.prompt.write_text('test agent-pair/tasks/trial.md '+self.a.sha256)
        self.assertRaises(ValueError,w.prepare,self.a)

    def test_resume(self):
        root,_,_,record=w.prepare(self.a)
        root.mkdir(parents=True)
        record.parent.mkdir(parents=True)
        record.write_text('saved')
        self.assertRaises(ValueError,w.prepare,self.a)
        self.a.resume=root/'previous.jsonl'
        old=dict(event='start',task='trial',pair='test',cwd=str(self.d))
        end=dict(event='exit',session=SID)
        def save():
            self.a.resume.write_text(json.dumps(old)+'\n'+json.dumps(end))
        save()
        self.assertEqual(w.prepare(self.a)[2],SID)
        old['task']='foreign'
        save()
        self.assertRaises(ValueError,w.prepare,self.a)
        old['task']='trial'
        end['event']='session'
        save()
        self.assertRaises(ValueError,w.prepare,self.a)

    def test_stream_and_redaction(self):
        events=[]
        def emit(kind,**kw):
            events.append((kind,kw))
        rows=list(map(json.dumps,[dict(type='session',sessionId=SID,cwd=str(self.d)),
                                  dict(type='thinking',text='hidden'),
                                  dict(type='final',sessionId=SID,reason={'kind':'completed'},text='hidden')]))
        self.assertEqual(w.monitor(rows,SID,emit),(SID,True))
        self.assertNotIn('hidden',str(events))
        self.assertFalse(w.monitor(rows,'other',emit)[1])
        self.assertFalse(w.monitor(rows[:-1],SID,emit)[1])
        self.assertFalse(w.monitor(rows+['non-json'],SID,emit)[1])

    @patch.object(w.subprocess,'Popen',side_effect=AssertionError('unexpected execution'))
    @patch.object(w,'desktop',return_value={'version':'test','cli':'fake.cmd'})
    def test_replay(self,desktop,process):
        root=w.prepare(self.a)[0]
        root.mkdir(parents=True)
        (root/(self.a.sha256+'.jsonl')).write_text('used')
        self.assertRaises(FileExistsError,w.run,self.a)
        process.assert_not_called()

    def test_session_argument(self):
        self.assertRaises(ValueError,w.command,dict(cli='mock'),'bad & command')
        cmd,env=w.command(dict(cli='mock'),SID)
        self.assertIn('--session-id '+SID,cmd)
        self.assertIn('--permission-mode workspace-write',cmd)
        self.assertEqual(env['DSH_PERMISSION_MODE'],'workspace-write')
        self.assertNotIn('approval',env['AP_PATCH'])


if __name__=='__main__':
    unittest.main(verbosity=2)
