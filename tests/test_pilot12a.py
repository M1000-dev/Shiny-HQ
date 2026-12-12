"""Pilot 12A: safe Python artifacts and UI read-path regressions (no real inference)."""
import json
from pathlib import Path
import tempfile
import sqlite3
import unittest
import test_pilot09 as p9
from src.desktop.service import DesktopService
from src.desktop.state import compact_view, needs_periodic_snapshot
from src.policies.requirements import declines_more_help
from src.registry import Registry, ROOT
from src.tools.artifacts import wants_python, python_source, export


class ExportTests(unittest.TestCase):
    def test_explicit_file_intent_and_negation(self):
        for text in ('Crea un archivo .py', 'Dame un archivo Python', 'Hazme un ajedrez en un archivo de Python', 'No ejecutes el código; entrégalo en un archivo .py'):
            with self.subTest(text=text): self.assertTrue(wants_python(text))
        for text in ('Analiza un archivo Python', 'Explícame Python', 'No generes un archivo .py', 'Sin crear un archivo .py'):
            with self.subTest(text=text): self.assertFalse(wants_python(text))

    def test_one_complete_block_and_syntax(self):
        self.assertEqual(python_source('Aquí tienes:\n```python\nprint(42)\n```\nExplicación.'), 'print(42)\n')
        for invalid in ('Sin código', '```python\nprint(42)', '```python\nif :\n```', '```python\nprint(1)\n```\n```python\nprint(2)\n```'):
            with self.subTest(text=invalid):
                with self.assertRaises(ValueError): python_source(invalid)

    def test_export_does_not_execute(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); sentinel=root/'must_not_exist.txt'
            text='```python\nfrom pathlib import Path\nPath('+repr(str(sentinel))+').write_text("executed")\n```'
            state={'id':'a'*32,'status':'reviewed_no_blockers','request':'Programa de prueba','final':{'deliverable':text,'limitations':[],'evidence_ids':[]},'planTasks':[],'sources':[],'elapsedSeconds':1}
            a=export(state,root,'py'); b=export(state,root,'py')
            self.assertNotEqual(a['path'],b['path']); self.assertFalse(sentinel.exists())
            self.assertTrue(Path(a['path']).is_relative_to(root/'outputs'/'shiny'))
            self.assertTrue(Path(a['path']).read_text().startswith('from pathlib'))
            state['status']='failed'
            with self.assertRaises(ValueError): export(state,root,'py')


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.root=Path(self.tmp.name)
        self.systems=[]; self.invalid=False
        def factory(agent,phase,version):
            def generate(profile,system,prompt,schema):
                self.systems.append((agent,system,json.loads(prompt)))
                if agent=='core.planner': return p9.plan(['development'])
                if agent=='quality.reviewer': return p9.OK
                return {'deliverable':'```python\nprint(42)\n```' if not self.invalid else 'Programa sin bloque válido.', 'evidence_ids':[], 'limitations':[]}
            return p9.Double(generate)
        self.s=DesktopService(self.root,registry=Registry(ROOT),factory=factory)

    def test_auto_python_and_idempotence(self):
        job=self.s.create('Crea un archivo .py'); result=self.s.run(job)
        self.assertEqual(result['status'],'reviewed_no_blockers',result['error'])
        self.assertTrue(result['options']['python_file'])
        record=self.s.state(job)['artifacts'][0]
        self.assertEqual(Path(record['path']).read_text(),'print(42)\n')
        self.s.run(job); self.assertEqual(self.s.state(job)['artifacts'][0],record)
        self.assertIn('único archivo Python',self.systems[0][1])
        task=next(payload['task'] for agent,_,payload in self.systems if agent=='development.programmer')
        self.assertIn('python_export_instruction',task)

    def test_export_error_preserves_reviewed_answer(self):
        self.invalid=True; job=self.s.create('Crea un archivo .py'); state=self.s.run(job)
        self.assertEqual(state['status'],'reviewed_no_blockers')
        self.assertIn('error',self.s.state(job)['artifacts'][0]);self.assertIsNotNone(state['final'])
        self.assertFalse(list(self.root.glob('outputs/shiny/*.py')))

    def test_history_metadata_only_and_lazy_result(self):
        job=self.s.create('Programa de prueba'); self.s.run(job)
        record=self.s.history_index()[0]
        self.assertEqual(record['id'],job); self.assertTrue(record['hasFinal']);self.assertNotIn('final',record)
        self.assertEqual(self.s.final_result(job),self.s.state(job)['final'])
        self.assertFalse(self.s.state(job)['artifacts'])

    def test_read_transactions_enforce_no_write(self):
        for store in (self.s.engine,self.s.quality):
            with self.assertRaises(sqlite3.OperationalError):
                with store.tx(read_only=True) as c: c.execute('CREATE TABLE should_not_exist(x)')

    def test_compact_view_keeps_full_state_available(self):
        job=self.s.create('Programa de prueba'); self.s.run(job); state=self.s.state(job)
        view=compact_view(state)
        self.assertEqual(view['final'],state['final']); self.assertEqual(view['versionCount'],len(state['versions']))
        for field in ('tasks','events','timeline','activity','versions','evidence','options','sources'):
            self.assertNotIn(field,view)
        self.assertTrue(state['tasks']); self.assertTrue(state['timeline'])
        self.assertFalse(needs_periodic_snapshot(job,state)); self.assertTrue(needs_periodic_snapshot(job,{**state,'status':'running'}))
        self.assertTrue(needs_periodic_snapshot('new',state))

    def test_decline_does_not_confuse_yes_no_clarification(self):
        for text in ('No, gracias','No necesito nada más','Eso es todo','Adiós'):
            self.assertTrue(declines_more_help(text))
        for text in ('No','No uses internet','No, prefiero Python'):
            self.assertFalse(declines_more_help(text))
        job=self.s.create('No, gracias'); self.s.run(job)
        self.assertIn('declina ayuda adicional',self.systems[0][1]);self.assertTrue(any('sin añadir preguntas de seguimiento' in system for _,system,_ in self.systems))

if __name__=='__main__': unittest.main()
