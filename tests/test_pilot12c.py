"""Scope regressions: dependencies are review material, not invented source IDs."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
import test_pilot09 as p9
from src.desktop.service import DesktopService
from src.registry import Registry, ROOT
from importlib.util import find_spec


class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.calls=[]
        self.plan=p9.plan(['development','security'], documents=True)
        self.plan['steps'][0]['objective']='Desarrolla una función Python.'
        self.plan['steps'][1]['objective']='Analiza el código recibido de Development.'
        self.no_final_refs=False; self.no_security_refs=True; self.block_review=False
        def factory(agent,phase,version):
            def generate(profile,system,prompt,schema):
                payload=json.loads(prompt); self.calls.append((agent,system,payload))
                if agent=='core.planner':
                    return {**copy.deepcopy(self.plan),'web_policy':payload['contract']['web_policy'],'max_words':payload['contract']['max_words']}
                if agent=='quality.reviewer':
                    if self.block_review and 'Analiza el código' in json.loads(payload['task'])['objective']:
                        return {'findings':[{'type':'unverified','detail':'Afirmación externa no respaldada','evidence_ids':[]}]}
                    return p9.OK
                ids=list(payload['evidence'])
                if (agent=='security.auditor' and self.no_security_refs) or (agent=='core.coordinator' and self.no_final_refs): ids=[]
                return {'deliverable':'Entrega de prueba '+agent, 'evidence_ids':ids,'limitations':[]}
            return p9.Double(generate)
        self.s=DesktopService(self.root,registry=Registry(ROOT),factory=factory)
        self.retrieve=self.s.workflow.retrieve
        self.s.workflow.retrieve=lambda *_:{'E1':'Documentación de Python pertinente para el desarrollo.'}

    def test_optional_library_does_not_force_security_citations(self):
        state=self.s.run(self.s.create('Desarrolla una función y revisa su seguridad'))
        self.assertEqual(state['status'],'reviewed_no_blockers',state['error'])
        security=state['tasks'][1]; self.assertEqual(security['quality']['versions'][0]['delivery']['evidence_ids'],[])
        self.assertIs(security['quality']['contract']['require_refs'],False)
        self.assertEqual(state['final']['evidence_ids'],['E1'])
        call=next(p for a,_,p in self.calls if a=='security.auditor')
        self.assertEqual(json.loads(call['task'])['dependencies'][0]['delivery']['deliverable'],'Entrega de prueba development.programmer')
        self.assertIn('sin exigir fuentes documentales',json.loads(call['task'])['evidence_scope_instruction'])

    def test_explicit_local_requirement_still_blocks_missing_reference(self):
        state=self.s.run(self.s.create('Revisa el código usando la biblioteca',documents='required'))
        self.assertEqual(state['status'],'needs_review'); self.assertIsNone(state['final'])

    def test_final_must_still_cite_documentary_source(self):
        self.no_final_refs=True
        state=self.s.run(self.s.create('Desarrolla y revisa una función'))
        self.assertEqual(state['status'],'needs_review'); self.assertIsNone(state['final'])

    def test_actual_unverified_finding_remains_blocking(self):
        self.block_review=True
        state=self.s.run(self.s.create('Desarrolla y revisa una función'))
        self.assertEqual(state['status'],'needs_review'); self.assertIsNone(state['final'])

    def test_optional_missing_library_only_falls_back_when_allowed(self):
        self.s.workflow.retrieve=self.retrieve
        self.assertFalse(self.s.knowledge.exists())
        state=self.s.run(self.s.create('Desarrolla y revisa una función'))
        self.assertEqual(state['status'],'reviewed_no_blockers',state['error']); self.assertEqual(state['evidence'],{})
        self.assertFalse(self.s.knowledge.exists())
        state=self.s.run(self.s.create('Usa mi biblioteca para revisar el código',documents='required'))
        self.assertEqual(state['status'],'needs_evidence'); self.assertIsNone(state['final'])
        self.assertFalse(self.s.knowledge.exists())

    @unittest.skipUnless(find_spec('reportlab') and find_spec('pypdf'), 'Instala requirements-tools.txt')
    def test_pdf_prompt_and_export_gate_are_not_contradictory(self):
        self.plan=p9.plan(['education','creative'])
        job=self.s.create('Explica matrices en PDF'); state=self.s.run(job)
        self.assertEqual(state['status'],'reviewed_no_blockers',state['error'])
        planner=next(s for a,s,_ in self.calls if a=='core.planner')
        self.assertIn('PDF: disponible después de revisión',planner)
        self.assertNotIn('no puedes crear archivos PDF',planner)
        intermediate=next(p for a,_,p in self.calls if a=='education.tutor')
        self.assertNotIn('export_instruction',json.loads(intermediate['task']))
        final=next(p for a,_,p in self.calls if a=='core.coordinator')
        self.assertIn('no exige que el archivo físico exista',json.loads(final['task'])['export_instruction'])
        reviewer=next(s for a,s,p in self.calls if a=='quality.reviewer' and 'export_instruction' in json.loads(p['task']))
        self.assertIn('no que el archivo exista ya',reviewer)
        from pypdf import PdfReader
        artifact=self.s.state(job)['artifacts'][0]
        self.assertTrue(Path(artifact['path']).is_file())
        self.assertIn('Entrega de prueba',PdfReader(artifact['path']).pages[0].extract_text())
