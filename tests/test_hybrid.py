import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from src.storage.knowledge import Knowledge
from src.storage.hybrid import Hybrid
from src.providers.embeddings import OllamaEmbeddings
from hybrid_cli import MockEmbeddings, demo

class FakeTransport(MockEmbeddings):
    # Test double only, never exposed in CLI. Exercises on-disk resume.
    simulated=False
    key='test-only:transport'

class HybridTests(unittest.TestCase):
    def test_demo(self):
        r=demo(); self.assertEqual(r['mode'],'mock'); self.assertEqual(r['hits'][0]['title'],'Synthetic TCP')
        self.assertIsNone(r['hits'][0]['lexical_rank'])
    def test_incremental_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'test.db'
            with Knowledge(db) as k:
                k.ingest('TCP window\n'*400,'A','test:a'); h=Hybrid(k,FakeTransport())
                before=h.index(batch=1,max_batches=1); self.assertEqual(before['indexed'],1); self.assertGreater(before['pending'],0)
            with Knowledge(db) as k:
                h=Hybrid(k,FakeTransport()); self.assertEqual(h.status(),before)
                self.assertEqual(h.index()['pending'],0); self.assertEqual(h.index(),h.status())
    def test_document_and_neighbors(self):
        with Knowledge(':memory:') as k:
            a=k.ingest('TCP window\n'*400,'A','test:a'); k.ingest('TCP window','B','test:b')
            h=Hybrid(k,MockEmbeddings()); h.index(a); r=h.search('window',1,a,1)
            self.assertTrue(r['hits'][0]['neighbor_ids']); self.assertTrue(all(x['document_id']==a for x in r['evidence']))
            self.assertEqual(len({x['id'] for x in r['evidence']}),len(r['evidence']))
            for x in r['evidence']: self.assertEqual(x,k.get(x['id']))
    def test_incomplete_and_new_document(self):
        with Knowledge(':memory:') as k:
            k.ingest('window','A','test:a'); h=Hybrid(k,MockEmbeddings())
            with self.assertRaises(ValueError): h.search('window')
            h.index(); k.ingest('plant','B','test:b')
            with self.assertRaises(ValueError): h.search('window')
    def test_mock_not_persistent(self):
        with tempfile.TemporaryDirectory() as tmp, Knowledge(Path(tmp)/'test.db') as k:
            with self.assertRaises(ValueError): Hybrid(k,MockEmbeddings())
    def test_bad_batch_atomic(self):
        class Bad(MockEmbeddings):
            def embed(self,texts,**kw): return [[0.,0.] for t in texts]
        with Knowledge(':memory:') as k:
            k.ingest('window','A','test:a'); h=Hybrid(k,Bad())
            with self.assertRaises(ValueError): h.index()
            self.assertEqual(h.status()['indexed'],0)
    def test_model_keys_separate(self):
        class Other(MockEmbeddings): key='mock:other'
        with Knowledge(':memory:') as k:
            k.ingest('window','A','test:a'); Hybrid(k,MockEmbeddings()).index()
            self.assertEqual(Hybrid(k,Other()).status()['indexed'],0)
    def test_http_contract(self):
        requests=[]
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*a): pass
            def send_json(self,obj):
                b=json.dumps(obj).encode(); self.send_response(200); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
            def do_GET(self): self.send_json({'models':[{'name':'qwen3-embedding:4b','digest':'test-digest'}]})
            def do_POST(self):
                body=json.loads(self.rfile.read(int(self.headers['Content-Length']))); requests.append((self.path,body)); self.send_json({'embeddings':[[1.,0.] for _ in body['input']]})
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        t=threading.Thread(target=server.serve_forever,daemon=True); t.start()
        try:
            p=OllamaEmbeddings(f'http://127.0.0.1:{server.server_port}')
            self.assertEqual(p.embed(['document']),[[1.,0.]])
            p.embed(['query'],query=True)
            self.assertEqual(requests[0][0],'/api/embed'); self.assertIs(requests[0][1]['truncate'],False)
            self.assertEqual(requests[0][1]['input'],['document']); self.assertTrue(requests[1][1]['input'][0].startswith('Instruct:'))
        finally: server.shutdown(); server.server_close(); t.join()
    def test_external_url_rejected(self):
        with self.assertRaises(ValueError): OllamaEmbeddings('https://example.com')
