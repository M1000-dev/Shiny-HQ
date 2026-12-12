import unittest
from src.registry import Registry
from src.agents.core.service import Core
from src.providers.mock import MockProvider
from src.policies.engine import can_use

class Tests(unittest.TestCase):
    def setUp(self):
        self.r=Registry(); self.p={'mode':'multiagent','steps':[{'area':'research','depends_on':[]},{'area':'education','depends_on':[1]}],'max_words':200,'web_policy':'forbidden'}
    def core(self,p): return Core(self.r,MockProvider([p]))
    def test_registry(self): self.assertEqual(len(self.r.departments),10); self.assertFalse(self.r.nodes['SHINY-02']['enabled'])
    def test_route(self): self.assertEqual(self.core({'area':'development'}).route('Python')['area'],'development')
    def test_route_invalid(self):
        with self.assertRaises(ValueError): self.core({'area':'unknown'}).route('x')
    def test_plan(self): self.assertEqual(self.core(self.p).plan('x',web='forbidden',max_words=200),self.p)
    def test_cycle(self):
        self.p['steps'][0]['depends_on']=[2]
        with self.assertRaises(ValueError): self.core(self.p).plan('x',web='forbidden',max_words=200)
    def test_permission_loss(self):
        self.p['web_policy']='unspecified'
        with self.assertRaises(ValueError): self.core(self.p).plan('x',web='forbidden',max_words=200)
    def test_word_limit(self):
        self.p['max_words']=0
        with self.assertRaises(ValueError): self.core(self.p).plan('x',web='forbidden',max_words=200)
    def test_tools(self):
        self.assertFalse(can_use('web',self.r.permissions,web='allowed'))
        self.assertFalse(can_use('web',{'web':True},web='forbidden'))
        self.assertFalse(can_use('execute_code',{'execute_code':True}))
