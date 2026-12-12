"""Desktop tests use offline doubles; REAL-mode guards here are not live inference."""
import copy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest

from src.desktop.service import DesktopService
from src.desktop.state import project, timeline, elapsed_seconds, active_phase
from src.registry import Registry
from src.storage.knowledge import Knowledge


def empty_job(status='queued'):
    return {'id': 'job', 'request': 'Una solicitud', 'status': status, 'plan': None,
            'events': [], 'tasks': [], 'evidence': {}, 'final': None, 'options': {}, 'error': None}


def event(name, second, payload=None, ident=1):
    return {'id': ident, 'event': name, 'time': f'2026-12-11T12:00:{second:02d}+00:00', 'payload': payload or {}}


class StateTests(unittest.TestCase):
    def test_no_fabricated_steps_or_activity(self):
        s = project(empty_job())
        self.assertEqual(s['visual'], 'idle')
        self.assertEqual(s['activeAgent'], '')
        self.assertEqual(s['totalTasks'], 0)
        self.assertEqual(s['timeline'], [])

    def test_terminal_states(self):
        for backend, visual in [('reviewed_no_blockers','completed'),('needs_clarification','clarification'),
                                ('needs_review','review'),('needs_evidence','review'),('failed','error'),
                                ('planning_failed','error'),('paused','paused'),('needs_real_validation','review')]:
            with self.subTest(backend=backend):
                self.assertEqual(project(empty_job(backend))['visual'],visual)

    def test_planning_and_retrieval_from_events(self):
        s = empty_job('running')
        self.assertEqual(active_phase(s), ('planning','core.planner'))
        s['plan'] = {'mode': 'direct', 'steps': []}
        s['events'] = [event('retrieval.started',1)]
        self.assertEqual(active_phase(s), ('retrieving','knowledge'))
        s['events'].append(event('retrieval.finished',2))
        self.assertEqual(active_phase(s), ('processing',''))

    def test_review_and_correction_from_actual_phase(self):
        s=empty_job('running')
        s['tasks']=[{'execution': {'id':'job:1','status':'executed','tasks':[{'agent':'research.researcher'}],'events':[]},
                     'quality':{'status':'running','agent':'research.researcher','events':[event('inference.started',1,{'phase':'review'})]}}]
        self.assertEqual(active_phase(s),('reviewing','quality.reviewer'))
        s['tasks'][0]['quality']['events'].append(event('inference.started',2,{'phase':'draft'}))
        self.assertEqual(active_phase(s),('correcting','research.researcher'))

    def test_elapsed_excludes_pause_and_stops_at_terminal(self):
        s=empty_job('paused')
        s['events']=[event('workflow.started',1),event('workflow.state',11,{'status':'paused'})]
        self.assertEqual(elapsed_seconds(s),10)
        s['status']='running'
        s['events'].append(event('workflow.started',21))
        self.assertEqual(elapsed_seconds(s,datetime(2026,12,11,12,0,31,tzinfo=timezone.utc)),20)

    def test_known_plan_counts_consolidation_not_departments(self):
        s=empty_job('running')
        s['plan']={'mode':'multiagent','steps':[{'area':'research','objective':'x','depends_on':[]},
                                               {'area':'education','objective':'y','depends_on':[1]}]}
        s['events']=[event('task.reviewed',1,{'step':1})]
        result=project(s)
        self.assertEqual(result['totalTasks'],3)
        self.assertEqual(result['completedTasks'],1)
        self.assertEqual(result['departmentStates']['research'],'completed')
        self.assertEqual(result['departmentStates']['education'],'idle')
        self.assertEqual(result['planTasks'][-1]['depends_on'],[1,2])

    def test_timeline_has_stable_unique_source_ids(self):
        s=empty_job()
        s['events']=[event('workflow.started',2)]
        s['tasks']=[{'execution':{'id':'job:1','tasks':[{'agent':'core.assistant'}],'events':[event('task.started',1)]},'quality':None}]
        rows=timeline(s)
        self.assertEqual(rows[0]['event'],'task.started')
        self.assertEqual(len({r['key'] for r in rows}),2)

    def test_sources_preserve_provenance_and_text(self):
        s=empty_job()
        text='RFC\nFuente: https://example.test/rfc\nFragmento: doc:0001\nSHA256: abc\nTexto original.'
        s['evidence']={'E1':text}
        source=project(s)['sources'][0]
        self.assertEqual(source['text'],text)
        self.assertEqual(source['fragment'],'doc:0001')
        self.assertEqual(source['sha256'],'abc')

    def test_blocked_review_marks_quality_and_affected_department(self):
        s=empty_job('needs_review')
        s['tasks']=[{'execution':{'id':'j:1','status':'executed','tasks':[{'agent':'education.tutor'}],'events':[]},
                    'quality':{'id':'j:1','agent':'education.tutor','status':'needs_review','events':[],'versions':[],'findings':[]}}]
        states=project(s)['departmentStates']
        self.assertEqual(states['quality'],'review')
        self.assertEqual(states['education'],'review')

    def test_planning_and_documentary_errors_mark_correct_entity(self):
        self.assertEqual(project(empty_job('planning_failed'))['departmentStates']['core'],'error')
        self.assertEqual(project(empty_job('needs_evidence'))['departmentStates']['knowledge'],'review')


