"""Small-corpus vector index and reciprocal rank fusion, preserving original IDs."""
import math
import struct


def unit(v):
    if type(v) is not list or not v or len(v)>16384 or any(type(x) not in (int,float) or not math.isfinite(x) for x in v):
        raise ValueError('Vector invalido')
    norm=math.hypot(*v)
    if not math.isfinite(norm) or norm==0: raise ValueError('Norma invalida')
    return [x/norm for x in v]

class Hybrid:
    def __init__(self,k,provider):
        self.k=k; self.db=k.db; self.provider=provider; self.key=provider.key
        if provider.simulated and self.db.execute('PRAGMA database_list').fetchone()[2]:
            raise ValueError('Embeddings simulados solo en base temporal en memoria')
        if not getattr(k, 'read_only', False):
            self.db.execute('''CREATE TABLE IF NOT EXISTS fragment_vectors (
                fragment_id TEXT NOT NULL REFERENCES fragments(id), model_key TEXT NOT NULL,
                dim INTEGER NOT NULL, vector BLOB NOT NULL, PRIMARY KEY(fragment_id,model_key))''')
            self.db.commit()
    def _filter(self,document):
        if document is None: return '',[]
        if not self.db.execute('SELECT 1 FROM documents WHERE id=?',(document,)).fetchone():
            raise ValueError('Documento inexistente')
        return ' AND f.document_id=?',[document]
    def status(self,document=None):
        suffix,args=self._filter(document)
        total=self.db.execute('SELECT count(*) FROM fragments f WHERE 1=1'+suffix,args).fetchone()[0]
        indexed=self.db.execute('SELECT count(*) FROM fragments f JOIN fragment_vectors v ON v.fragment_id=f.id WHERE v.model_key=?'+suffix,[self.key,*args]).fetchone()[0]
        return {'model_key':self.key,'total':total,'indexed':indexed,'pending':total-indexed,'simulated':self.provider.simulated}
    def index(self,document=None,batch=8,max_batches=None):
        if type(batch) is not int or not 1<=batch<=32 or (max_batches is not None and (type(max_batches) is not int or max_batches<1)):
            raise ValueError('Limite de lotes invalido')
        suffix,args=self._filter(document); batches=0
        while max_batches is None or batches<max_batches:
            rows=self.db.execute('''SELECT f.id,f.text FROM fragments f WHERE NOT EXISTS
               (SELECT 1 FROM fragment_vectors v WHERE v.fragment_id=f.id AND v.model_key=?)'''+suffix+' ORDER BY f.id LIMIT ?',[self.key,*args,batch]).fetchall()
            if not rows: break
            vectors=self.provider.embed([r['text'] for r in rows]); batches+=1
            if type(vectors) is not list or len(vectors)!=len(rows): raise ValueError('Cantidad de embeddings invalida')
            vectors=[unit(v) for v in vectors]; dim=len(vectors[0])
            existing={r[0] for r in self.db.execute('SELECT DISTINCT dim FROM fragment_vectors WHERE model_key=?',(self.key,))}
            if any(len(v)!=dim for v in vectors) or (existing and existing!={dim}): raise ValueError('Dimensiones incompatibles')
            with self.db:
                self.db.executemany('INSERT OR IGNORE INTO fragment_vectors VALUES(?,?,?,?)',[(r['id'],self.key,dim,struct.pack(f'<{dim}f',*v)) for r,v in zip(rows,vectors)])
        return self.status(document)
    def search(self,query,limit=5,document=None,neighbors=0):
        if type(limit) is not int or not 1<=limit<=10 or type(neighbors) is not int or not 0<=neighbors<=2 or not isinstance(query,str) or not query.strip():
            raise ValueError('Consulta, limite o vecinos invalidos')
        coverage=self.status(document)
        if not coverage['total'] or coverage['pending']:
            raise ValueError('Indice vacio o incompleto; ejecutar index antes de buscar')
        suffix,args=self._filter(document)
        lexical=self.k.search(query,30,document)
        qlist=self.provider.embed([query],query=True)
        if type(qlist) is not list or len(qlist)!=1: raise ValueError('Respuesta de consulta invalida')
        q=unit(qlist[0]); scored=[]
        for r in self.db.execute('''SELECT f.id,v.dim,v.vector FROM fragments f JOIN fragment_vectors v ON v.fragment_id=f.id WHERE v.model_key=?'''+suffix,[self.key,*args]):
            if len(q)!=r['dim']: raise ValueError('Dimension de consulta incompatible')
            v=struct.unpack(f"<{r['dim']}f",r['vector'])
            score=math.fsum(a*b for a,b in zip(q,v)); scored.append((r['id'],score))
        semantic=sorted(scored,key=lambda x:(-x[1],x[0]))[:30]
        lr={r['id']:i for i,r in enumerate(lexical,1)}
        sr={cid:i for i,(cid,_) in enumerate(semantic,1)}; similarities=dict(semantic)
        ids=set(lr)|set(sr)
        def fusion(cid): return (1/(60+lr[cid]) if cid in lr else 0)+(1/(60+sr[cid]) if cid in sr else 0)
        hits=[]; evidence={}
        for cid in sorted(ids,key=lambda x:(-fusion(x),x))[:limit]:
            row=self.k.get(cid); near=[]
            if neighbors:
                for r in self.db.execute('SELECT id FROM fragments WHERE document_id=? AND ordinal BETWEEN ? AND ? AND id<>? ORDER BY ordinal',(row['document_id'],row['ordinal']-neighbors,row['ordinal']+neighbors,cid)):
                    near.append(r[0])
            hits.append({**row,'lexical_rank':lr.get(cid),'semantic_rank':sr.get(cid),'cosine':similarities.get(cid),'rrf':fusion(cid),'neighbor_ids':near})
            for eid in [cid,*near]: evidence[eid]=self.k.get(eid)
        return {'mode':'mock' if self.provider.simulated else 'hybrid','coverage':coverage,'hits':hits,'evidence':list(evidence.values())}
