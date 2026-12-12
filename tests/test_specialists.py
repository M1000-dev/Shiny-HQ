import unittest
from src.registry import Registry
from src.providers.mock import MockProvider
from src.agents.specialist import Specialist, validate_delivery, validate_review
from src.agents.specialist_demo import demo

class SpecialistTests(unittest.TestCase):
    def setUp(self):
        self.r=Registry()
        self.e={'E1':'Evidence'}
        self.answer={'deliverable':'Dos palabras','evidence_ids':['E1'],'limitations':[]}
    def test_all_prompts(self):
        for key in self.r.agents:
            self.assertTrue(self.r.prompt(key).strip(),key)
    def test_delivery(self):
        s=Specialist(self.r,MockProvider([self.answer]))
        self.assertEqual(s.run('education.tutor','Explica',evidence=self.e,max_words=2),self.answer)
    def test_word_count(self):
        with self.assertRaises(ValueError): validate_delivery(self.answer,self.e,1)
    def test_unknown_evidence(self):
        with self.assertRaises(ValueError): validate_delivery(self.answer,{})
    def test_extra_fields(self):
        with self.assertRaises(ValueError): validate_delivery({**self.answer,'approved':True},self.e)
    def test_factual_without_evidence(self):
        with self.assertRaises(ValueError): validate_review({'findings':[{'type':'factual','detail':'Error','evidence_ids':[]}]},self.e)
    def test_unverified(self):
        self.assertEqual(len(validate_review({'findings':[{'type':'unverified','detail':'Duda','evidence_ids':[]}]},self.e)['findings']),1)
    def test_review_no_approval(self):
        with self.assertRaises(ValueError): validate_review({'findings':[],'approved':True},self.e)
    def test_demo(self):
        result=demo(self.r)
        self.assertEqual(result['status'],'needs_real_validation')
        self.assertEqual(result['review'],{'findings':[]})
    def test_tools_unavailable(self):
        import json
        class Capture:
            def generate(inner,profile,system,prompt,schema):
                self.assertEqual(json.loads(prompt)['contract']['tools_available'],[])
                return self.answer
        Specialist(self.r,Capture()).run('research.researcher','Investiga',evidence=self.e,web='allowed')
