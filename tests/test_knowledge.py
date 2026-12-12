import tempfile
import unittest
from pathlib import Path
from src.storage.knowledge import Knowledge, evidence_packet, chunks
from src.agents.specialist import validate_delivery
from knowledge_cli import demo

class KnowledgeTests(unittest.TestCase):
    def test_persistence_and_dedup(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'k.db'
            with Knowledge(db) as k:
                a=k.ingest('TCP ventana de recepción','RFC ejemplo','local:test')
                self.assertEqual(a,k.ingest('TCP ventana de recepción','RFC ejemplo','local:test'))
            with Knowledge(db) as k:
                self.assertEqual(len(k.list_documents()),1)
                self.assertEqual(k.search('recepcion')[0]['document_id'],a)
    def test_versions(self):
        with Knowledge(':memory:') as k:
            a=k.ingest('TCP anterior','A','local:test'); b=k.ingest('TCP posterior','B','local:test')
            self.assertNotEqual(a,b)
            self.assertEqual(len(k.search('TCP')),2)
            self.assertEqual(len(k.search('TCP',document_id=a)),1)
    def test_offsets(self):
        text=('TCP ventana deslizante.\n'*180)
        with Knowledge(':memory:') as k:
            k.ingest(text,'A','local:a')
            for r in k.search('TCP',30):
                self.assertEqual(r['text'],text[r['start_offset']:r['end_offset']])
                self.assertEqual(k.get(r['id'])['text'],r['text'])
    def test_safe_query(self):
        with Knowledge(':memory:') as k:
            k.ingest('TCP','A','local:a')
            self.assertTrue(k.search('TCP " * ( OR'))
            self.assertEqual(k.search('***'),[])
            self.assertIsNone(k.get('unknown'))
    def test_import(self):
        with tempfile.TemporaryDirectory() as tmp, Knowledge(':memory:') as k:
            p=Path(tmp)/'a.txt'; p.write_text('Congestión TCP',encoding='utf-8-sig')
            k.import_file(p)
            self.assertTrue(k.search('congestion'))
            q=Path(tmp)/'a.pdf'; q.write_bytes(b'no')
            with self.assertRaises(ValueError): k.import_file(q)
    def test_evidence_contract(self):
        with Knowledge(':memory:') as k:
            k.ingest('TCP','A','local:a')
            e=evidence_packet(k.search('TCP')); cid=next(iter(e))
            validate_delivery({'deliverable':'TCP','evidence_ids':[cid],'limitations':[]},e)
            with self.assertRaises(ValueError):
                validate_delivery({'deliverable':'TCP','evidence_ids':['invented'],'limitations':[]},e)
    def test_demo(self):
        r=demo(); self.assertEqual(r['status'],'needs_real_validation')
        self.assertEqual(r['retrieved'][0]['source'],'demo:synthetic')
        self.assertEqual(r['education']['evidence_ids'],r['research']['evidence_ids'])
