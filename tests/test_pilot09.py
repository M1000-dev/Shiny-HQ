"""Offline doubles exercise REAL-mode guards; none of these tests is real inference."""
import copy
import contextlib
import hashlib
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pilot09 import exit_code, main
from src.agents.core.contracts import validate_dynamic_plan
from src.orchestration.dynamic import DynamicEngine, documentary_retriever
from src.orchestration.engine import Engine, AGENTS
from src.policies.requirements import explicit_contract
from src.providers.routing import NodeRouter
from src.quality.engine import QualityEngine
from src.storage.knowledge import Knowledge


OK = {'findings': []}
DELIVERY = {'deliverable': 'Resultado inicial.', 'evidence_ids': [], 'limitations': []}


def plan(areas=(), *, documents=False, max_words=0):
    return {'mode': 'direct' if not areas else 'specialized' if len(areas) == 1 else 'multiagent',
            'steps': [{'area': a, 'depends_on': [i] if i else [], 'objective': 'Paso ' + str(i + 1)} for i, a in enumerate(areas)],
            'max_words': max_words, 'web_policy': 'unspecified', 'requirements': [],
            'needs_documents': documents, 'queries': ['TCP'] if documents else [], 'clarification': ''}


class RegistryStub:
    departments = {a: {'description': a} for a in AGENTS}
    nodes = {'SHINY-01': {'enabled': True, 'url': 'http://localhost:11434'},
             'SECOND': {'enabled': True, 'url': 'http://localhost:11435'}}
    models = {'embedding': {'name': 'embedding'}}
    changed = False

    def profile(self, agent):
        return {'name': agent + '-model', 'think': False, 'options': {'num_ctx': 4096, 'num_predict': 1024}}

    def prompt(self, agent):
        return ('changed' if self.changed else 'system') + ' ' + agent