class OfflineProvider:
    simulated=False
    def __init__(self, owner): self.owner=owner
    def generate(self, profile, system, prompt, schema):
        self.owner.threads.append(threading.get_ident())
        if self.owner.delay: time.sleep(self.owner.delay)
        if 'mode' in schema.get('properties',{}): return copy.deepcopy(self.owner.plan)
        if 'findings' in schema.get('properties',{}): return {'findings':[]}
        return {'deliverable':'Respuesta de prueba.', 'evidence_ids':[], 'limitations':[]}


class ServiceFixture:
    def __init__(self, root):
        self.plan={'mode':'direct','steps':[],'max_words':0,'web_policy':'unspecified',
                   'requirements':[],'needs_documents':False,'queries':[],'clarification':''}
        self.delay=0
        self.threads=[]
        library=root/'library.db'
        with Knowledge(library) as k:
            self.document=k.ingest('Texto de prueba documental.', 'Prueba', 'local:test')
        self.service=DesktopService(jobs=root/'jobs.db',quality=root/'quality.db',knowledge=library,
                                    factory=lambda *_:OfflineProvider(self))


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.fixture=ServiceFixture(Path(self.tmp.name));self.service=self.fixture.service

    def test_creates_runs_reads_existing_engines(self):
        job=self.service.create('Haz un resumen.',documents='off')
        self.service.run(job)
        state=self.service.state(job)
        self.assertEqual(state['status'],'reviewed_no_blockers')
        self.assertEqual(state['totalTasks'],1)
        self.assertEqual(state['versions'][0]['delivery']['deliverable'],'Respuesta de prueba.')
        self.assertEqual(self.service.history()[0]['id'],job)

    def test_catalog_has_ten_departments_and_real_profile_options(self):
        data=self.service.catalog()
        self.assertEqual(len(data['departments']),10)
        self.assertEqual(data['documentCount'],1)
        self.assertEqual(data['fragmentCount'],1)
        self.assertTrue(all({'temperature','context','output','think'}<=set(p) for p in data['profiles']))

    def test_document_inspection_and_catalog_leave_library_identical(self):
        before=hashlib.sha256(self.service.knowledge.read_bytes()).hexdigest()
        d=self.service.inspect_document(self.fixture.document)
        self.service.catalog()
        self.assertEqual(len(d['fragments']),1)
        self.assertEqual(hashlib.sha256(self.service.knowledge.read_bytes()).hexdigest(),before)

    def test_missing_library_not_created_or_reported_as_zero(self):
        self.service.knowledge=Path(self.tmp.name)/'absent.db'
        data=self.service.catalog()
        self.assertEqual(data['documentCount'],-1)
        self.assertTrue(data['libraryError'])
        self.assertFalse(self.service.knowledge.exists())

    def test_connectivity_uses_probe_results_and_does_not_probe_disabled(self):
        calls=[]
        nodes=self.service.nodes(probe=lambda url:calls.append(url) or {'model-a','model-b'})
        self.assertEqual(len(calls),sum(n['enabled'] for n in nodes))
        for n in nodes:
            self.assertEqual(n['connected'],n['enabled'])
            self.assertEqual(len(n['models']),2 if n['enabled'] else 0)

    def test_unavailable_node_is_not_reported_online(self):
        def offline(_): raise OSError('offline')
        nodes=self.service.nodes(probe=offline)
        self.assertFalse(any(n['connected'] for n in nodes))
        self.assertTrue(any(n['error'] for n in nodes if n['enabled']))

    def test_clarification_is_new_linked_job_with_immutable_original(self):
        self.fixture.plan.update(mode='clarify',clarification='¿Para qué audiencia?')
        original=self.service.create('Prepara una explicación.')
        self.service.run(original)
        before=self.service.workflow.status(original)
        child=self.service.create('',parent=original,answer='Para principiantes.')
        after=self.service.workflow.status(original)
        self.assertEqual(before,after)
        self.assertNotEqual(child,original)
        state=self.service.state(child)
        self.assertEqual(state['parentJob'],original)
        self.assertIn('Para principiantes.',state['request'])
        self.assertEqual(state['options'],before['options'])

    def test_recovery_requires_explicit_confirmation(self):
        with self.assertRaises(ValueError): self.service.recover('job',False)

    def test_documents_and_databases_must_be_distinct(self):
        with self.assertRaises(ValueError):
            DesktopService(jobs=self.service.knowledge,knowledge=self.service.knowledge)

    def test_paused_job_can_resume_without_replanning(self):
        self.fixture.plan.update(mode='multiagent',steps=[{'area':'development','depends_on':[],'objective':'Uno'},
                                                         {'area':'education','depends_on':[1],'objective':'Dos'}])
        job=self.service.create('Prepara código y explícalo.')
        self.service.run(job,single_step=True)
        self.assertEqual(self.service.state(job)['status'],'paused')
        self.service.run(job)
        self.assertEqual(self.service.state(job)['status'],'reviewed_no_blockers')
        self.assertEqual(sum(e['event']=='plan.validated' for e in self.service.state(job)['events']),1)


