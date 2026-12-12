"""Regression tests for read-only event details and contextual model cards."""
import json
import unittest
from src.desktop.details import event_detail, robot_card, plan_detail
from src.desktop.state import project
from test_pilot10 import empty_job, event


def example():
    s = empty_job('running')
    plan = {'mode':'multiagent','steps':[{'area':'development','objective':'Escribir código','depends_on':[]},{'area':'security','objective':'Analizar código','depends_on':[1]}], 'needs_documents':False,'queries':[],'requirements':['No ejecutar'], 'max_words':0}
    s['plan'] = plan
    s['options'] = {'documents':'off'}
    s['events'] = [event('planning.started',1,{'model':'planner','node':'one'}),event('plan.validated',2,{'plan':plan},2)]
    first={'deliverable':'Borrador original','limitations':['Sin prueba'],'evidence_ids':[]}
    later={'deliverable':'Corrección posterior','limitations':[],'evidence_ids':[]}
    findings={'findings':[{'type':'requirement','detail':'Falta ejemplo'}]}
    s['tasks']=[{'execution':{'id':'job:1','request':json.dumps({'objective':'Escribir código','dependencies':[]}), 'status':'executed','tasks':[{'agent':'development.programmer','result':first}], 'attempts':[{'attempt':1,'status':'done','result':first}], 'events':[event('task.started',3,{'agent':'development.programmer'},1),event('provider.selected',4,{'agent':'development.programmer','model':'coder','node':'two'},2),event('task.finished',5,{'attempt':1},3)]}, 'quality':{'id':'job:1','status':'reviewed_no_blockers','agent':'development.programmer','versions':[{'version':1,'delivery':first,'review':findings,'created':'t'},{'version':2,'delivery':later,'review':{'findings':[]},'created':'t2'}], 'findings':[], 'events':[event('inference.started',6,{'phase':'review','version':1,'agent':'quality.reviewer'},1),event('review.recorded',7,{'version':1},2),event('inference.started',8,{'phase':'draft','version':2,'agent':'development.programmer'},3),event('version.created',9,{'version':2},4),event('review.recorded',10,{'version':2},5)]}}]
    s['events'].append(event('task.reviewed',11,{'step':1,'child':'job:1','versions':2,'status':'reviewed_no_blockers'},3))
    return project(s)


class DetailsTests(unittest.TestCase):
    def get(self, s, name, version=None):
        return next(e for e in s['timeline'] if e['event']==name and (version is None or e['payload'].get('version')==version))

    def test_plan_includes_all_steps_dependencies_and_constraints(self):
        s=example(); title,text=event_detail(s,self.get(s,'plan.validated'))
        self.assertEqual(title,'Plan de trabajo de Core')
        for part in ('Escribir código','Analizar código','Recibe de: Development','3. Core','Quality','No ejecutar','Deshabilitados','planner'):
            self.assertIn(part,text)

    def test_planning_start_does_not_display_future_plan(self):
        s=example(); _,text=event_detail(s,self.get(s,'planning.started'))
        self.assertIn('todavía no hay un plan validado',text)
        self.assertNotIn('Analizar código',text)

    def test_draft_detail_does_not_show_later_correction(self):
        s=example(); _,text=event_detail(s,self.get(s,'task.finished'))
        self.assertIn('Borrador original',text);self.assertIn('coder',text);self.assertIn('two',text)
        self.assertNotIn('Corrección posterior',text);self.assertNotIn('Falta ejemplo',text)

    def test_review_start_does_not_reveal_future_review(self):
        s=example(); _,text=event_detail(s,self.get(s,'inference.started',1))
        self.assertIn('Borrador original',text);self.assertNotIn('Falta ejemplo',text)

    def test_correction_and_review_are_version_specific(self):
        s=example(); _,text=event_detail(s,self.get(s,'version.created',2))
        self.assertIn('Corrección posterior',text);self.assertIn('Borrador original',text);self.assertIn('Falta ejemplo',text)
        _,text=event_detail(s,self.get(s,'task.reviewed'))
        self.assertIn('Corrección posterior',text);self.assertNotIn('Falta ejemplo',text)

    def test_only_blocking_review_is_shown_as_separate_activity(self):
        s=example(); rows=[e for e in s['activity'] if e['event']=='review.recorded']
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]['payload']['version'],1)
        self.assertEqual(rows[0]['tone'],'warning')
        self.assertIn('Falta ejemplo',event_detail(s,rows[0])[1])

    def test_robot_uses_recorded_model_not_current_configuration(self):
        s=example(); cat={'departments':[{'id':'development','agents':[{'model':'new-config'}]}]}
        card=robot_card('development',s,cat)
        self.assertEqual(card['model'],'coder');self.assertEqual(card['node'],'two')
        self.assertIn('registrado',card['modelLabel'])
        idle=robot_card('development',empty_job(),cat)
        self.assertEqual(idle['model'],'new-config');self.assertEqual(idle['node'],'Sin servidor registrado')

    def test_clarification_has_no_fabricated_execution(self):
        text=plan_detail({'mode':'clarify','steps':[],'clarification':'¿Qué documento?'},empty_job())
        self.assertIn('¿Qué documento?',text);self.assertNotIn('Quality revisará',text)

if __name__=='__main__':unittest.main()
