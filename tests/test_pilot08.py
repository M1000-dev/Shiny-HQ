"""Offline test doubles, not real Ollama benchmarks."""
import tempfile
import unittest
from pathlib import Path
from src.orchestration.engine import Engine
from src.quality.engine import QualityEngine

E={'E1':'RFC 793, Figure 6'}
P={'mode':'specialized','steps':[{'area':'research','depends_on':[]}],'max_words':120,'web_policy':'forbidden'}
D={'deliverable':'Figura 6.','evidence_ids':['E1'],'limitations':[]}
OK={'findings':[]}
REQ={'findings':[{'type':'requirement','detail':'Falta explicación','evidence_ids':[]}]}
FACT={'findings':[{'type':'factual','detail':'Contradicción','evidence_ids':['E1']}]}
class RegistryStub:
    departments={'research':{},'quality':{}}
    def profile(self,a): return {'name':'test-model'}
    def prompt(self,a): return 'test prompt'
class ProviderDouble:
    simulated=False
    def __init__(self,value): self.value=value
    def generate(self,*args):
        if isinstance(self.value,Exception): raise self.value
        return self.value
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.r=RegistryStub()
        self.ep=self.root/'e.db'; self.qp=self.root/'q.db'
    def engine(self,v=D,mode='real'):
        return Engine(self.ep,self.r,lambda *_:ProviderDouble(v),mode=mode)
    def quality(self,f): return QualityEngine(self.qp,self.r,f,mode='real')
    def job(self,e): return e.create('Pregunta',P,max_words=120,web='forbidden',evidence=E)
    def qjob(self,q,**kwargs): return q.create('Pregunta','research.researcher',max_words=120,web='forbidden',evidence=E,initial=D,**kwargs)
    def test_execution_and_mode_guard(self):
        e=self.engine(); j=self.job(e); s=e.run(j)
        self.assertEqual(s['status'],'executed');self.assertEqual(s['mode'],'real');self.assertEqual(s['tasks'][0]['result'],D)
        with self.assertRaises(ValueError): self.engine(mode='mock')
    def test_mock_default_rejects_real(self):
        e=Engine(self.ep,self.r,lambda *_:ProviderDouble(D)); self.assertEqual(e.run(self.job(e))['status'],'failed')
    def test_real_requires_evidence(self):
        e=self.engine({**D,'evidence_ids':[]});self.assertEqual(e.run(self.job(e))['status'],'failed')
    def test_persistent_quality(self):
        q=self.quality(lambda *_:ProviderDouble(OK));j=self.qjob(q,job_id='same-job');s=q.run(j)
        self.assertEqual(s['status'],'reviewed_no_blockers');self.assertEqual(s['versions'][0]['delivery'],D)
        self.assertEqual(self.quality(lambda *_:ProviderDouble(OK)).status(j),s)
    def test_correction_and_resume(self):
        def factory(a,p,v): return ProviderDouble(REQ if p=='review' and v==1 else OK if p=='review' else D)
        q=self.quality(factory);j=self.qjob(q)
        self.assertEqual(q.run(j,max_steps=1)['status'],'draft')
        s=self.quality(factory).run(j);self.assertEqual(s['status'],'reviewed_no_blockers');self.assertEqual(len(s['versions']),2)
    def test_factual_blocks(self):
        q=self.quality(lambda *_:ProviderDouble(FACT));self.assertEqual(q.run(self.qjob(q))['status'],'needs_review')
    def test_limit(self):
        q=self.quality(lambda *_:ProviderDouble(REQ));self.assertEqual(q.run(self.qjob(q,max_corrections=0))['status'],'correction_limit')
    def test_no_lock_during_inference(self):
        def factory(*_):
            # Separate connection must be able to acquire transaction while provider is invoked.
            with q.tx() as c: c.execute('SELECT 1')
            return ProviderDouble(OK)
        q=self.quality(factory);self.assertEqual(q.run(self.qjob(q))['status'],'reviewed_no_blockers')
    def test_retry_failure(self):
        q=self.quality(lambda *_:ProviderDouble(ValueError('truncada')));j=self.qjob(q)
        self.assertEqual(q.run(j)['status'],'failed');q.retry_failed(j)
        q.factory=lambda *_:ProviderDouble(OK);self.assertEqual(q.run(j)['status'],'reviewed_no_blockers')
    def test_recover_interrupted(self):
        class Stop(ProviderDouble):
            def generate(self,*args): raise KeyboardInterrupt()
        q=self.quality(lambda *_:Stop(OK));j=self.qjob(q)
        with self.assertRaises(KeyboardInterrupt): q.run(j)
        self.assertEqual(q.status(j)['status'],'running');q.recover(j)
        q.factory=lambda *_:ProviderDouble(OK);self.assertEqual(q.run(j)['status'],'reviewed_no_blockers')
    def test_real_rejects_mock(self):
        class Mock(ProviderDouble): simulated=True
        q=self.quality(lambda *_:Mock(OK));self.assertEqual(q.run(self.qjob(q))['status'],'failed')
if __name__=='__main__': unittest.main()
