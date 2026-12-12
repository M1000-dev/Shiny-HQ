"""Pilot 12 regression tests: local tools and offline doubles, no real inference."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import test_pilot09 as p9
from src.desktop.service import DesktopService
from src.orchestration.dynamic import documentary_retriever
from src.policies.requirements import explicit_contract, forbids_documents, requires_library
from src.registry import Registry, ROOT
from src.tools.artifacts import export, portable_report, wants_pdf
from src.tools.evidence import attachment, public_query, relevant, search_public, NoRelevantEvidence

PDF = importlib.util.find_spec('reportlab') is not None and importlib.util.find_spec('pypdf') is not None
PUBLIC = {'W1':'Matrices\nFuente: https://es.wikipedia.org/?curid=123\nFragmento: introducción\nSHA256: test\nUna matriz es un arreglo rectangular.'}


class EvidenceTests(unittest.TestCase):
    def test_relevance_requires_lexical_anchor(self):
        hit={'title':'RFC 793 TCP', 'text':'Transmission control protocol', 'cosine':.99}
        self.assertFalse(relevant('espacios vectoriales', hit))
        self.assertTrue(relevant('TCP', hit))
        self.assertFalse(relevant('TCP', {**hit,'cosine':.01}))

    def test_retriever_omits_unrelated_ranked_hits(self):
        hits=[{'id':'bad','title':'RFC TCP','text':'Protocolo TCP','cosine':.99},
              {'id':'good','title':'Matrices','text':'Matrices cuadradas','cosine':.8,'source':'local:test','sha256':'test'}]
        with patch('src.orchestration.dynamic.Knowledge'), patch('src.orchestration.dynamic.Hybrid') as hybrid:
            hybrid.return_value.search.return_value={'mode':'hybrid','coverage':{'simulated':False,'pending':0},'hits':hits}
            with patch('src.orchestration.dynamic.Hybrid') as h:
                h.return_value.search.return_value=hybrid.return_value.search.return_value
                router=type('Router',(),{'embeddings':lambda s:None})()
                result=documentary_retriever('unused',router)(['Matrices'],None)
                self.assertEqual(list(result),['E1']);self.assertIn('Fragmento: good',result['E1'])
                with self.assertRaises(NoRelevantEvidence): documentary_retriever('unused',router)(['vectoriales'],None)

    def test_wikipedia_exact_query_and_canonical_urls(self):
        calls=[]
        def get(params):
            calls.append(params)
            return {'query':{'pages':[{'pageid':123,'title':'Matrices','extract':'Matrices y álgebra','fullurl':'http://evil.test/'}, {'pageid':2,'title':'TCP','extract':'Protocolo de red'}]}}
        evidence=search_public('Matrices',get=get)
        self.assertEqual(calls[0]['gsrsearch'],'Matrices')
        self.assertEqual(list(evidence),['W1']);self.assertIn('https://es.wikipedia.org/?curid=123',evidence['W1']);self.assertNotIn('evil.test',evidence['W1'])
        with self.assertRaises(NoRelevantEvidence): search_public('vectoriales',get=get)

    def test_query_rejects_empty_control_and_large(self):
        for value in ('','a\nb','x'*241,None):
            with self.assertRaises(ValueError): public_query(value)

    def test_attachment_retains_hash_not_absolute_path(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'notas.txt';raw='Álgebra privada'.encode();p.write_bytes(raw)
            text=attachment(p)
            self.assertIn(hashlib.sha256(raw).hexdigest(),text);self.assertIn('Álgebra privada',text);self.assertNotIn(td,text)

    def test_attachment_rejects_unsupported_and_binary(self):
        with tempfile.TemporaryDirectory() as td:
            for name,raw in [('a.exe',b'x'),('a.txt',b'\x00'),('b.txt',b'\xff'),('c.txt',b'x'*12001),('d.csv',b'x'*5000001)]:
                p=Path(td)/name;p.write_bytes(raw)
                with self.assertRaises(ValueError): attachment(p)

    def test_restrictions(self):
        for text in ('No busques en internet','No quiero que consultes la web','Sin acceso a internet','No uses Wikipedia','Do not browse the web'):
            with self.subTest(text=text):
                with self.assertRaises(ValueError): explicit_contract(text,web='allowed')
        self.assertTrue(forbids_documents('No consultes la biblioteca'))
        self.assertTrue(requires_library('Explícame TCP usando esto. Consulta mi biblioteca.'))
        self.assertFalse(wants_pdf('No lo quiero en PDF'))
        self.assertTrue(wants_pdf('Explícame matrices y guárdalo en PDF'))

    @unittest.skipUnless(PDF, 'Instala requirements-tools.txt')
    def test_pdf_extract_bounded_and_scanned_rejected(self):
        from reportlab.pdfgen import canvas
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'texto.pdf';c=canvas.Canvas(str(p));c.drawString(40,700,'Matriz cuadrada');c.save()
            self.assertIn('Matriz cuadrada',attachment(p))
            p=Path(td)/'vacio.pdf';c=canvas.Canvas(str(p));c.rect(40,40,30,30);c.save()
            with self.assertRaisesRegex(ValueError,'sin texto'): attachment(p)
            with patch('src.tools.evidence.subprocess.run',side_effect=subprocess.TimeoutExpired('worker',20)):
                with self.assertRaisesRegex(ValueError,'complejo'): attachment(p)


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.queries=[];self.calls=[];self.refuse=False
        def factory(agent,phase,version):
            def generate(profile,system,prompt,schema):
                payload=json.loads(prompt);self.calls.append((agent,payload))
                if agent=='core.planner':
                    return {**p9.plan(),**self.plan_overrides,'web_policy':payload['contract']['web_policy'],'max_words':payload['contract']['max_words']}
                if agent=='quality.reviewer': return p9.OK
                ids=[] if self.refuse else list(payload['evidence'])
                return {'deliverable':'Resultado de prueba '+ ' '.join('['+x+']' for x in ids), 'evidence_ids':ids,'limitations':['Advertencia.','advertencia']}
            return p9.Double(generate)
        def public(query):
            self.queries.append(query);return copy.deepcopy(PUBLIC)
        self.plan_overrides={}
        self.service=DesktopService(self.root,registry=Registry(ROOT),factory=factory,web_search=public)
        self.service.workflow.retrieve=lambda *_: (_ for _ in ()).throw(NoRelevantEvidence('Sin evidencia documental pertinente'))

    def test_no_network_without_explicit_query(self):
        job=self.service.create('Explícame matrices')
        self.assertEqual(self.service.run(job)['status'],'reviewed_no_blockers');self.assertEqual(self.queries,[])
        self.assertEqual(self.service.state(job)['final']['limitations'].count('Advertencia.'),1)
        self.assertNotIn('advertencia',self.service.state(job)['final']['limitations'])

    def test_explicit_query_only_not_private_request(self):
        p=self.root/'private.txt';p.write_text('DATO_PRIVADO',encoding='utf-8')
        job=self.service.create('Explica la información SECRETA',attachment_path=p,web_query='Matrices')
        self.assertEqual(self.queries,[])
        result=self.service.run(job)
        self.assertEqual(result['status'],'reviewed_no_blockers',result['error']);self.assertEqual(self.queries,['Matrices'])
        self.assertEqual(set(result['final']['evidence_ids']),{'A1','W1'})
        self.assertIn('DATO_PRIVADO',result['evidence']['A1']);self.assertEqual(self.service.run(job)['status'],'reviewed_no_blockers');self.assertEqual(len(self.queries),1)
        rec=self.service.export_result(job,'json');report=json.loads(Path(rec['path']).read_text(encoding='utf-8'))
        self.assertEqual(report['status'],'reviewed_no_blockers');self.assertNotIn('DATO_PRIVADO',json.dumps(report));self.assertNotIn(str(self.root),json.dumps(report));self.assertIn('W1',str(report['sources']))

    def test_web_and_attachment_prohibitions(self):
        p=self.root/'notes.txt';p.write_text('datos')
        with self.assertRaises(ValueError): self.service.create('Sin internet',web_query='Matrices')
        with self.assertRaises(ValueError): self.service.create('No consultes documentos',attachment_path=p)
        self.assertEqual(self.queries,[])

    def test_optional_irrelevant_fallback(self):
        self.plan_overrides={'needs_documents':True,'queries':['Matrices']}
        job=self.service.create('Explícame matrices');s=self.service.run(job)
        self.assertEqual(s['status'],'reviewed_no_blockers',s['error']);self.assertEqual(s['evidence'],{})
        self.assertIn('retrieval.irrelevant',[e['event'] for e in s['events']])

    def test_required_sources_never_fallback(self):
        for request,docs in [('Explícame matrices','required'),('Explícame matrices con fuentes','auto'),('Consulta mi biblioteca','auto')]:
            s=self.service.run(self.service.create(request,documents=docs));self.assertEqual(s['status'],'needs_evidence',s['error']);self.assertIsNone(s['final'])

    def test_missing_citations_cannot_be_exported(self):
        self.refuse=True
        job=self.service.create('Explícame matrices',web_query='Matrices')
        s=self.service.run(job);self.assertNotEqual(s['status'],'reviewed_no_blockers')
        with self.assertRaises(ValueError): self.service.export_result(job,'json')

    def test_intermediate_can_avoid_unrelated_citation(self):
        self.plan_overrides=p9.plan(['development','education'])
        old_factory=self.service.workflow.factory
        def factory(agent,phase,version):
            provider=old_factory(agent,phase,version);generate=provider.generate
            def filtered(*args):
                result=generate(*args)
                if agent=='development.programmer' and 'evidence_ids' in result:
                    result['evidence_ids']=[];result['deliverable']='Código sin usar la fuente.'
                return result
            provider.generate=filtered;return provider
        self.service.workflow.factory=factory;self.service.engine.provider_factory=factory;self.service.quality.factory=factory
        job=self.service.create('Prepara una explicación',web_query='Matrices');s=self.service.run(job)
        self.assertEqual(s['status'],'reviewed_no_blockers',s['error'])
        self.assertEqual(s['tasks'][0]['quality']['versions'][-1]['delivery']['evidence_ids'],[])
        self.assertEqual(s['final']['evidence_ids'],['W1'])

    def test_category_citations_required(self):
        p=self.root/'private.txt';p.write_text('datos')
        # A separate service model double intentionally ignores the local attachment.
        old_factory=self.service.workflow.factory
        def factory(agent,phase,version):
            provider=old_factory(agent,phase,version);generate=provider.generate
            def filtered(*args):
                result=generate(*args)
                if 'evidence_ids' in result: result['evidence_ids']=['W1']
                return result
            provider.generate=filtered;return provider
        self.service.workflow.factory=factory;self.service.engine.provider_factory=factory;self.service.quality.factory=factory
        job=self.service.create('Explica los datos',attachment_path=p,web_query='Matrices');s=self.service.run(job)
        self.assertEqual(s['status'],'needs_review',s['error']);self.assertIn('categorías',s['error'])

    @unittest.skipUnless(PDF, 'Instala requirements-tools.txt')
    def test_auto_pdf_real_file_and_idempotent(self):
        from pypdf import PdfReader
        job=self.service.create('Explícame matrices en PDF');s=self.service.run(job)
        self.assertEqual(s['status'],'reviewed_no_blockers',s['error']);a=self.service.state(job)['artifacts'][0]
        path=Path(a['path']);self.assertTrue(path.read_bytes().startswith(b'%PDF'));self.assertIn('Resultado de prueba',PdfReader(path).pages[0].extract_text())
        self.service.run(job);self.assertEqual(self.service.state(job)['artifacts'][0],a)

    def test_export_failure_preserves_answer(self):
        job=self.service.create('Explícame matrices en PDF')
        with patch('src.tools.artifacts.render_pdf',side_effect=ValueError('fallo de prueba')):
            self.assertEqual(self.service.run(job)['status'],'reviewed_no_blockers')
        self.assertIn('error',self.service.state(job)['artifacts'][0]);self.assertTrue(self.service.state(job)['final']['deliverable'])

    def test_portable_report_rejects_fake_and_hides_local_urls(self):
        job=self.service.create('Explica matrices');self.service.run(job);s=self.service.state(job)
        s['sources']=[{'id':'E1','title':'Local','source':'https://private.test/?token=SECRET'}];s['final']['evidence_ids']=['E1']
        report=portable_report(s);self.assertEqual(report['sources'][0]['url'],'')
        s['status']='needs_real_validation'
        with self.assertRaises(ValueError): export(s,self.root,'json')

    def test_old_unfinished_jobs_not_resumed(self):
        job=self.service.create('Explica matrices')
        with self.service.engine.tx() as c:
            options=json.loads(c.execute('SELECT options FROM dynamic_jobs WHERE id=?',(job,)).fetchone()['options']);options['workflow_revision']='old'
            c.execute('UPDATE dynamic_jobs SET options=? WHERE id=?',(json.dumps(options),job))
        self.assertEqual(self.service.state(job)['status'],'queued')
        with self.assertRaisesRegex(ValueError,'versión anterior'): self.service.run(job)

    def test_panel_manifest_and_no_markup_injection(self):
        root=ROOT/'deska'/'shiny-hq';manifest=json.loads((root/'panel.json').read_text())
        self.assertTrue((root/manifest['contributes']['panel']['entry']).is_file());self.assertEqual(manifest['permissions'],['clipboard-write'])
        js=(root/'app.js').read_text();self.assertNotIn('innerHTML',js);self.assertNotIn('fetch(',js)

if __name__=='__main__': unittest.main()