try:
    from PySide6.QtCore import QTimer, QObject, qInstallMessageHandler
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtTest import QTest
    from src.desktop.bridge import Bridge, RowsModel
    HAS_QT=True
except ImportError:
    HAS_QT=False


@unittest.skipUnless(HAS_QT,'Instala requirements-ui.txt en .venv para probar Qt')
class QtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ['QT_QPA_PLATFORM']='offscreen'
        if os.name=='nt': os.environ['QT_QPA_FONTDIR']=str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts')
        cls.app=QGuiApplication.instance() or QGuiApplication([])

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.fixture=ServiceFixture(Path(self.tmp.name))
        self.fixture.service.nodes=lambda: []  # fixtures only; never probes the network in unit tests
        self.bridge=Bridge(lambda:self.fixture.service)
        self.bridge.initialize()
        self.wait(lambda:self.bridge.ready)

    def tearDown(self):
        self.bridge.shutdown()
        self.bridge.deleteLater()
        self.app.processEvents()
        self.tmp.cleanup()

    def wait(self, predicate, timeout=6000):
        end=time.monotonic()+timeout/1000
        while time.monotonic()<end:
            self.app.processEvents()
            if predicate(): return
            QTest.qWait(10)
        self.fail('Timeout esperando condición de Qt')

    def test_duplicate_submit_rejected_and_gui_remains_responsive(self):
        self.fixture.delay=0.12
        ticks=[]
        timer=QTimer();timer.setInterval(10);timer.timeout.connect(lambda:ticks.append(time.monotonic()));timer.start()
        self.bridge.submit('Haz un resumen.','off','','',False)
        self.assertTrue(self.bridge.busy)
        self.bridge.submit('Duplicado.','off','','',False)
        self.wait(lambda:not self.bridge.busy)
        timer.stop()
        self.assertEqual(len(self.fixture.service.history()),1)
        self.assertGreater(len(ticks),15)
        self.assertTrue(all(t!=threading.get_ident() for t in self.fixture.threads))
        self.assertEqual(self.bridge.current['status'],'reviewed_no_blockers')

    def test_input_validation_happens_before_job_creation(self):
        self.bridge.submit('','auto','','',False)
        self.assertTrue(self.bridge.error)
        self.assertFalse(self.bridge.busy)
        self.assertEqual(self.fixture.service.history(),[])

    def test_unavailable_nodes_have_unknown_model_count(self):
        self.wait(lambda:self.bridge.connection['checked'])
        self.assertFalse(self.bridge.connection['online'])
        self.assertEqual(self.bridge.connection['modelCount'],-1)

    def test_model_exposes_maps_as_named_role(self):
        model=RowsModel();model.replace([{'id':'one'}])
        self.assertEqual(model.rowCount(),1)
        self.assertEqual(model.data(model.index(0),257),{'id':'one'})

    def test_stale_snapshot_does_not_replace_selected_job(self):
        self.bridge._selected='new'
        self.bridge._done('snapshot',{'job':'old','state':project(empty_job())})
        self.assertEqual(self.bridge.current['id'],'')

    def test_qml_starts_all_pages_and_resizes_without_errors(self):
        from pilot10 import create_app
        from shiboken6 import delete
        messages=[]
        previous=qInstallMessageHandler(lambda kind,context,text:messages.append(text))
        app,engine,bridge=create_app(service_factory=lambda:self.fixture.service)
        try:
            self.assertTrue(engine.rootObjects())
            window=engine.rootObjects()[0]
            self.wait(lambda:bridge.ready and len(bridge.departmentsModel.rows)==10)
            for page in range(6):
                window.setProperty('section',page)
                QTest.qWait(40)
            window.setProperty('section',0)
            window.setWidth(1220);window.setHeight(760);QTest.qWait(40)
            self.assertFalse(window.grabWindow().isNull())
            self.assertIsNotNone(window.findChild(QObject,'requestInput'))
            failures=[m for m in messages if any(t in m for t in ('TypeError','ReferenceError','failed to load','Binding loop','Cannot assign'))]
            self.assertEqual(failures,[])
        finally:
            window.close() if engine.rootObjects() else None
            bridge.shutdown()
            delete(engine)
            qInstallMessageHandler(previous)


if __name__=='__main__': unittest.main()
