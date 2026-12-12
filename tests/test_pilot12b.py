"""Conversation snapshots and advisory Python export checks (offline providers)."""
import json
from pathlib import Path
import tempfile
import unittest
import test_pilot09 as p9
from src.desktop.service import DesktopService
from src.registry import Registry, ROOT
from src.tools.artifacts import python_warnings, export


class ConversationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.calls=[]; self.reply='Una matriz es un arreglo de números.'
        def factory(agent,phase,version):
            def generate(profile,system,prompt,schema):
                payload=json.loads(prompt); self.calls.append((agent,payload))
                if agent=='core.planner':
                    plan=p9.plan(['education']); plan['web_policy']=payload['contract']['web_policy']; plan['max_words']=payload['contract']['max_words']; return plan
                if agent=='quality.reviewer': return p9.OK
                return {'deliverable':self.reply, 'evidence_ids':[], 'limitations':[]}
            return p9.Double(generate)
        self.s=DesktopService(self.root,registry=Registry(ROOT),factory=factory)

    def complete(self, request, **kwargs):
        job=self.s.create(request, **kwargs); result=self.s.run(job)
        self.assertEqual(result['status'],'reviewed_no_blockers',result['error']); return job

    def test_followup_passes_previous_answer_to_planner_and_specialist(self):
        first=self.complete('Explícame matrices sin internet')
        self.calls.clear(); second=self.complete('Dame otro ejemplo',continue_from=first)
        result=self.s.workflow.status(second); self.assertEqual(result['request'],'Dame otro ejemplo')
        history=result['options']['conversation']; self.assertEqual(history[0]['job'],first); self.assertIn('matriz',history[0]['answer'])
        self.assertEqual(result['options']['web_policy'],'unspecified')
        planner=next(p for a,p in self.calls if a=='core.planner'); self.assertEqual(planner['conversation_context'],history)
        specialist=next(p for a,p in self.calls if a=='education.tutor'); self.assertEqual(json.loads(specialist['task'])['conversation_context'],history)
        reviewer=next(p for a,p in self.calls if a=='quality.reviewer'); self.assertEqual(json.loads(reviewer['task'])['conversation_context'],history)
        self.assertEqual(self.s.workflow.status(first)['request'],'Explícame matrices sin internet')

    def test_new_topic_does_not_inherit_context(self):
        self.complete('Matrices'); self.calls.clear(); second=self.complete('Cuéntame una historia')
        self.assertNotIn('conversation',self.s.workflow.status(second)['options'])
        self.assertNotIn('conversation_context',self.calls[0][1])

    def test_context_bounded_and_no_implicit_export(self):
        self.reply='A'*4000
        first=self.complete('Matriz '+('x'*1500)); second=self.complete('Ejemplo',continue_from=first)
        third=self.complete('Otro ejemplo',continue_from=second); fourth=self.complete('Más',continue_from=third)
        history=self.s.workflow.status(fourth)['options']['conversation']; self.assertEqual([t['job'] for t in history],[second,third]); self.assertTrue(all(len(t['answer'])<=2800 for t in history))
        self.assertIn('[Contexto anterior abreviado]',history[0]['answer'])
        self.assertFalse(self.s.workflow.status(fourth)['options'].get('pdf',False)); self.assertFalse(self.s.workflow.status(fourth)['options'].get('python_file',False))

    def test_unfinished_or_missing_parent_rejected(self):
        first=self.s.create('Matrices')
        for parent in (first,'a'*32):
            with self.assertRaises(ValueError): self.s.create('Ejemplo',continue_from=parent)

    def test_invalid_context_rejected(self):
        for context in ({},[{'job':'a'*32,'request':'x','answer':'a'*3000}], [{'job':'wrong','request':'x','answer':'y'}]):
            with self.assertRaises(ValueError): self.s.workflow.create('Ejemplo',conversation=context)


class PythonAdvisoryTests(unittest.TestCase):
    def test_warns_on_eval_and_geometry_without_execution(self):
        source='def example(widget, value):\n    widget.grid()\n    widget.pack()\n    return eval(value)\n'
        warnings=python_warnings(source)
        self.assertEqual(len(warnings),2)
        with tempfile.TemporaryDirectory() as td:
            state={'id':'a'*32,'status':'reviewed_no_blockers','request':'Programa','final':{'deliverable':'```python\n'+source+'```','limitations':[],'evidence_ids':[]},'planTasks':[],'sources':[],'elapsedSeconds':1}
            record=export(state,Path(td),'py'); self.assertEqual(record['warnings'],warnings)
            self.assertEqual(Path(record['path']).read_text(),source)

    def test_separate_widgets_do_not_trigger_same_widget_warning(self):
        self.assertEqual(python_warnings('def f(a,b):\n    a.pack()\n    b.grid()\n    return 2+2\n'),[])
