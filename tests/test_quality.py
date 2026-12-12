import json,tempfile,unittest
from pathlib import Path
from src.registry import Registry
from src.providers.mock import MockProvider
from src.quality.engine import QualityEngine
from quality_cli import REQUEST,EVIDENCE,FINDING,factory,delivery

class QualityTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.path=Path(t.name)/'qc.sqlite3'; self.r=Registry(); self.e=QualityEngine(self.path,self.r,factory)
    def create(self,**kw): return self.e.create(REQUEST,'education.tutor',max_words=200,web='forbidden',evidence=EVIDENCE,**kw)
    def test_correction(self):
        s=self.e.run(self.create()); self.assertEqual(s['status'],'needs_real_validation'); self.assertEqual(len(s['versions']),2); self.assertEqual(s['findings'][0]['status'],'not_reported'); self.assertIn('páginas',s['versions'][1]['delivery']['deliverable'])
    def test_limit(self):
        s=self.e.run(self.create(max_corrections=0)); self.assertEqual(s['status'],'correction_limit'); self.assertEqual(len(s['versions']),1)
    def test_resume(self):
        j=self.create(); self.assertEqual(self.e.run(j,max_steps=2)['status'],'draft'); seen=[]
        def track(a,p,v): seen.append((p,v)); return factory(a,p,v)
        s=QualityEngine(self.path,self.r,track).run(j); self.assertEqual(seen,[('draft',2),('review',2)]); self.assertEqual(s['status'],'needs_real_validation')
    def test_factual_blocks(self):
        self.e.factory=lambda a,p,v: MockProvider([{'findings':[{'type':'factual','detail':'Posible error','evidence_ids':['DEMO-01']}]}]) if p=='review' else factory(a,p,v)
        s=self.e.run(self.create()); self.assertEqual(s['status'],'needs_review'); self.assertEqual(len(s['versions']),1)
    def test_unverified_blocks(self):
        self.e.factory=lambda a,p,v: MockProvider([{'findings':[{'type':'unverified','detail':'No comprobado','evidence_ids':[]}]}]) if p=='review' else factory(a,p,v)
        self.assertEqual(self.e.run(self.create())['status'],'needs_review')
    def test_no_evidence_factual(self):
        self.e.factory=lambda a,p,v: MockProvider([{'findings':[{'type':'factual','detail':'Error','evidence_ids':[]}]}]) if p=='review' else factory(a,p,v)
        self.assertEqual(self.e.run(self.create())['status'],'failed')
    def test_regression(self):
        other={'type':'requirement','detail':'Otro requisito','evidence_ids':[]}
        def f(a,p,v): return MockProvider([{'findings':[FINDING] if v in (1,3) else [other]}]) if p=='review' else factory(a,p,v)
        self.e.factory=f; s=self.e.run(self.create(max_corrections=2)); self.assertEqual(s['status'],'correction_limit'); self.assertEqual(len(s['versions']),3); self.assertEqual(sum(x['regressions'] for x in s['findings']),1)
    def test_word_limit(self):
        self.e.factory=lambda a,p,v: MockProvider([delivery('palabra '*201)])
        self.assertEqual(self.e.run(self.create())['status'],'failed')
    def test_no_real(self):
        class Real(MockProvider): simulated=False
        self.e.factory=lambda a,p,v: Real([])
        self.assertEqual(self.e.run(self.create())['status'],'failed')
    def test_history_and_permissions(self):
        seen=[]
        class Capture(MockProvider):
            def generate(self,profile,system,prompt,schema):
                seen.append(json.loads(prompt)); return super().generate(profile,system,prompt,schema)
        self.e.factory=lambda a,p,v:Capture([next(factory(a,p,v).responses)])
        self.e.run(self.create()); self.assertTrue(all(x['contract']=={'max_words':200,'web_policy':'forbidden','tools_available':[]} for x in seen)); h=json.loads(seen[2]['previous']); self.assertEqual(len(h['versions']),1); self.assertEqual(h['findings_history'][0]['finding'],FINDING)
    def test_terminal_idempotent(self):
        j=self.create(); a=self.e.run(j); b=self.e.run(j); self.assertEqual(a,b)
    def test_initial(self):
        j=self.create(initial=delivery('TCP.')); s=self.e.run(j,max_steps=1); self.assertEqual(s['versions'][0]['delivery']['deliverable'],'TCP.'); self.assertEqual(s['status'],'draft')