class Double:
    simulated = False
    node_id = 'offline-double'

    def __init__(self, callback):
        self.callback = callback

    def generate(self, *args):
        return self.callback(*args)


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.registry = RegistryStub()
        self.calls = []
        self.current_plan = plan()
        self.response = lambda agent, phase, version, payload: copy.deepcopy(OK if agent == 'quality.reviewer' else DELIVERY)
        self.retrievals = []
        self.evidence = {'E1': 'RFC evidencia'}
        self.mode = 'real'
        self.workflow = self.make()

    def factory(self, agent, phase, version):
        def generate(profile, system, prompt, schema):
            # No durable database lock may span real inference, including planning.
            with self.workflow.engine.tx() as c:
                c.execute('SELECT 1')
            with self.workflow.quality.tx() as c:
                c.execute('SELECT 1')
            payload = json.loads(prompt)
            self.calls.append((agent, phase, version, payload))
            if agent == 'core.planner':
                return copy.deepcopy(self.current_plan)
            return self.response(agent, phase, version, payload)
        provider = Double(generate)
        provider.simulated = self.mode == 'mock'
        return provider

    def retrieve(self, queries, document):
        self.retrievals.append((queries, document))
        return self.evidence

    def make(self):
        return DynamicEngine(Engine(self.root / 'jobs.db', self.registry, self.factory, mode=self.mode),
                             QualityEngine(self.root / 'quality.db', self.registry, self.factory, mode=self.mode),
                             self.factory, retrieve=self.retrieve)

    def create(self, request='Haz un resumen.', **kwargs):
        return self.workflow.create(request, **kwargs)

    def test_direct_minimal_reviewed_and_idempotent(self):
        job = self.create()
        state = self.workflow.run(job)
        self.assertEqual(state['status'], 'reviewed_no_blockers')
        self.assertEqual([c[0] for c in self.calls], ['core.planner', 'core.assistant', 'quality.reviewer'])
        self.assertEqual(self.retrievals, [])
        self.assertIn('No se utilizó evidencia', state['final']['limitations'][0])
        count = len(self.calls)
        self.assertEqual(self.workflow.run(job), state)
        self.assertEqual(len(self.calls), count)
        self.assertEqual(self.make().status(job), state)

    def test_multiagent_transfers_reviewed_correction_and_consolidates(self):
        self.current_plan = plan(['development', 'education'])
        def response(agent, phase, version, payload):
            if agent == 'quality.reviewer':
                original = json.loads(payload['task'])
                if original['objective'] == 'Paso 1' and version == 1:
                    return {'findings': [{'type': 'requirement', 'detail': 'Requisito: «Paso 1» Falta resultado del paso.', 'evidence_ids': []}]}
                return OK
            return {**DELIVERY, 'deliverable': 'Resultado corregido.' if phase == 'draft' else agent}
        self.response = response
        state = self.workflow.run(self.create())
        self.assertEqual(state['status'], 'reviewed_no_blockers')
        self.assertEqual(len(state['tasks']), 3)
        self.assertEqual(state['tasks'][-1]['execution']['tasks'][0]['agent'], 'core.coordinator')
        education = next(c for c in self.calls if c[0] == 'education.tutor')
        deps = json.loads(education[3]['task'])['dependencies']
        self.assertEqual(deps[0]['delivery']['deliverable'], 'Resultado corregido.')
        coordinator = next(c for c in self.calls if c[0] == 'core.coordinator')
        self.assertEqual(len(json.loads(coordinator[3]['task'])['dependencies']), 2)
        correction = next(c for c in self.calls if c[1] == 'draft')
        self.assertIn('findings_history', correction[3]['previous'])
        self.assertIn('Requisito:', correction[3]['previous'])

    def test_clarification_has_no_specialists(self):
        self.current_plan = {**plan(), 'mode': 'clarify', 'clarification': '¿Qué documento?'}
        state = self.workflow.run(self.create())
        self.assertEqual(state['status'], 'needs_clarification')
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(state['tasks'], [])

    def test_invalid_plan_saved_as_failure_before_execution(self):
        self.current_plan = plan(['development', 'education'])
        self.current_plan['steps'][0]['depends_on'] = [2]
        job = self.create()
        state = self.workflow.run(job)
        self.assertEqual(state['status'], 'planning_failed')
        self.assertEqual(state['request'], 'Haz un resumen.')
        self.assertEqual(state['tasks'], [])
        self.assertIn('Dependencia', state['error'])
        candidate = next(e['payload']['plan'] for e in state['events'] if e['event'] == 'plan.proposed')
        self.assertEqual(candidate, self.current_plan)

    def test_plan_retry(self):
        self.current_plan['requirements'] = ['inventado']
        job = self.create()
        self.assertEqual(self.workflow.run(job)['status'], 'planning_failed')
        self.current_plan = plan()
        self.assertEqual(self.workflow.run(job, retry_failed=True)['status'], 'reviewed_no_blockers')
        retry = [c for c in self.calls if c[0] == 'core.planner'][-1][3]
        self.assertIn('Requisitos sin cita', retry['previous_rejection']['validation_error'])
        self.assertEqual(retry['previous_rejection']['proposal']['requirements'], ['inventado'])

    def test_documentary_snapshot_shared_with_quality(self):
        self.current_plan = plan(['research'], documents=True)
        self.response = lambda a, *_: OK if a == 'quality.reviewer' else {**DELIVERY, 'evidence_ids': ['E1']}
        state = self.workflow.run(self.create(document='doc-id', queries=['consulta explícita']))
        self.assertEqual(state['status'], 'reviewed_no_blockers')
        self.assertEqual(self.retrievals, [(['consulta explícita'], 'doc-id')])
        self.assertEqual(state['tasks'][0]['quality']['evidence'], state['evidence'])
        for call in self.calls[1:]:
            self.assertEqual(call[3]['evidence'], self.evidence)

    def test_missing_evidence_blocks_then_retries_without_replanning(self):
        self.current_plan = plan(['research'], documents=True)
        self.evidence = {}
        job = self.create()
        state = self.workflow.run(job)
        self.assertEqual(state['status'], 'needs_evidence')
        self.assertEqual(state['tasks'], [])
        self.evidence = {'E1': 'fuente'}
        self.response = lambda a, *_: OK if a == 'quality.reviewer' else {**DELIVERY, 'evidence_ids': ['E1']}
        self.assertEqual(self.workflow.run(job, retry_failed=True)['status'], 'reviewed_no_blockers')
        self.assertEqual(sum(c[0] == 'core.planner' for c in self.calls), 1)

    def test_required_documents_override_direct_plan(self):
        self.workflow.run(self.create(documents='required'))
        self.assertEqual(len(self.retrievals), 1)

    def test_documents_off_cannot_bypass_research(self):
        self.current_plan = plan(['research'], documents=True)
        state = self.workflow.run(self.create(documents='off'))
        self.assertEqual(state['status'], 'needs_evidence')
        self.assertEqual(len(self.calls), 1)

    def test_documentary_nonresearch_requires_references(self):
        self.current_plan = plan(['education'], documents=True)
        state = self.workflow.run(self.create())
        self.assertEqual(state['status'], 'needs_review')
        self.assertEqual(len(self.calls), 2)

    def test_unanchored_requirement_never_corrects_or_runs_dependents(self):
        self.current_plan = plan(['development', 'education'])
        self.response = lambda a, *_: {'findings': [{'type': 'requirement', 'detail': 'Añade cinco secciones nuevas', 'evidence_ids': []}]} if a == 'quality.reviewer' else DELIVERY
        state = self.workflow.run(self.create())
        self.assertEqual(state['status'], 'needs_review')
        self.assertEqual(len(state['tasks']), 1)
        self.assertEqual(len(state['tasks'][0]['quality']['versions']), 1)
        self.assertEqual(state['tasks'][0]['quality']['findings'][0]['finding']['type'], 'unverified')

    def test_factual_and_unverified_block_without_corrections(self):
        for kind in ('factual', 'unverified'):
            with self.subTest(kind=kind):
                self.current_plan = plan(['education'], documents=True)
                self.response = lambda a, *_: {'findings': [{'type': kind, 'detail': 'Pendiente', 'evidence_ids': ['E1']}]} if a == 'quality.reviewer' else {**DELIVERY, 'evidence_ids': ['E1']}
                state = self.workflow.run(self.create())
                self.assertEqual(state['status'], 'needs_review')
                self.assertEqual(len(state['tasks'][0]['quality']['versions']), 1)

    def test_correction_limit(self):
        self.response = lambda a, *_: {'findings': [{'type': 'requirement', 'detail': 'Requisito: «Haz un resumen» falta.', 'evidence_ids': []}]} if a == 'quality.reviewer' else DELIVERY
        state = self.workflow.run(self.create(max_corrections=1))
        self.assertEqual(state['status'], 'correction_limit')
        self.assertEqual(len(state['tasks'][0]['quality']['versions']), 2)

    def test_machine_word_limit_cannot_be_approved_by_quality(self):
        self.current_plan = plan(max_words=1)
        state = self.workflow.run(self.create(max_words=1))
        self.assertEqual(state['status'], 'failed')
        self.assertNotIn('quality.reviewer', [c[0] for c in self.calls])
        self.assertEqual(state['tasks'][0]['execution']['attempts'][0]['result'], DELIVERY)

    def test_evidence_disguised_as_requirement_never_corrects(self):
        self.current_plan = plan(['research'], documents=True)
        self.response = lambda a, *_: {'findings': [{'type': 'requirement', 'detail': 'Requisito: «Usa solo evidencia suministrada» Corrige la fuente.', 'evidence_ids': ['E1']}]} if a == 'quality.reviewer' else {**DELIVERY, 'evidence_ids': ['E1']}
        state = self.workflow.run(self.create('Usa solo evidencia suministrada'))
        self.assertEqual(state['status'], 'needs_review')
        self.assertEqual(len(state['tasks'][0]['quality']['versions']), 1)
        self.assertEqual(state['tasks'][0]['quality']['findings'][0]['finding']['type'], 'unverified')

    def test_invalid_quality_response_preserved(self):
        self.response = lambda a, *_: {'approved': True} if a == 'quality.reviewer' else DELIVERY
        state = self.workflow.run(self.create())
        self.assertEqual(state['status'], 'failed')
        event = next(e for e in state['tasks'][0]['quality']['events'] if e['event'] == 'response.received')
        self.assertEqual(event['payload']['response'], {'approved': True})

    def test_pause_resume_and_no_duplicate_plan(self):
        self.current_plan = plan(['development', 'education'])
        job = self.create()
        state = self.workflow.run(job, max_tasks=1)
        self.assertEqual(state['status'], 'paused')
        self.workflow = self.make()
        state = self.workflow.run(job)
        self.assertEqual(state['status'], 'reviewed_no_blockers')
        self.assertEqual(sum(c[0] == 'core.planner' for c in self.calls), 1)
        self.assertEqual(sum(c[0] == 'development.programmer' for c in self.calls), 1)

    def test_configuration_drift_blocks_resume(self):
        self.current_plan = plan(['development', 'education'])
        job = self.create()
        self.workflow.run(job, max_tasks=1)
        self.registry.changed = True
        state = self.workflow.run(job)
        self.assertEqual(state['status'], 'planning_failed')
        self.assertNotIn('education.tutor', [c[0] for c in self.calls])

    def test_failed_specialist_retry_preserves_attempt(self):
        def fail(*_):
            raise ValueError('truncada')
        self.response = fail
        job = self.create()
        self.assertEqual(self.workflow.run(job)['status'], 'failed')
        self.response = lambda a, *_: OK if a == 'quality.reviewer' else DELIVERY
        state = self.workflow.run(job, retry_failed=True)
        self.assertEqual(state['status'], 'reviewed_no_blockers')
        self.assertEqual([a['status'] for a in state['tasks'][0]['execution']['attempts']], ['failed', 'done'])

    def test_failed_quality_retry_preserves_delivery(self):
        def response(a, *_):
            if a == 'quality.reviewer':
                raise ValueError('bad JSON')
            return DELIVERY
        self.response = response
        job = self.create()
        self.assertEqual(self.workflow.run(job)['status'], 'failed')
        self.response = lambda a, *_: OK if a == 'quality.reviewer' else DELIVERY
        state = self.workflow.run(job, retry_failed=True)
        self.assertEqual(state['status'], 'reviewed_no_blockers')
        self.assertEqual(sum(c[0] == 'core.assistant' for c in self.calls), 1)
        failures = [e for e in state['tasks'][0]['quality']['events'] if e['event'] == 'failed']
        self.assertIn('bad JSON', failures[0]['payload']['error'])

    def test_recover_interrupted_specialist_and_quality(self):
        for target in ('core.assistant', 'quality.reviewer'):
            with self.subTest(target=target):
                def response(a, *_):
                    if a == target:
                        raise KeyboardInterrupt()
                    return DELIVERY
                self.response = response
                job = self.create()
                with self.assertRaises(KeyboardInterrupt):
                    self.workflow.run(job)
                self.assertEqual(self.workflow.status(job)['status'], 'running')
                self.workflow = self.make()
                self.assertEqual(self.workflow.recover(job)['status'], 'paused')
                self.response = lambda a, *_: OK if a == 'quality.reviewer' else DELIVERY
                self.assertEqual(self.workflow.run(job)['status'], 'reviewed_no_blockers')

    def test_recover_between_review_and_parent_checkpoint(self):
        job = self.create()
        original = self.workflow.quality.run
        def stop_after_commit(*args, **kwargs):
            original(*args, **kwargs)
            raise KeyboardInterrupt()
        with patch.object(self.workflow.quality, 'run', stop_after_commit):
            with self.assertRaises(KeyboardInterrupt):
                self.workflow.run(job)
        count = len(self.calls)
        self.workflow.recover(job)
        self.assertEqual(self.workflow.run(job)['status'], 'reviewed_no_blockers')
        self.assertEqual(len(self.calls), count)

    def test_second_runner_cannot_claim_active_job(self):
        job = self.create()
        def response(a, *_):
            with self.assertRaises(RuntimeError):
                self.workflow.run(job)
            return OK if a == 'quality.reviewer' else DELIVERY
        self.response = response
        self.assertEqual(self.workflow.run(job)['status'], 'reviewed_no_blockers')

    def test_core_mode_mismatch_rejected(self):
        original = self.workflow.factory
        def wrong(*args):
            provider = original(*args)
            provider.simulated = True
            return provider
        self.workflow.factory = wrong
        self.assertEqual(self.workflow.run(self.create())['status'], 'planning_failed')
        self.assertEqual(self.calls, [])

    def test_mode_separation_persists(self):
        with self.assertRaises(ValueError):
            Engine(self.root / 'jobs.db', self.registry, self.factory, mode='mock')

    def test_structured_events_include_node_and_model(self):
        state = self.workflow.run(self.create())
        self.assertTrue(any(e['event'] == 'plan.validated' for e in state['events']))
        events = state['tasks'][0]['execution']['events']
        selected = next(e['payload'] for e in events if e['event'] == 'provider.selected')
        self.assertEqual(selected['node'], 'offline-double')
        self.assertEqual(selected['model'], 'core.assistant-model')

    def test_interrupt_during_planning_keeps_request(self):
        original = self.workflow.factory
        def factory(*args):
            if args[0] == 'core.planner':
                def stop(*_):
                    raise KeyboardInterrupt()
                return Double(stop)
            return original(*args)
        self.workflow.factory = factory
        job = self.create()
        with self.assertRaises(KeyboardInterrupt):
            self.workflow.run(job)
        self.assertEqual(self.workflow.status(job)['request'], 'Haz un resumen.')
        self.workflow.recover(job)
        self.workflow.factory = original
        self.assertEqual(self.workflow.run(job)['status'], 'reviewed_no_blockers')

    def test_interrupt_during_retrieval_preserves_plan(self):
        self.current_plan = plan(['education'], documents=True)
        def stop(*_):
            raise KeyboardInterrupt()
        self.workflow.retrieve = stop
        job = self.create()
        with self.assertRaises(KeyboardInterrupt):
            self.workflow.run(job)
        self.assertIsNotNone(self.workflow.status(job)['plan'])
        self.workflow.recover(job)
        self.workflow.retrieve = self.retrieve
        self.response = lambda a, *_: OK if a == 'quality.reviewer' else {**DELIVERY, 'evidence_ids': ['E1']}
        self.assertEqual(self.workflow.run(job)['status'], 'reviewed_no_blockers')
        self.assertEqual(sum(c[0] == 'core.planner' for c in self.calls), 1)

    def test_document_snapshot_reused_on_resume(self):
        self.current_plan = plan(['research', 'education'], documents=True)
        self.response = lambda a, *_: OK if a == 'quality.reviewer' else {**DELIVERY, 'evidence_ids': ['E1']}
        job = self.create()
        self.workflow.run(job, max_tasks=1)
        self.evidence = {'E2': 'biblioteca modificada después'}
        state = self.workflow.run(job)
        self.assertEqual(state['status'], 'reviewed_no_blockers')
        self.assertEqual(state['evidence'], {'E1': 'RFC evidencia'})
        self.assertEqual(len(self.retrievals), 1)

    def test_unknown_citations_fail_before_review(self):
        self.response = lambda *_: {**DELIVERY, 'evidence_ids': ['inventado']}
        state = self.workflow.run(self.create())
        self.assertEqual(state['status'], 'failed')
        self.assertEqual(len(self.calls), 2)

    def test_transitive_limitations_survive_consolidation(self):
        self.current_plan = plan(['development', 'education'])
        self.response = lambda a, *_: OK if a == 'quality.reviewer' else {**DELIVERY, 'limitations': ['Dato ausente'] if a == 'development.programmer' else []}
        state = self.workflow.run(self.create())
        self.assertEqual(state['status'], 'reviewed_no_blockers')
        self.assertIn('Dato ausente', state['final']['limitations'])

    def test_mock_workflow_never_reports_real_completion(self):
        def factory(agent, *_):
            p = Double(lambda *args: plan() if agent == 'core.planner' else OK if agent == 'quality.reviewer' else DELIVERY)
            p.simulated = True
            return p
        e = Engine(self.root / 'mock-jobs.db', self.registry, factory)
        q = QualityEngine(self.root / 'mock-quality.db', self.registry, factory)
        workflow = DynamicEngine(e, q, factory)
        state = workflow.run(workflow.create('Hola'))
        self.assertEqual(state['mode'], 'mock')
        self.assertEqual(state['status'], 'needs_real_validation')

    def test_invalid_options_do_not_create_jobs(self):
        for options in ({'documents': 'off', 'queries': ['x']}, {'max_corrections': 3}, {'queries': ['x'] * 4}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.create(**options)
        self.assertEqual(self.workflow.list(), [])

    def test_invalid_pause_limit_does_not_claim_job(self):
        job = self.create()
        with self.assertRaises(ValueError):
            self.workflow.run(job, max_tasks=0)
        self.assertEqual(self.workflow.status(job)['status'], 'queued')


class ContractTests(unittest.TestCase):
    def test_explicit_limit_and_web(self):
        self.assertEqual(explicit_contract('Hazlo en máximo 120 palabras, sin internet.'),
                         {'max_words': 120, 'web_policy': 'forbidden'})
        self.assertEqual(explicit_contract('At most 50 words')['max_words'], 50)
        with self.assertRaises(ValueError):
            explicit_contract('máximo 20 palabras', max_words=30)
        with self.assertRaises(ValueError):
            explicit_contract('Sin internet', web='allowed')

    def test_contradictory_limits_and_invalid_input(self):
        for request in ('', 'x' * 12001, 'máximo 30 palabras, hasta 50 palabras'):
            with self.subTest(request=request[:30]), self.assertRaises(ValueError):
                explicit_contract(request)
        with self.assertRaises(ValueError):
            explicit_contract('Hola', max_words=True)

    def test_invalid_dynamic_plans(self):
        cases = []
        p = plan(); p['requirements'] = ['inventado']; cases.append(p)
        p = plan(['quality']); cases.append(p)
        p = plan(['research']); cases.append(p)
        p = plan(['education'] * 7); cases.append(p)
        p = plan(); p['web_policy'] = 'allowed'; cases.append(p)
        p = plan(); p['mode'] = 'clarify'; cases.append(p)
        p = plan(); p['queries'] = ['unexpected']; cases.append(p)
        p = plan(); p['needs_documents'] = 1; cases.append(p)
        for p in cases:
            with self.subTest(plan=p), self.assertRaises(ValueError):
                validate_dynamic_plan(p, RegistryStub.departments, 'Haz un resumen.', web='unspecified', max_words=0)

    def test_exit_codes_distinguish_incomplete(self):
        self.assertEqual(exit_code({'status': 'reviewed_no_blockers'}), 0)
        for s in ('paused', 'needs_evidence', 'needs_review', 'needs_clarification', 'needs_real_validation'):
            self.assertEqual(exit_code({'status': s}), 2)
        self.assertEqual(exit_code({'status': 'planning_failed'}), 1)


class RoutingTests(unittest.TestCase):
    def test_missing_model_routes_only_to_inventory_match(self):
        router = NodeRouter(RegistryStub(), ['SHINY-01', 'SECOND'],
                            probe=lambda url: {'core.assistant-model'} if url.endswith('11435') else {'different'})
        provider = router('core.assistant')
        self.assertEqual(provider.node_id, 'SECOND')
        self.assertTrue(provider.url.endswith('11435'))

    def test_unavailable_node_fallback(self):
        def probe(url):
            if url.endswith('11434'):
                raise OSError('offline')
            return {'model'}
        self.assertEqual(NodeRouter(RegistryStub(), ['SHINY-01', 'SECOND'], probe=probe).select('model')[0], 'SECOND')

    def test_absent_model_fails_without_generation(self):
        with self.assertRaises(RuntimeError):
            NodeRouter(RegistryStub(), probe=lambda _: {'different'})('core.assistant')

    def test_disabled_and_nonlocal_nodes_rejected(self):
        reg = RegistryStub()
        reg.nodes = {'disabled': {'enabled': False, 'url': 'http://localhost:11434'},
                     'external': {'enabled': True, 'url': 'https://example.com'}}
        for node in reg.nodes:
            with self.subTest(node=node), self.assertRaises(ValueError):
                NodeRouter(reg, [node])

    def test_inventory_rechecked_per_operation(self):
        seen = []
        router = NodeRouter(RegistryStub(), probe=lambda url: seen.append(url) or {'core.assistant-model'})
        router('core.assistant'); router('core.assistant')
        self.assertEqual(len(seen), 2)


class LibraryTests(unittest.TestCase):
    def test_read_only_library_cannot_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'library.db'
            with Knowledge(path) as k:
                k.ingest('contenido', 'titulo', 'fuente')
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            with Knowledge(path, read_only=True) as k:
                self.assertEqual(len(k.search('contenido')), 1)
                with self.assertRaises(sqlite3.OperationalError):
                    k.ingest('otro', 'otro', 'otro')
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)

    def test_missing_library_never_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'absent.db'
            with self.assertRaises(sqlite3.OperationalError):
                documentary_retriever(path, None)(['x'], None)
            self.assertFalse(path.exists())


