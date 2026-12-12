"""Presentation regressions and bounded coordinator profile, no live inference."""
import io
import json
import unittest
from unittest.mock import patch, MagicMock
from src.desktop.state import project, timeline, version_summary, friendly_error, status_label
from src.providers.ollama import OllamaProvider
from src.registry import Registry
from test_pilot10 import empty_job, event

class PresentationTests(unittest.TestCase):
    def test_activity_hides_low_level_events_but_keeps_raw(self):
        s = empty_job('running')
        s['events'] = [event('planning.started', 1, {'model':'test'}, 1), event('provider.selected', 2, {'agent':'core.planner'}, 2)]
        p = project(s)
        self.assertEqual(len(p['timeline']), 2)
        self.assertEqual(len(p['activity']), 1)
        self.assertIn('organizando', p['activity'][0]['summary'])
        self.assertEqual(p['activity'][0]['department'], 'Core')
        self.assertEqual(p['timeline'][1]['payload'], {'agent':'core.planner'})

    def test_review_names_actual_department_and_robot_states(self):
        s = empty_job('running')
        s['plan'] = {'mode':'specialized','steps':[{'area':'development','objective':'Código','depends_on':[]}]}
        s['tasks'] = [{'execution': {'id':'job:1','status':'executed','tasks':[{'agent':'development.programmer'}],'events':[]},
                       'quality': {'id':'job:1','status':'running','agent':'development.programmer','events':[event('inference.started',1,{'phase':'review','agent':'quality.reviewer'})],'versions':[],'findings':[]}}]
        p = project(s)
        self.assertEqual(p['departmentStates']['quality'],'reviewing')
        self.assertEqual(p['departmentStates']['development'],'awaiting_review')
        self.assertIn('Development',p['activityMessage'])
        self.assertIn('Development',p['activity'][0]['summary'])
        s['tasks'][0]['quality']['events'].append(event('inference.started',2,{'phase':'draft','agent':'development.programmer'},2))
        p = project(s)
        self.assertEqual(p['departmentStates']['development'],'correcting')
        self.assertIn('corrigiendo',p['activityMessage'])

    def test_no_fake_review_completion(self):
        s = empty_job('failed'); s['error'] = 'ValueError: Inferencia incompleta o truncada'
        s['events'] = [event('workflow.state',2,{'status':'failed','error':s['error']})]
        p = project(s)
        self.assertEqual(p['completedTasks'],0)
        self.assertIn('incompleta',p['friendlyError'])
        self.assertEqual(p['activity'][0]['tone'],'error')
        self.assertNotIn('ValueError',p['activity'][0]['summary'])
        self.assertEqual(p['error'],s['error'])

    def test_retrieval_does_not_claim_verified_sources(self):
        s = empty_job('running'); s['events'] = [event('retrieval.finished',1,{'evidence_ids':['E1','E2']})]
        p = project(s)
        self.assertIn('2 fragmentos',p['activity'][0]['summary'])
        self.assertIn('pertinencia',p['activity'][0]['summary'])
        self.assertEqual(p['departmentStates']['knowledge'],'completed')

    def test_version_display_has_findings_not_json(self):
        v={'delivery':{'deliverable':'Texto','limitations':['Sin fuentes']},'review':{'findings':[{'detail':'Revisar el ejemplo.'}]}}
        result=version_summary(v)
        self.assertIn('Revisar el ejemplo.',result)
        self.assertNotIn('findings',result)
        self.assertIn('Revisión pendiente',version_summary({'delivery':{'deliverable':'Texto'},'review':None}))

    def test_profiles_have_bounded_larger_context(self):
        r=Registry(); c=r.profile('core.coordinator')['options']; q=r.profile('quality.reviewer')['options']
        self.assertEqual((c['num_ctx'],c['num_predict']),(8192,3072))
        self.assertEqual(q['num_ctx'],8192)

    @patch('src.providers.ollama.build_opener')
    def test_truncation_diagnostic_never_accepts_partial(self, opener):
        result={'done':True,'done_reason':'length','eval_count':3072,'prompt_eval_count':4000,'response':'{"deliverable":"partial"}'}
        response=opener.return_value.open.return_value.__enter__.return_value
        response.read.return_value=json.dumps(result).encode()
        profile={'name':'test','options':{'num_ctx':8192,'num_predict':3072},'think':False}
        with self.assertRaisesRegex(ValueError,r'motivo: length.*eval_count=3072'):
            OllamaProvider('http://127.0.0.1:11434').generate(profile,'','',{})

if __name__ == '__main__': unittest.main()
