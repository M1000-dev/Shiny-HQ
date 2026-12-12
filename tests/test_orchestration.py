import json,tempfile,unittest
from pathlib import Path
from src.registry import Registry
from src.providers.mock import MockProvider
from src.orchestration.engine import Engine
from orchestrator_cli import REQUEST,PLAN,EVIDENCE,FIXTURES,factory

class OrchestrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'jobs.sqlite3'; self.r=Registry(); self.e=Engine(self.path,self.r,factory)
    def create(self): return self.e.create(REQUEST,PLAN,web='forbidden',max_words=200,evidence=EVIDENCE)
    def test_pause_resume(self):
        j=self.create(); s=self.e.run(j,pause_after=1); self.assertEqual(s['status'],'paused')
        self.assertEqual([t['status'] for t in s['tasks']],['done','pending','pending'])
        called=[]
        def tracked(a,i,n): called.append(i); return factory(a,i,n)
        s=Engine(self.path,self.r,tracked).run(j); self.assertEqual(called,[2,3]); self.assertEqual(s['status'],'needs_real_validation'); self.assertEqual(len(s['attempts']),3)
    def test_dependency_payload(self):
        seen={}
        class Capture(MockProvider):
            def generate(self,profile,system,prompt,schema):
                seen[profile['department']]=json.loads(prompt)
                return super().generate(profile,system,prompt,schema)
        self.e.provider_factory=lambda a,i,n:Capture([FIXTURES[i]])
        self.e.run(self.create()); p=seen['quality']; self.assertEqual([x['step'] for x in json.loads(p['previous'])],[1,2]); self.assertEqual(p['contract'],{'max_words':200,'web_policy':'forbidden','tools_available':[]}); self.assertEqual(p['evidence'],EVIDENCE)
    def test_retry_failed(self):
        j=self.create(); self.e.provider_factory=lambda a,i,n:MockProvider([{}] if i==2 else [FIXTURES[i]])
        self.assertEqual(self.e.run(j)['status'],'failed')
        self.e.provider_factory=factory
        with self.assertRaises(ValueError): self.e.run(j)
        s=self.e.run(j,retry_failed=True); self.assertEqual([(a['step'],a['status']) for a in s['attempts']],[(1,'done'),(2,'failed'),(2,'done'),(3,'done')])
    def test_recover_interrupted(self):
        j=self.create()
        def crash(a,i,n):
            if i==2: raise KeyboardInterrupt
            return factory(a,i,n)
        self.e.provider_factory=crash
        with self.assertRaises(KeyboardInterrupt): self.e.run(j)
        other=Engine(self.path,self.r,factory)
        with self.assertRaises(ValueError): other.run(j)
        other.recover(j); s=other.run(j); self.assertEqual(s['status'],'needs_real_validation'); self.assertEqual([(a['step'],a['status']) for a in s['attempts']],[(1,'done'),(2,'interrupted'),(2,'done'),(3,'done')])
    def test_review_blocks(self):
        self.e.provider_factory=lambda a,i,n: MockProvider([{'findings':[{'type':'unverified','detail':'Falta comprobación','evidence_ids':[]}]}] if i==3 else [FIXTURES[i]])
        s=self.e.run(self.create()); self.assertEqual(s['status'],'needs_review'); self.assertEqual(s['events'][-1]['event'],'job.review_required')
    def test_permissions_and_cycles(self):
        with self.assertRaises(ValueError): self.e.create(REQUEST,PLAN,web='allowed',max_words=200)
        p={**PLAN,'steps':[{'area':'research','depends_on':[2]},{'area':'education','depends_on':[1]}]}
        with self.assertRaises(ValueError): self.e.create(REQUEST,p,web='forbidden',max_words=200)
        self.assertEqual(self.e.list(),[])
    def test_no_real_provider(self):
        class FakeReal(MockProvider): simulated=False
        self.e.provider_factory=lambda a,i,n: FakeReal([FIXTURES[i]])
        s=self.e.run(self.create()); self.assertEqual(s['status'],'failed'); self.assertIn('Proveedor incompatible con modo mock',s['attempts'][0]['error'])
    def test_clarify_and_direct(self):
        p={'mode':'clarify','steps':[],'max_words':0,'web_policy':'unspecified'}
        j=self.e.create('Falta contexto',p); self.assertEqual(self.e.status(j)['status'],'needs_clarification')
        with self.assertRaises(ValueError): self.e.run(j)
        j=self.e.create('Hola',{**p,'mode':'direct'}); self.assertEqual(self.e.status(j)['tasks'][0]['agent'],'core.assistant')
        self.e.provider_factory=lambda a,i,n:MockProvider([{'deliverable':'Hola','evidence_ids':[],'limitations':[]}])
        self.assertEqual(self.e.run(j)['status'],'needs_real_validation')
    def test_prompt_changed(self):
        j=self.create(); old=self.r.prompt; self.r.prompt=lambda a: old(a)+' cambio'
        s=self.e.run(j); self.assertEqual(s['status'],'failed'); self.assertIn('cambió',s['attempts'][0]['error'])
    def test_terminal_no_repeat(self):
        j=self.create(); self.e.run(j)
        with self.assertRaises(ValueError): self.e.run(j)
        self.assertEqual(len(self.e.status(j)['attempts']),3)
