"""Regression for contradictory clarification returned by real-mode planner doubles."""
import copy
import json
import unittest
import test_pilot09 as p9


class ClarificationRepairTests(unittest.TestCase):
    def setUp(self):
        self.h = p9.WorkflowTests('test_direct_minimal_reviewed_and_idempotent')
        self.h.setUp()
        self.addCleanup(self.h.doCleanups)
        self.seen = []
        self.bad = p9.plan(['education'])
        self.bad['clarification'] = '¿Qué tema quieres?' 
        self.good = p9.plan(['education'])
        self.history = [{'job':'a'*32, 'request':'Explícame matrices', 'answer':'Una matriz organiza datos.'}]

    def run_plan(self, repaired):
        h = self.h
        original = h.workflow.factory
        def factory(agent, phase, version):
            if agent != 'core.planner':
                return original(agent, phase, version)
            def generate(profile, system, prompt, schema):
                payload = json.loads(prompt)
                self.seen.append((system, payload))
                return copy.deepcopy(repaired if 'previous_rejection' in payload else self.bad)
            return p9.Double(generate)
        h.workflow.factory = factory
        return h.workflow.run(h.create('Dame otro ejemplo más sencillo y entrégame la explicación en un PDF.', pdf=True, conversation=self.history))

    def test_repairs_executable_with_pending_question(self):
        state = self.run_plan(self.good)
        self.assertEqual(state['status'], 'reviewed_no_blockers', state['error'])
        self.assertEqual(len(self.seen), 2)
        self.assertEqual(state['plan']['clarification'], '')
        self.assertEqual(self.seen[1][1]['conversation_context'], self.history)
        self.assertEqual(self.seen[1][1]['previous_rejection']['proposal'], self.bad)
        self.assertIn('Plan ejecutable contiene aclaración pendiente', self.seen[1][1]['previous_rejection']['validation_error'])
        self.assertIn('REPARACIÓN:', self.seen[1][0])
        self.assertTrue(state['options']['pdf'])
        self.assertEqual(sum(e['event']=='plan.rejected' for e in state['events']),1)

    def test_persistent_contradiction_never_executes(self):
        state = self.run_plan(self.bad)
        self.assertEqual(state['status'], 'planning_failed')
        self.assertEqual(state['tasks'], [])
        self.assertEqual(len(self.seen), 2)
        self.assertEqual(self.h.calls, [])

    def test_repair_can_request_real_clarification(self):
        repaired = {**p9.plan(), 'mode':'clarify', 'clarification':'¿Qué tipo de matriz?'}
        state = self.run_plan(repaired)
        self.assertEqual(state['status'], 'needs_clarification')
        self.assertEqual(state['tasks'], [])
        self.assertEqual(len(self.seen), 2)

    def test_missing_question_in_clarify_can_be_repaired(self):
        self.bad = {**p9.plan(), 'mode':'clarify'}
        state = self.run_plan(self.good)
        self.assertEqual(state['status'], 'reviewed_no_blockers', state['error'])
        self.assertIn('Falta pregunta de aclaración', self.seen[1][1]['previous_rejection']['validation_error'])
