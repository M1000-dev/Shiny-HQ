"""Offline regression cases. Temporary databases and synthetic replies only."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile
from unittest.mock import patch

import test_pilot09 as p9
import test_pilot10b as visual
from src.agents.specialist import validate_delivery, validate_review, TYPES
from src.desktop.conversations import excerpt
from src.desktop.service import DesktopService
from src.desktop.state import friendly_error
from src.policies.requirements import suggest_search
from src.providers.budget import initial
from src.providers.ollama import OllamaProvider
from src.quality.checks import guarded
from src.registry import Registry, ROOT
from src.tools.artifacts import python_source, python_warnings, wants_python
from src.tools.projects import project_files, wants_project
from src.tools.evidence import attachment, passages, search_public, search_brave, NoRelevantEvidence
from src.tools.public_web import public_address, request_json, configured_provider, PublicConnection
from src.tools.report_layout import math_text


def manifest(files):
    data = {'files':[{'path':path,'content':text} for path,text in files]}
    return chr(96)*3+'json\n'+json.dumps(data)+'\n'+chr(96)*3


def finding(kind, text):
    return {'findings': [{'type':kind, 'detail':text, 'evidence_ids':[]}]}


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.calls, self.queries = [], []
        self.plans, self.replies, self.reviews = [], [], []
        self.service = self.open()

    def open(self):
        def search(query):
            self.queries.append(query)
            page = 123 if query == 'Matrices' else 456
            return {'W1': f'Matrices\nFuente: https://es.wikipedia.org/?curid={page}\nFragmento: ejemplo\nTexto.'}

        def factory(agent, phase, version):
            def generate(profile, system, prompt, schema):
                data = json.loads(prompt)
                self.calls.append((agent, data, system))
                if agent == 'core.planner':
                    plan = self.plans.pop(0) if self.plans else p9.plan(['education'])
                    return {**plan, 'web_policy':data['contract']['web_policy']}
                if agent == 'quality.reviewer':
                    return self.reviews.pop(0) if self.reviews else p9.OK
                text = self.replies.pop(0) if self.replies else 'A = [2, 4].'
                return dict(p9.DELIVERY, deliverable=text, evidence_ids=list(data['evidence']))
            return p9.Double(generate)
        with patch.dict(os.environ, SHINY_SEARCH_PROVIDER='Wikipedia'):
            return DesktopService(self.root, registry=Registry(ROOT), factory=factory, web_search=search)

    def complete(self, request, **kwargs):
        job = self.service.create(request, **kwargs)
        result = self.service.run(job)
        self.assertEqual(result['status'], 'reviewed_no_blockers', result['error'])
        return job

    def test_only_authorized_node_probed(self):
        registry = self.service.registry
        nodes = {'SHINY-01':{'enabled':True,'url':'test-one'}, 'other':{'enabled':True,'url':'test-other'}}
        probes = []
        with patch.object(registry, 'nodes', nodes):
            self.service.nodes(probe=lambda url: probes.append(url) or [])
        self.assertEqual(probes,['test-one'])

    def test_legacy_migration_and_sibling_isolation_on_reopen(self):
        a = self.complete('Matrices')
        b = self.complete('Más ejemplos', continue_from=a)
        other = self.complete('Otra conversación')
        with self.service.engine.tx() as db:
            db.execute('DROP TABLE desktop_threads')  # Only this temporary fixture.
        self.service = self.open()
        c = self.complete('Suma', continue_from=a)
        self.assertEqual(self.service.state(b)['chatId'], a)
        self.assertEqual(self.service.state(other)['chatId'], other)
        self.assertEqual([r['id'] for r in self.service.transcript(c)], [a,c])
        self.assertEqual(self.service.state(c)['turn'], 2)
        self.assertEqual(len(self.service.history_index()), 4)
        self.assertNotIn('conversation', self.service.state(other)['options'])

    def test_no_automatic_permission_attachment_or_export(self):
        path = self.root/'private.md'
        path.write_text('Texto reservado.', encoding='utf-8')
        first = self.complete('Resume en PDF', web_query='Matrices', attachment_path=path)
        second = self.complete('Continúa', continue_from=first)
        options = self.service.state(second)['options']
        self.assertFalse({'attached','web_query','public_provider','pdf','python_file'} & options.keys())
        self.assertEqual(options['web_policy'],'unspecified')
        self.assertNotIn('Texto reservado.', str(options))
        self.assertEqual(self.queries, ['Matrices'])

    def test_planner_repairs_direct_followup(self):
        first = self.complete('Matrices')
        self.plans = [p9.plan(), p9.plan(['data'])]
        job = self.complete('Suma las matrices anteriores', continue_from=first)
        self.assertEqual(self.service.state(job)['planTasks'][0]['area'],'data')
        self.assertIn('previous_rejection', [d for a,d,_ in self.calls if a=='core.planner'][-1])
        self.assertFalse(self.queries)
        self.assertIn('operaciones', self.calls[-1][2])

    def test_security_requires_real_code_dependency(self):
        self.plans = [p9.plan(['development']),p9.plan(['development','security'])]
        code = '~~~python3\nprint(42)\n~~~'
        self.replies = [code, 'Inspección estática.', code]
        j = self.complete('Crea una calculadora en Python, revisa la seguridad y entrégame el programa')
        security = next(d for a,d,_ in self.calls if a=='security.auditor')
        self.assertEqual(json.loads(security['task'])['dependencies'][0]['delivery']['deliverable'],code)
        self.assertEqual([s['area'] for s in self.service.state(j)['planTasks']],['development','security','core'])
        self.assertEqual(self.service.state(j)['artifacts'][0]['kind'], 'py')

    def test_unchanged_delivery_cannot_erase_prior_blocker(self):
        self.replies = ['2 + 2 = 5','2  + 2 = 5 ']
        self.reviews = [finding('math','En el ejemplo 2 + 2 da 4. Sustituye el 5.'), p9.OK]
        job = self.service.create('Calcula 2 + 2')
        state = self.service.run(job)
        self.assertEqual(state['status'], 'correction_limit')
        self.assertIsNone(state['final'])
        qc = state['tasks'][0]['quality']
        self.assertIn('correction.no_progress',[e['event'] for e in qc['events']])
        self.assertIn('Sustituye el 5', [d for a,d,_ in self.calls if a=='education.tutor'][-1]['previous'])

    def test_secondary_claim_can_be_removed_but_essential_stays_blocked(self):
        self.replies = ['A y B [W1]', 'A [W1]']
        self.reviews = [finding('unsupported_secondary','Elimina B porque W1 solo sustenta A.'), p9.OK]
        job = self.complete('Investiga matrices', web_query='Matrices')
        self.assertEqual(self.service.state(job)['final']['deliverable'],'A [W1]')
        self.reviews = [finding('insufficient','El dato central no figura en la fuente. Amplía las fuentes.')]
        failed = self.service.create('Investiga matrices',web_query='Matrices')
        self.assertEqual(self.service.run(failed)['status'],'needs_review')
        self.assertEqual(len(self.queries),2)
        child = self.service.extend_sources(failed, 'Matriz identidad')
        self.assertEqual(self.service.run(child)['status'],'reviewed_no_blockers')
        self.assertEqual(self.queries[-1], 'Matriz identidad')
        sources = self.service.state(child)['sources']
        self.assertEqual([s['source'].split('=')[-1] for s in sources], ['456','123'])
        self.assertEqual(self.service.state(child)['previousJob'],failed)
        self.assertEqual(self.service.state(failed)['status'],'needs_review')

    def test_retry_does_not_send_query_to_changed_provider(self):
        job = self.service.create('Investiga', web_query='Matrices')
        self.service.workflow.public_provider = 'Brave Search'
        result = self.service.run(job)
        self.assertEqual(result['status'],'needs_evidence')
        self.assertFalse(self.queries)

    def test_non_exported_program_still_gets_static_review(self):
        self.plans = [p9.plan(['development'])]
        self.replies = ['~~~python3\nprint(1/0)\n~~~','~~~python3\nprint(1/2)\n~~~']
        job = self.complete('Escribe código que muestre una división en Python')
        result = self.service.state(job)
        self.assertEqual(result['corrections'], 1)
        self.assertFalse(result['artifacts'])
        self.assertIn('1/2', result['final']['deliverable'])

    def test_static_defect_blocks_review_even_if_model_says_ok(self):
        self.plans = [p9.plan(['development'])]
        self.replies = ['~~~python\nprint(eval(input()))\n~~~'] * 2
        job = self.service.create('Dame un archivo Python')
        self.assertEqual(self.service.run(job)['status'], 'correction_limit')
        self.assertFalse(self.service.state(job)['artifacts'])

    def test_validated_python_project_zip_is_never_executed(self):
        self.plans = [p9.plan(),p9.plan(['development'])]
        target = self.root/'side_effect'
        code = 'from pathlib import Path\nPath('+repr(str(target))+').touch()\n'
        self.replies = [manifest([('main.py',code),('lib/add.py','def add(a, b): return a+b')])]
        j = self.complete('Desarrolla un proyecto Python en varios archivos y entrégame un ZIP')
        result = self.service.state(j)
        self.assertTrue(result['options']['project_export'])
        self.assertEqual(result['artifacts'][0]['kind'],'zip')
        record = self.service.export_result(j,'zip')
        self.assertTrue(record['reused'])
        with ZipFile(record['path']) as z:
            self.assertEqual(z.namelist(),['main.py','lib/add.py'])
            self.assertEqual(z.read('main.py').decode(),code)
        self.assertFalse(target.exists())
        self.assertFalse((self.root/'main.py').exists())

    def test_invalid_project_stops_before_writing(self):
        self.plans = [p9.plan(['development'])]
        self.replies = [manifest([('main.py','print(1)'),('../evil.py','print(2)')])] * 2
        job = self.service.create('Crea un proyecto de Python en varios archivos')
        self.assertEqual(self.service.run(job)['status'],'correction_limit')
        self.assertFalse(list(self.root.rglob('*.zip')))

    def test_docx_text_only_csv_and_private_paths(self):
        ns = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
        xml = f'<w:document xmlns:w="{ns}"><w:body><w:p><w:r><w:t>Ensayo</w:t></w:r></w:p></w:body></w:document>'
        path = self.root/'test.docx'
        with ZipFile(path, 'w') as z:
            z.writestr('word/document.xml',xml)
            z.writestr('word/_rels/document.xml.rels','URL_NO_CONSULTADA')
            z.writestr('../ignored.txt','contenido ignorado')
        data = attachment(path)
        self.assertIn('Ensayo',data)
        self.assertNotIn('URL_NO_CONSULTADA',data)
        self.assertNotIn(str(self.root),data)
        with ZipFile(path,'w') as z:
            z.writestr('word/document.xml','<!DOCTYPE bad>'+xml)
        with self.assertRaises(ValueError):
            attachment(path)
        csv = self.root/'test.csv'
        csv.write_text('niño,valor\n1,3\n', encoding='utf-16')
        self.assertIn('niño,valor',attachment(csv))

    def test_pdf_reuses_unmodified_file_and_regeneration_is_explicit(self):
        from pypdf import PdfReader
        self.replies = ['# Ejemplo\n**Matriz** $2 \\times 2$\n\n| A | B |\n|---|---|\n| 5 | 6 |\n- Prueba\n'
                        '<img src="file:///no"/>\n' + chr(96)*3 + 'python\nprint(1)\n' + chr(96)*3]
        j = self.complete('Dame un PDF')
        saved = self.service.export_result(j, 'pdf')
        self.assertTrue(saved['reused'])
        path = Path(saved['path'])
        text = PdfReader(path).pages[0].extract_text()
        self.assertIn('2 × 2', text)
        self.assertIn('print(1)', text)
        self.assertIn('<img', text)
        self.assertNotIn('**', text)
        self.assertEqual(len(list(path.parent.glob('*.pdf'))),1)
        path.write_bytes(b'x' * saved['size'])
        self.assertIsNone(self.service.verified_artifact(self.service.state(j),'pdf'))
        second = self.service.export_result(j,'pdf')
        third = self.service.export_result(j,'pdf',regenerate=True)
        self.assertEqual(len({r['path'] for r in (saved,second,third)}),3)
        self.assertEqual(path.read_bytes()[:1],b'x')


class Checks(unittest.TestCase):
    def test_paths_names_duplicates_and_content_limits(self):
        self.assertFalse(wants_project('Crea un programa en Python que lea varios archivos'))
        self.assertTrue(wants_python('No ejecutes nada. En Python, entrégame el programa'))
        self.assertFalse(wants_project('Explica cómo abrir varios archivos en Python'))
        self.assertFalse(wants_project('Desarrolla un programa Python sin crear un ZIP'))
        for path in ('../x.py','C:/tmp/x.py','/tmp/x.py',r'lib\p.py','a//b.py','CON.py','nul.md',
                     'x.py:stream','main.PY','Main.py','main.py/child.py','a.exe','lib/.git/a.py'):
            with self.subTest(path=path), self.assertRaises(ValueError):
                project_files(manifest([('main.py','print(1)'),(path,'print(2)')]))
        for path,content in [('bad.py','if :'),('big.txt','x'*60001),('invalid.json','{')]:
            with self.assertRaises(ValueError):
                project_files(manifest([('main.py','print(1)'),(path,content)]))


    def test_classification_and_contradictory_review(self):
        self.assertTrue({'math','programming','uncertainty','insufficient','contradiction','error'} <= set(TYPES))
        for kind in TYPES:
            if kind != 'factual':
                validate_review(finding(kind,'Punto concreto'),{})
        for phrase, expected in [('Cumple el requisito','unverified'),('No cumple el requisito','requirement')]:
            r = finding('requirement', 'Requisito: «sumar» '+phrase)
            out = guarded(r,[{'delivery':p9.DELIVERY}],'sumar',{})
            self.assertEqual(out['findings'][0]['type'],expected)

    def test_formula_context_and_tex(self):
        text = 'inicio\n'+'x\n'*2000+'A = [5, 9]\n'+'y\n'*2000+'fin'
        extract = excerpt(text, 1200, 'Suma las matrices')
        self.assertLessEqual(len(extract),1200)
        self.assertIn('A = [5, 9]',extract)
        tex = r'$$\begin{pmatrix}5 & 8 \\\\ 3 & 1 \\end{pmatrix}$$'
        self.assertEqual(math_text(tex),'[ [5, 8], [3, 1] ]')
        self.assertEqual(math_text(r'$\frac{1}{2}$'),'(1)/(2)')

    def test_phantom_inline_id(self):
        with self.assertRaises(ValueError):
            validate_delivery(dict(p9.DELIVERY,deliverable='Conclusión [W3]'),{'W1':'real'})

        with self.assertRaises(ValueError):
            validate_delivery(dict(p9.DELIVERY,deliverable='Conclusión [W1, W3]'),{'W1':'real'})

    def test_attached_closing_fence_still_passes_through_static_checks(self):
        fence = chr(96)*3
        raw = fence+'python\nvalue = eval(input())\nroot.mainloop()'+fence
        self.assertIn('eval',python_warnings(python_source(raw))[0])
        with self.assertRaises(ValueError):
            python_source(raw[:-3])
        with self.assertRaises(ValueError):
            python_source(raw+'\n'+fence+'python\nprint(1)')
        result = guarded(p9.OK,[{'delivery':dict(p9.DELIVERY, deliverable=raw)}],
                         json.dumps({'python_export_instruction':'test'}),{})
        self.assertEqual(result['findings'][0]['type'],'programming')

    def test_python_ast_and_negation(self):
        self.assertFalse(wants_python('No me entregues el programa en Python'))
        self.assertEqual(python_source('~~~py\nprint(1)\n~~~'),'print(1)\n')
        src = ('import missing_shiny_test_package\nimport tkinter as tk\na=tk.Button(root)\nb=tk.Label(root)\n'
               'a.grid()\nb.pack()\ndef unfinished(): ...\nx=1/0\nn=int(input())\n')
        result = ' '.join(python_warnings(src))
        for item in ('Dependencia','vacía','pack','División','ValueError'):
            self.assertIn(item,result)
        self.assertFalse(python_warnings('try:\n    n=int(input())\nexcept ValueError:\n    print("Número inválido")'))

    def test_scoped_reasoning_ignores_document_length(self):
        registry = Registry()
        task = {'objective':'Generar el código completo de una calculadora en Python.'}
        payload = json.dumps({'task':json.dumps(task),'evidence':{'W1':'informe extenso '*650}})
        options, think, estimate = initial(registry.profile('quality.reviewer'),'',payload,{})
        self.assertFalse(think)
        self.assertGreaterEqual(options['num_ctx'], estimate + options['num_predict'])
        self.assertLessEqual(options['num_ctx'], 16384)
        self.assertIn(initial(registry.profile('data.analyst'),'','Suma dos matrices',{})[1],(False,'low'))
        self.assertTrue(initial(registry.profile('quality.reviewer'),'','Audita la arquitectura paso a paso',{})[1])

    def test_unsupported_think_omitted_and_truncation_recovered(self):
        with patch('src.providers.ollama.build_opener') as opener:
            result = opener.return_value.open.return_value.__enter__.return_value
            result.read.side_effect = [b'{"done":true,"done_reason":"length","response":"{"}',
                                       b'{"done":true,"done_reason":"stop","response":"{}"}']
            profile = Registry().profile('development.programmer')
            profile['options']['num_predict'] = 1024
            self.assertEqual(OllamaProvider('http://localhost').generate(profile,'','Hola',{}), {})
            payloads = [json.loads(call.args[0].data) for call in opener.return_value.open.call_args_list]
            self.assertTrue(all('think' not in p for p in payloads))
            self.assertGreater(payloads[1]['options']['num_predict'],payloads[0]['options']['num_predict'])
        self.assertIn('reintenta',friendly_error('TimeoutError: timed out'))


class PublicSearchTests(unittest.TestCase):
    def test_permission_is_hint_only(self):
        self.assertTrue(suggest_search('Investiga computación cuántica'))
        self.assertFalse(suggest_search('Investiga pero sin internet'))
        self.assertFalse(suggest_search('Suma las matrices'))
        with patch.dict(os.environ, SHINY_SEARCH_PROVIDER='Brave Search', BRAVE_SEARCH_API_KEY=''):
            self.assertIsNone(configured_provider())

    def test_private_dns_redirect_and_size(self):
        for addr in ('127.0.0.1','::1','169.254.169.254','10.0.0.1','::ffff:192.168.1.20','224.0.0.1'):
            self.assertFalse(public_address(addr))
        with patch('src.tools.public_web.socket.getaddrinfo',return_value=[(2,1,6,'',('127.0.0.1',443))]):
            with self.assertRaises(ValueError):
                PublicConnection('es.wikipedia.org').connect()
        with patch('src.tools.public_web.PublicConnection') as connection:
            response = connection.return_value.getresponse.return_value.__enter__.return_value
            response.headers.get_content_type.return_value = 'application/json'
            response.status = 302
            with self.assertRaises(ValueError):
                request_json('Wikipedia',{})
            response.status = 200
            response.read1.return_value = b'x'*32768
            with self.assertRaisesRegex(ValueError, 'demasiado grande'):
                request_json('Wikipedia',{})

    def test_full_sections_only_selected_ids(self):
        calls = []
        def get(params):
            calls.append(params)
            if 'generator' in params:
                return {'query':{'pages':[{'pageid':9,'title':'Computación cuántica'}]}}
            return {'query':{'pages':[{'pageid':9,'lastrevid':55,'extract':
                'Computación cuántica.\n== Aplicaciones ==\nSimulación cuántica. Otra frase incompleta…\n'
                '== Enlaces externos ==\nSitio cuántico.'}]}}
        source = search_public('Computación cuántica',get=get)['W1']
        self.assertIn('revisión 55',source)
        self.assertIn('[Aplicaciones] Simulación cuántica.',source)
        self.assertNotIn('incompleta',source)
        self.assertNotIn('Sitio cuántico',source)
        self.assertEqual(calls[1]['pageids'],9)
        self.assertNotIn('gsrsearch',calls[1])
        self.assertLessEqual(len(passages('Matriz. '*3000,'Matriz',240)),240)
        with self.assertRaises(NoRelevantEvidence):
            search_public('Jardinería',get=get)

    def test_general_search_inert_references(self):
        def get(provider, params):
            self.assertEqual(provider,'Brave Search')
            self.assertEqual(params['q'],'Matrices')
            return {'web':{'results':[{'title':'Matrices','url':url,'description':'<b>Matrices</b> de prueba.'}
                 for url in ['file:///x','http://example.org','https://127.0.0.1/','https://example.org/doc']]}}
        data = search_brave('Matrices',get=get)
        self.assertEqual(list(data),['W1'])
        self.assertNotIn('<b>',data['W1'])


@unittest.skipUnless(visual.HAS_QT, 'Requires requirements-ui.txt')
class DesktopTests(unittest.TestCase):
    setUpClass = classmethod(visual.DesktopVisualTests.setUpClass.__func__)
    setUp = visual.DesktopVisualTests.setUp
    tearDown = visual.DesktopVisualTests.tearDown
    wait = visual.DesktopVisualTests.wait
    item = visual.DesktopVisualTests.item

    def test_public_dialog_never_copies_request_offline_path(self):
        self.wait(lambda:self.bridge.catalog.get('publicSearchAvailable'))
        self.item('requestInput').setProperty('text','Investiga un tema privado')
        self.item('executeButton').click()
        self.wait(lambda:self.item('searchAuthorization').property('visible'))
        self.assertEqual(self.item('authorizedQuery').property('text'),'')
        self.assertFalse(self.item('authorizeSearch').property('enabled'))
        self.assertFalse(self.bridge.busy)
        with patch.object(self.bridge.service.workflow,'web_search') as search:
            self.item('sendOffline').click()
            self.wait(lambda:self.bridge.current['status']=='reviewed_no_blockers')
            search.assert_not_called()

    def test_new_chat_during_history_load_keeps_history(self):
        job = self.bridge.service.create('Hola')
        self.bridge.service.run(job)
        self.bridge.selectJob(job)
        self.wait(lambda:self.bridge.current['id']==job)
        self.item('chatHistory').click()
        self.wait(lambda:'Turno 1' in self.bridge.inspector['text'])
        self.assertIn('Respuesta de prueba.',self.bridge.inspector['text'])
        self.item('publicSearchConsent').setProperty('checked',True)
        self.item('publicSearchQuery').setProperty('text','Matrices')
        self.bridge.refresh()
        self.bridge.showLog()
        self.item('newChat').click()
        self.wait(lambda:not self.bridge._pending)
        self.assertFalse(self.bridge.current['id'])
        self.assertFalse(self.item('publicSearchConsent').property('checked'))
        self.assertEqual(self.item('publicSearchQuery').property('text'),'')
        self.assertEqual(self.bridge.service.history_index()[0]['id'],job)

    def test_worker_error_preserves_details_and_recovers_ui(self):
        def fail(_):
            raise TimeoutError('timed out')
        self.bridge._launch('diagnostic-test',fail)
        self.wait(lambda:bool(self.bridge.error))
        self.assertIn('reintenta',self.bridge.error)
        self.bridge.showError()
        self.assertIn('TimeoutError',self.bridge.inspector['technical'])
        self.bridge.clearError()
        self.assertFalse(self.bridge.error)

    def test_shutdown_drains_queued_work_without_restart(self):
        self.bridge.refreshNodes()
        self.bridge.refreshHistory()
        self.bridge.shutdown()
        self.app.processEvents()
        self.assertFalse(self.bridge.poll_timer.isActive())
        self.assertFalse(self.bridge.history_timer.isActive())
        self.assertFalse(self.bridge.node_timer.isActive())
        self.assertFalse(self.bridge._pending)
