"""Biblioteca local de texto versionado. No descarga ni verifica fuentes."""
import hashlib
import re
import sqlite3
from pathlib import Path


def chunks(text, size=1200):
    if size < 200:
        raise ValueError('Tamaño de fragmento insuficiente')
    # Fragmentos contiguos con posición exacta en el texto normalizado.
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            split = text.rfind('\n', start + size // 2, end)
            if split < 0:
                split = text.rfind(' ', start + size // 2, end)
            if split >= 0:
                end = split + 1
        if text[start:end].strip():
            yield start, end, text[start:end]
        start = end


class Knowledge:
    def __init__(self, path, *, read_only=False):
        self.read_only = read_only
        self.db = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True) if read_only else sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        try:
            self.db.execute('PRAGMA foreign_keys=ON')
            if read_only:
                self.db.execute('PRAGMA query_only=ON')
                return
            self.db.executescript('''
            CREATE TABLE IF NOT EXISTS documents (
              id TEXT PRIMARY KEY, title TEXT NOT NULL, source TEXT NOT NULL,
              sha256 TEXT NOT NULL, text TEXT NOT NULL, imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS fragments (
              id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id),
              ordinal INTEGER NOT NULL, start_offset INTEGER NOT NULL, end_offset INTEGER NOT NULL,
              text TEXT NOT NULL, UNIQUE(document_id,ordinal)
            );
            CREATE VIRTUAL TABLE IF NOT EXISTS fragments_fts USING fts5(id UNINDEXED, text, tokenize='unicode61 remove_diacritics 2');
            ''')
        except Exception:
            self.db.close()
            raise

    def __enter__(self): return self
    def __exit__(self, *args): self.db.close()

    def ingest(self, text, title, source):
        if not all(isinstance(v,str) and v.strip() for v in (text,title,source)):
            raise ValueError('Texto, título y procedencia obligatorios')
        text = text.replace('\r\n','\n').replace('\r','\n')
        if len(text.encode('utf-8')) > 5_000_000:
            raise ValueError('Máximo 5 MB por documento')
        digest = hashlib.sha256(text.encode('utf-8')).hexdigest()
        key = hashlib.sha256((source+'\0'+digest).encode('utf-8')).hexdigest()
        with self.db:
            if self.db.execute('SELECT 1 FROM documents WHERE id=?',(key,)).fetchone():
                return key
            self.db.execute('INSERT INTO documents(id,title,source,sha256,text) VALUES(?,?,?,?,?)',(key,title,source,digest,text))
            for i,(a,b,part) in enumerate(chunks(text),1):
                cid=f'{key}:{i:04d}'
                self.db.execute('INSERT INTO fragments VALUES(?,?,?,?,?,?)',(cid,key,i,a,b,part))
                self.db.execute('INSERT INTO fragments_fts(id,text) VALUES(?,?)',(cid,part))
        return key

    def import_file(self, path, title=None, source=None):
        p=Path(path)
        if p.suffix.lower() not in ('.txt','.md'):
            raise ValueError('Solo TXT y Markdown en este piloto')
        if p.stat().st_size > 5_000_000:
            raise ValueError('Máximo 5 MB por documento')
        return self.ingest(p.read_text(encoding='utf-8-sig'),title or p.name,source or p.resolve().as_uri())

    def list_documents(self):
        return [dict(r) for r in self.db.execute('SELECT id,title,source,sha256,imported_at FROM documents ORDER BY imported_at,id')]

    def search(self, query, limit=5, document_id=None):
        if type(limit) is not int or not 1<=limit<=30:
            raise ValueError('Límite de resultados entre 1 y 30')
        terms=list(dict.fromkeys(re.findall(r'[^\W_]+',query,flags=re.UNICODE)))[:30]
        if not terms: return []
        expression=' OR '.join('"'+term+'"' for term in terms)
        sql='''SELECT f.id,f.document_id,f.ordinal,f.start_offset,f.end_offset,f.text,d.title,d.source,d.sha256,bm25(fragments_fts) AS rank
        FROM fragments_fts JOIN fragments f ON f.id=fragments_fts.id JOIN documents d ON d.id=f.document_id
        WHERE fragments_fts MATCH ?'''
        params=[expression]
        if document_id is not None:
            sql+=' AND f.document_id=?'; params.append(document_id)
        sql+=' ORDER BY rank,f.id LIMIT ?'; params.append(limit)
        return [dict(r) for r in self.db.execute(sql,params)]

    def get(self, fragment_id):
        row=self.db.execute('''SELECT f.*,d.title,d.source,d.sha256 FROM fragments f JOIN documents d ON d.id=f.document_id WHERE f.id=?''',(fragment_id,)).fetchone()
        return dict(row) if row else None


def evidence_packet(results):
    return {r['id']: r['text'] for r in results}
