"""Regression tests with offline doubles; no model-generated code is executed."""
import copy
import json
import unittest
import test_pilot09 as p9
from src.agents.core.contracts import validate_dynamic_plan
from src.policies.requirements import explicit_contract, forbids_documents

REQUEST = ('Diseña una función en Python para números perfectos. Security debe analizar el código. '
           'Education debe explicarlo. Consolida las tres entregas. No ejecutes el código ni consultes documentos o internet.')


def multi_plan():
    result = p9.plan(['development', 'security', 'education'])
    result['web_policy'] = 'forbidden'
    result['requirements'] = ['Consolida las tres entregas.']
    result['steps'][0]['objective'] = 'Implementar la función Python para números perfectos.'
    result['steps'][1]['objective'] = 'Analizar el código producido por Development.'
    result['steps'][2]['objective'] = 'Explicar el código y sus riesgos para un principiante.'
    result['steps'][2]['depends_on'] = [1, 2]
    return result


class StabilizationTests(unittest.TestCase):
    def setUp(self):
        self.h = p9.WorkflowTests('test_direct_minimal_reviewed_and_idempotent')
        self.h.setUp()
        self.addCleanup(self.h.doCleanups)

    def test_scope_isolated_and_final_receives_all_requirements(self):
        h = self.h
        h.current_plan = multi_plan()
        h.response = lambda a, *_: p9.OK if a == 'quality.reviewer' else {**p9.DELIVERY, 'deliverable': a}
        state = h.workflow.run(h.create(REQUEST))
        self.assertEqual(state['status'], 'reviewed_no_blockers')
        self.assertEqual(state['options']['documents'], 'off')
        self.assertEqual(state['options']['web_policy'], 'forbidden')
        self.assertEqual(len(state['tasks']), 4)
        dev = next(c for c in h.calls if c[0] == 'development.programmer')
        dev_review = next(c for c in h.calls if c[0] == 'quality.reviewer')
        for c in (dev, dev_review):
            payload = json.loads(c[3]['task'])
            self.assertNotIn('original_request', payload)
            self.assertNotIn('Consolida las tres', c[3]['task'])
            self.assertFalse(payload['constraints']['execute_code'])
        self.assertNotIn('Consolida las tres', dev_review[3]['previous'])
        self.assertIn('Implementar la función Python', dev_review[3]['previous'])
        sec = next(c for c in h.calls if c[0] == 'security.auditor')
        self.assertEqual(json.loads(sec[3]['task'])['dependencies'][0]['delivery']['deliverable'], 'development.programmer')
        final = next(c for c in h.calls if c[0] == 'core.coordinator')
        self.assertEqual(json.loads(final[3]['task'])['original_request'], REQUEST)
        self.assertEqual(len(json.loads(final[3]['task'])['dependencies']), 3)

    def test_global_finding_not_automatically_corrected_in_local_step(self):
        h = self.h
        h.current_plan = multi_plan()
        h.response = lambda a, *_: ({'findings': [{'type': 'requirement', 'detail': 'Requisito: «Consolida las tres entregas.» Falta consolidación.', 'evidence_ids': []}]}
                                    if a == 'quality.reviewer' else p9.DELIVERY)
        state = h.workflow.run(h.create(REQUEST))
        self.assertEqual(state['status'], 'needs_review')
        self.assertEqual(len(state['tasks'][0]['quality']['versions']), 1)
        self.assertEqual(state['tasks'][0]['quality']['findings'][0]['finding']['type'], 'unverified')

    def test_missing_security_dependency_rejected(self):
        p = multi_plan(); p['steps'][1]['depends_on'] = []
        with self.assertRaisesRegex(ValueError, 'Dependencia semántica'):
            validate_dynamic_plan(p, self.h.registry.departments, REQUEST, web='forbidden', max_words=0)
        self.assertEqual(validate_dynamic_plan(multi_plan(), self.h.registry.departments, REQUEST, web='forbidden', max_words=0), multi_plan())

    def test_semantic_plan_repair_is_bounded(self):
        h = self.h
        bad = multi_plan(); bad['steps'][1]['depends_on'] = []
        h.current_plan = bad
        original = h.workflow.factory
        def factory(agent, phase, version):
            if agent == 'core.planner':
                def generate(*args):
                    payload = json.loads(args[2])
                    return copy.deepcopy(multi_plan() if 'previous_rejection' in payload else bad)
                return p9.Double(generate)
            return original(agent, phase, version)
        h.workflow.factory = factory
        state = h.workflow.run(h.create(REQUEST))
        self.assertEqual(state['status'], 'reviewed_no_blockers')
        self.assertEqual(sum(e['event'] == 'plan.proposed' for e in state['events']), 2)
        self.assertEqual(sum(e['event'] == 'plan.rejected' for e in state['events']), 1)

    def test_persistent_invalid_dependency_never_executes(self):
        h = self.h
        h.current_plan = multi_plan(); h.current_plan['steps'][1]['depends_on'] = []
        state = h.workflow.run(h.create(REQUEST))
        self.assertEqual(state['status'], 'planning_failed')
        self.assertEqual(state['tasks'], [])
        self.assertEqual(len(h.calls), 2)

    def test_same_correction_with_blocker_stops_early(self):
        h = self.h
        h.response = lambda a, *_: ({'findings': [{'type': 'requirement', 'detail': 'Requisito: «Haz un resumen» falta.', 'evidence_ids': []}]}
                                    if a == 'quality.reviewer' else p9.DELIVERY)
        state = h.workflow.run(h.create(max_corrections=2))
        self.assertEqual(state['status'], 'correction_limit')
        q = state['tasks'][0]['quality']
        self.assertEqual(len(q['versions']), 2)
        self.assertIn('version.unchanged', [e['event'] for e in q['events']])
        self.assertIn('correction.no_progress', [e['event'] for e in q['events']])

    def test_missing_references_preserves_failure_and_reports_review(self):
        h = self.h
        h.current_plan = p9.plan(['research'], documents=True)
        state = h.workflow.run(h.create())
        self.assertEqual(state['status'], 'needs_review')
        self.assertIn('Evidencia', state['error'])
        self.assertEqual(state['tasks'][0]['execution']['status'], 'failed')
        self.assertEqual(state['tasks'][0]['execution']['attempts'][0]['result'], p9.DELIVERY)
        self.assertIsNone(state['final'])

    def test_explicit_negations_and_conflicts(self):
        for request in ('Sin consultar documentos ni internet.', 'No consultes documentos o internet.', REQUEST):
            self.assertEqual(explicit_contract(request)['web_policy'], 'forbidden')
            self.assertTrue(forbids_documents(request))
        with self.assertRaises(ValueError):
            self.h.create(REQUEST, documents='required')
        with self.assertRaises(ValueError):
            self.h.create(REQUEST, web='allowed')
        with self.assertRaises(ValueError):
            self.h.create(REQUEST, document='doc')
        self.assertEqual(explicit_contract('Consulta internet.')['web_policy'], 'unspecified')
        self.assertFalse(forbids_documents('Consulta documentos.'))

    def test_old_workflow_remains_readable_but_cannot_mix_contracts(self):
        h = self.h
        job = h.create()
        with h.workflow.engine.tx() as c:
            row = c.execute('SELECT options FROM dynamic_jobs WHERE id=?', (job,)).fetchone()
            options = json.loads(row['options']); options.pop('workflow_revision')
            c.execute('UPDATE dynamic_jobs SET options=? WHERE id=?', (json.dumps(options), job))
        self.assertEqual(h.workflow.status(job)['status'], 'queued')
        with self.assertRaisesRegex(ValueError, 'versión anterior'):
            h.workflow.run(job)
        self.assertEqual(h.workflow.status(job)['status'], 'queued')
        self.assertEqual(h.calls, [])
