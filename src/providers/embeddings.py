"""Explicit remote embeddings through a configured loopback SSH tunnel."""
import json
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

class OllamaEmbeddings:
    simulated = False
    def __init__(self, url, model='qwen3-embedding:4b', timeout=180):
        u = urlsplit(url)
        if u.scheme != 'http' or u.hostname not in ('127.0.0.1','::1','localhost') or u.username or u.password or u.path not in ('','/') or u.query or u.fragment:
            raise ValueError('Se requiere un endpoint HTTP local (tunel SSH)')
        self.url=url.rstrip('/'); self.model=model; self.timeout=timeout
        self.opener=build_opener(ProxyHandler({}), NoRedirect())
        self.digest=self.current_digest()
        self.key=f'ollama:{model}:{self.digest}:query-instruct-v1'
    def request(self, path, payload=None):
        req=Request(self.url+path, data=None if payload is None else json.dumps(payload).encode('utf-8'), headers={'Content-Type':'application/json'})
        with self.opener.open(req,timeout=self.timeout) as r:
            return json.load(r)
    def current_digest(self):
        for m in self.request('/api/tags')['models']:
            if self.model in (m.get('name'),m.get('model')) and m.get('digest'):
                return m['digest']
        raise ValueError('Modelo de embeddings no encontrado')
    def embed(self, texts, *, query=False):
        if self.current_digest()!=self.digest:
            raise ValueError('El modelo ha cambiado; reiniciar la operacion')
        inputs=[f'Instruct: Given a user query, retrieve relevant technical passages that answer the query\nQuery: {t}' for t in texts] if query else texts
        result=self.request('/api/embed', {'model':self.model,'input':inputs,'truncate':False,'keep_alive':'30s'})
        if self.current_digest()!=self.digest:
            raise ValueError('El modelo cambio durante la operacion')
        return result['embeddings']