class CLITests(unittest.TestCase):
    def test_run_and_offline_status(self):
        def factory(agent, *_):
            return Double(lambda *args: plan() if agent == 'core.planner' else OK if agent == 'quality.reviewer' else DELIVERY)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            flags = ['--jobs-db', str(root / 'jobs.db'), '--quality-db', str(root / 'quality.db'),
                     '--knowledge-db', str(root / 'library.db')]
            output = io.StringIO()
            with patch('pilot09.Registry', return_value=RegistryStub()), patch('pilot09.NodeRouter', return_value=factory), contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main([*flags, 'run', '--task', 'Hola', '--documents', 'off']), 0)
            state = json.loads(output.getvalue())
            self.assertEqual(state['status'], 'reviewed_no_blockers')
            self.assertFalse((root / 'library.db').exists())
            with patch('pilot09.Registry', return_value=RegistryStub()), patch('pilot09.NodeRouter', side_effect=AssertionError('No debe conectar')), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main([*flags, 'status', '--job', state['id']]), 0)
                self.assertEqual(main([*flags, 'list']), 0)

    def test_library_path_cannot_be_selected_as_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'library.db'
            path.write_bytes(b'preserve-library')
            with contextlib.redirect_stderr(io.StringIO()):
                code = main(['--knowledge-db', str(path), '--jobs-db', str(path), 'list'])
            self.assertEqual(code, 1)
            self.assertEqual(path.read_bytes(), b'preserve-library')


if __name__ == '__main__':
    unittest.main()
