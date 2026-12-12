"""Regression for review contract mistakes and misleading evidence messages."""
import copy
import json
import unittest
import test_pilot09 as p9
from src.agents.specialist import validate_review, preserve_unverified_findings
from src.desktop.state import friendly_error


class ReviewContractTests(unittest.TestCase):
    def setUp(self):
        self.h = p9.WorkflowTests('test_direct_minimal_reviewed_and_idempotent')
        self.h.setUp()
        self.addCleanup(self.h.doCleanups)
        self.raw = {'findings': [{'type': 'factual', 'detail': 'Las matrices no tienen las mismas dimensiones.', 'evidence_ids': []}]}

    def test_raw_finding_preserved_and_blocks_instead_of_failure(self):
        h = self.h
        h.current_plan = p9.plan(['education'])
        h.response = lambda a, *_: copy.deepcopy(self.raw if a == 'quality.reviewer' else p9.DELIVERY)
        state = h.workflow.run(h.create('¿Cómo puedo sumar las matrices del ejemplo anterior?', conversation=[{'job':'a'*32,'request':'Matrices','answer':'A es 2x3 y B es 3x2.'}]))
        self.assertEqual(state['status'], 'needs_review', state['error'])
        self.assertIsNone(state['final'])
        q = state['tasks'][0]['quality']
        self.assertEqual(q['versions'][0]['review']['findings'][0]['type'], 'unverified')
        self.assertEqual(q['versions'][0]['review']['findings'][0]['detail'], self.raw['findings'][0]['detail'])
        self.assertEqual(next(e for e in q['events'] if e['event']=='response.received')['payload']['response'], self.raw)
        self.assertEqual(h.retrievals, [])

    def test_strict_validator_and_unknown_ids_remain_protected(self):
        with self.assertRaises(ValueError): validate_review(self.raw,{})
        bad = {'findings':[{'type':'factual','detail':'Hallazgo','evidence_ids':['E99']}]}
        with self.assertRaises(ValueError): validate_review(preserve_unverified_findings(bad),{})
        self.assertEqual(validate_review(preserve_unverified_findings(self.raw),{})['findings'][0]['type'], 'unverified')
        self.assertEqual(self.raw['findings'][0]['type'], 'factual')

    def test_repair_does_not_accept_malformed_structure(self):
        with self.assertRaises(ValueError): validate_review(preserve_unverified_findings({'findings': self.raw['findings'], 'approved': True}),{})

    def test_ui_distinguishes_review_contract_and_retrieval(self):
        self.assertIn('clasificó incorrectamente',friendly_error('ValueError: Hallazgo factual sin evidencia: usar unverified'))
        self.assertIn('No hay evidencia pertinente',friendly_error('NoRelevantEvidence: Sin evidencia documental pertinente recuperada'))
        self.assertIn('identificadores',friendly_error('ValueError: IDs de evidencia inválidos o no suministrados'))
        self.assertIn('no utilizó las referencias',friendly_error('Entrega sin referencias documentales requeridas'))

    def test_planner_and_reviewer_prompts_delegate_and_use_internal_material(self):
        h=self.h; h.current_plan=p9.plan(['education']); seen=[]
        original=h.workflow.factory
        def factory(agent,phase,version):
            provider=original(agent,phase,version)
            generate=provider.generate
            def capture(profile,system,prompt,schema):
                seen.append((agent,system,json.loads(prompt)))
                return generate(profile,system,prompt,schema)
            provider.generate=capture
            return provider
        h.workflow.factory=factory
        h.workflow.engine.factory=factory
        h.workflow.quality.factory=factory
        state=h.workflow.run(h.create('¿Cómo sumo matrices?'))
        self.assertEqual(state['status'],'reviewed_no_blockers',state['error'])
        planner=next(s for a,s,_ in seen if a=='core.planner')
        self.assertIn('Reserva direct para saludos',planner)
        self.assertIn('Core dirige y consolida',planner)
        reviewer=next(s for a,s,_ in seen if a=='quality.reviewer')
        self.assertIn('No exijas documentos externos para comprobar una operación',reviewer)
