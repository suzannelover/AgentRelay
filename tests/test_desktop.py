"""Isolated Agent Pair desktop checks. No desktop process or model invocation."""
import os, tempfile, unittest, json
from unittest.mock import patch
from argparse import Namespace
from pathlib import Path
import desktop as d
import worker_v2 as v


class Desktop(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name).resolve()
        c,w,s,h=[root/n for n in ('codex','worker','shared','fake-home')]
        for p in (c,w,s,h,h/'reports',h/'inbox'):
            p.mkdir()
        self.addCleanup(os.chdir,Path.cwd())
        os.chdir(w)
        for mock in (patch.object(d,'HOME',h),patch.object(v,'desktop',return_value={'version':'test'})):
            mock.start()
            self.addCleanup(mock.stop)
        (h/'ready.json').write_text(json.dumps(dict(version=22,catalog=True,boot='test',provider='deepseek-account',model='deepseek-flash')))
        (s/'pair.json').write_text(json.dumps(dict(version=2,initiator='codex',state='confirmed',pair_id='pair-1',
            peer_entry='fixture',workspaces={'codex':str(c),'dsh':str(w)})))
        proof=c/'approval.txt'
        proof.write_text('pair-1 test-1 offline test only')
        prompt=c/'prompt.txt'
        prompt.write_text('pair-1 test-1 '+v.digest(proof)+' agent-pair/tasks/test-1.md')
        self.a=Namespace(shared=s,pair_id='pair-1',task='test-1',authorization=proof,approved=True,sha256=v.digest(proof),
                         action='new',version='test',title=None,prompt=prompt,wait=0,create_project=False)
        self.box=h
        self.root=c/'.agent-pair/pair-1/v2'

    def test_once_and_handoff(self):
        with patch('builtins.print'):
            self.assertEqual(d.publish(self.a),3)
        self.assertEqual(len(list((self.box/'inbox').glob('*.json'))),1)
        self.assertRaises(ValueError,d.publish,self.a)
        self.assertRaises(ValueError,v.prepare,self.a)

    def test_live_writer(self):
        self.root.mkdir(parents=True)
        (self.root/'test-1.running').touch()
        self.assertRaises(ValueError,d.publish,self.a)
        self.assertFalse(list((self.box/'inbox').iterdir()))

    def test_foreign(self):
        self.a.pair_id='wrong'
        self.assertRaises(ValueError,d.publish,self.a)

    def test_attach_without_evidence(self):
        self.a.action='attach'
        self.a.previous=self.a.prompt
        self.assertRaises(ValueError,d.publish,self.a)

    def test_read_receipts(self):
        _,report=d.paths(self.a.sha256)
        with patch('builtins.print'):
            for kind,rc in [('created',3),('submitted',3),('blocked',1),('attached',0),('ended',0)]:
                report.write_text(json.dumps(dict(event=kind,turns=1,reason='completed'))+'\n')
                self.assertEqual(d.follow(self.a.sha256,0),rc)
        self.assertFalse(list((self.box/'inbox').iterdir()))

    def test_invalid_key(self):
        self.assertRaises(ValueError,d.paths,'../other')

if __name__=='__main__':
    unittest.main()
