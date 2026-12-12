"""Offline regression tests for adaptive inference; no remote GPU or real jobs."""
import copy
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from src.registry import Registry, ROOT
from src.providers.budget import initial, expand
from src.providers.ollama import OllamaProvider
from src.agents.core.service import Core
from src.agents.specialist import DELIVERY
from src.policies.requirements import explicit_contract
from src.desktop.service import DesktopService
from src.desktop.state import project
from test_pilot10 import empty_job, event
from test_pilot09 import plan

D = {'deliverable':'Respuesta completa','evidence_ids':[],'limitations':[]}


def payload(task, words=0):
    return json.dumps({'task':task,'contract':{'max_words':words}}, ensure_ascii=False)


def response(reason='stop', value=D, count=1200):
    return {'done':True,'done_reason':reason,'response':json.dumps(value),
            'prompt_eval_count':400,'eval_count':count,'eval_duration':1000000000}


class BudgetTests(unittest.TestCase):
    def setUp(self): self.r=Registry()

    def budget(self,agent,text,words=0):
        p=self.r.profile(agent)
        return initial(p,self.r.prompt(agent),payload(text,words),DELIVERY)

    def test_simple_request_uses_small_budget(self):
        options,think,estimate=self.budget('core.assistant','Hola')
        self.assertFalse(think)
        self.assertLessEqual(options['num_ctx'],8192)
        self.assertLessEqual(estimate+options['num_predict']+256,options['num_ctx'])

    def test_complex_security_and_quality_enable_compatible_thinking(self):
        for agent in ('security.auditor','quality.reviewer','core.planner'):
            opt,think,est=self.budget(agent,'Analiza un sistema complejo de autenticación paso a paso')
            self.assertTrue(think)
            self.assertGreater(opt['num_predict'],2048)
            self.assertLessEqual(opt['num_ctx'],16384)
            self.assertLessEqual(est+opt['num_predict']+256,opt['num_ctx'])

    def test_named_levels_and_native_coder(self):
        self.assertEqual(self.budget('data.analyst','Analiza este problema')[1],'medium')
        self.assertEqual(self.budget('data.analyst','Realiza un análisis exhaustivo y detallado')[1],'high')
        self.assertFalse(self.budget('development.programmer','Crea un sistema completo en Python')[1])

    def test_fixed_mode_does_not_change_options_or_retry(self):
        p=self.r.profile('core.coordinator');p['inference_policy']['mode']='fixed'
        opt,think,est=initial(p,'','',{})
        self.assertEqual(opt,p['options']);self.assertIsNone(est)
        self.assertIsNone(expand(p,opt,est,response('length')))

    def test_user_word_limit_above_old_600(self):
        self.assertEqual(explicit_contract('Máximo de 1200 palabras')['max_words'],1200)
        opt,_,_=self.budget('core.assistant','Escribe un informe',1200)
        self.assertGreaterEqual(opt['num_predict'],3500)

    def test_input_never_silently_cropped_and_policy_immutable(self):
        p=self.r.profile('core.coordinator'); before=copy.deepcopy(p)
        with self.assertRaisesRegex(ValueError,'Contexto estimado insuficiente'):
            initial(p,'', 'x'*100000, DELIVERY)
        self.assertEqual(p,before)
        self.assertEqual(self.r.profile('core.coordinator'),before)

    def test_explicit_fast_preserves_long_answer_budget(self):
        p=self.r.profile('core.coordinator');p['inference_policy']['mode']='fast'
        o,t,_=initial(p,'',payload('Informe detallado y completo',1500),DELIVERY)
        self.assertFalse(t);self.assertGreaterEqual(o['num_predict'],4096)

    def test_natural_planner_uses_document_policy_and_no_artificial_departments(self):
        seen={}
        class Provider:
            def generate(self,profile,system,prompt,schema):
                seen.update(system=system,payload=json.loads(prompt))
                return plan()
        self.assertEqual(Core(self.r,Provider()).plan_dynamic('hola que puedes hacer',documents='off')['mode'],'direct')
        self.assertEqual(seen['payload']['request'],'hola que puedes hacer')
        self.assertEqual(seen['payload']['contract']['documents'],'off')
        self.assertIn('sin exigir que el',seen['system'])


class RecoveryTests(unittest.TestCase):
    def setUp(self): self.p=Registry().profile('core.assistant')
    def simulate(self, responses):
        calls=[]; events=[]
        provider=OllamaProvider('http://127.0.0.1:11434')
        provider.node_id='SHINY-01'
        provider.on_inference=lambda name,payload: events.append((name,payload))
        def fake(req,timeout):
            calls.append((json.loads(req.data),timeout))
            return io.BytesIO(json.dumps(responses.pop(0)).encode())
        return provider,calls,events,fake

    def test_length_retries_once_with_more_resources_and_original_input(self):
        provider,calls,events,fake=self.simulate([response('length',{'partial':True}),response()])
        text=payload('Hola')
        with patch('src.providers.ollama.build_opener') as opener:
            opener.return_value.open.side_effect=fake
            result=provider.generate(self.p,'Sistema',text,DELIVERY)
        self.assertEqual(result,D);self.assertEqual(len(calls),2)
        self.assertEqual(calls[0][0]['prompt'],calls[1][0]['prompt'])
        self.assertEqual(calls[0][0]['format'],calls[1][0]['format'])
        self.assertGreater(calls[1][0]['options']['num_predict'],calls[0][0]['options']['num_predict'])
        self.assertEqual([e[0] for e in events],['inference.budget','inference.metrics','inference.retry','inference.budget','inference.metrics'])
        self.assertTrue(all('thinking' not in e[1] and 'response' not in e[1] for e in events))

    def test_second_length_is_failure_never_partial_or_unbounded(self):
        provider,calls,events,fake=self.simulate([response('length'),response('length')])
        with patch('src.providers.ollama.build_opener') as opener:
            opener.return_value.open.side_effect=fake
            with self.assertRaisesRegex(ValueError,'Inferencia incompleta o truncada'):
                provider.generate(self.p,'',payload('hola'),DELIVERY)
        self.assertEqual(len(calls),2)

    def test_other_failures_do_not_retry(self):
        provider,calls,events,fake=self.simulate([response('load')])
        with patch('src.providers.ollama.build_opener') as opener:
            opener.return_value.open.side_effect=fake
            with self.assertRaises(ValueError):provider.generate(self.p,'',payload('hola'),DELIVERY)
        self.assertEqual(len(calls),1)

    def test_invalid_json_still_fails_closed(self):
        res=response();res['response']='{"deliverable":'
        provider,calls,events,fake=self.simulate([res])
        with patch('src.providers.ollama.build_opener') as opener:
            opener.return_value.open.side_effect=fake
            with self.assertRaises(json.JSONDecodeError):provider.generate(self.p,'',payload('hola'),DELIVERY)
        self.assertEqual(len(calls),1)

    def test_actual_provider_retries_and_persists_metrics_in_workflow(self):
        r=Registry()
        with tempfile.TemporaryDirectory() as temp:
            d=Path(temp)
            def factory(*_):
                p=OllamaProvider('http://127.0.0.1:11434');p.node_id='SHINY-01';return p
            service=DesktopService(jobs=d/'jobs.db',quality=d/'quality.db',knowledge=d/'knowledge.db',registry=r,factory=factory)
            calls=[]
            def fake(req,timeout):
                p=json.loads(req.data); calls.append(p)
                props=p['format']['properties']
                if 'mode' in props: value=plan()
                elif 'findings' in props: value={'findings':[]}
                else:
                    value=D
                    if sum('deliverable' in x['format']['properties'] for x in calls)==1:
                        return io.BytesIO(json.dumps(response('length',{'partial':True})).encode())
                return io.BytesIO(json.dumps(response(value=value)).encode())
            with patch('src.providers.ollama.build_opener') as opener:
                opener.return_value.open.side_effect=fake
                job=service.create('hola'); raw=service.run(job)
            self.assertEqual(raw['status'],'reviewed_no_blockers')
            self.assertEqual(raw['final']['deliverable'],D['deliverable'])
            view=service.state(job)
            self.assertEqual(sum(e['event']=='inference.retry' for e in view['timeline']),1)
            self.assertEqual(sum(e['event']=='inference.metrics' for e in view['timeline']),4)
            self.assertTrue(any(e['event']=='inference.retry' and 'reintentando' in e['summary'] for e in view['activity']))
            self.assertEqual(len(raw['tasks'][0]['quality']['versions']),1)


class ConfigurationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        shutil.copytree(ROOT/'config',self.root/'config')
        shutil.copytree(ROOT/'src'/'prompts',self.root/'src'/'prompts')
        self.r=Registry(self.root)

    def test_configure_profile_persists_and_keeps_other_profiles_and_nodes(self):
        other=self.r.profile('core.planner');nodes=(self.root/'config/nodes.json').read_bytes()
        old=self.r.profile('education.tutor')
        p=self.r.update_agent('education.tutor',model='oss',mode='deep',ceiling=16384,temperature=.3)
        self.assertEqual(p['name'],'gpt-oss:20b')
        self.assertEqual(p['think'],'low')
        self.assertEqual(initial(p,'',payload('explica'),DELIVERY)[1],'high')
        self.assertEqual(Registry(self.root).profile('education.tutor'),p)
        self.assertNotEqual(old,p);self.assertEqual(self.r.profile('core.planner'),other)
        self.assertEqual((self.root/'config/nodes.json').read_bytes(),nodes)

    def test_invalid_or_external_changes_do_not_overwrite(self):
        f=self.root/'config/agents.json'; before=f.read_bytes()
        for kw in [dict(model='embedding',mode='auto',ceiling=16384,temperature=.2),dict(model='gemma',mode='bad',ceiling=16384,temperature=.2),dict(model='gemma',mode='auto',ceiling=4096,temperature=.2)]:
            with self.assertRaises(ValueError):self.r.update_agent('core.coordinator',**kw)
            self.assertEqual(f.read_bytes(),before)
        data=json.loads(before);data['core.assistant']['options']['temperature']=.7
        f.write_text(json.dumps(data),encoding='utf-8');external=f.read_bytes()
        with self.assertRaisesRegex(ValueError,'fuera de Shiny'):
            self.r.update_agent('core.coordinator',model='gemma',mode='deep',ceiling=16384,temperature=.2)
        self.assertEqual(f.read_bytes(),external)

    def test_running_work_blocks_edits_and_queued_snapshot_is_protected(self):
        service=DesktopService(root=self.root,registry=self.r,factory=lambda *_:None)
        job=service.create('hola')
        with service.engine.tx() as c:c.execute("UPDATE dynamic_jobs SET status='running' WHERE id=?",(job,))
        with self.assertRaisesRegex(ValueError,'en ejecución'):
            service.update_profile('core.planner','qwen36','deep',16384,.2)
        with service.engine.tx() as c:c.execute("UPDATE dynamic_jobs SET status='queued' WHERE id=?",(job,))
        service.update_profile('core.planner','qwen36','deep',16384,.2)
        self.assertEqual(service.run(job)['status'],'planning_failed')
        self.assertIn('Perfil o prompt cambió',service.workflow.status(job)['error'])


if __name__=='__main__':unittest.main()
