import argparse
import json
from pathlib import Path
from src.storage.knowledge import Knowledge
from src.storage.hybrid import Hybrid
from src.providers.embeddings import OllamaEmbeddings
ROOT=Path(__file__).resolve().parent

class MockEmbeddings:
    simulated=True
    key='mock:synthetic-v1'
    def embed(self,texts,*,query=False):
        return [[1.,0.] if any(s in t.lower() for s in ('ventana','window')) else [0.,1.] for t in texts]

def demo():
    with Knowledge(':memory:') as k:
        k.ingest('TCP zero window probing.','Synthetic TCP','demo:synthetic')
        k.ingest('Plants require light.','Synthetic plants','demo:synthetic-2')
        h=Hybrid(k,MockEmbeddings()); h.index()
        r=h.search('ventana cero',limit=1)
        return {**r,'status':'needs_real_validation'}

def main():
    p=argparse.ArgumentParser(description='Shiny Knowledge hybrid pilot')
    p.add_argument('--db',default=str(ROOT/'knowledge'/'knowledge.sqlite3'))
    p.add_argument('--node',default='SHINY-01')
    sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('demo')
    for name in ('status','index','search'):
        s=sub.add_parser(name); s.add_argument('--document')
        if name=='index': s.add_argument('--batch',type=int,default=8); s.add_argument('--max-batches',type=int)
        if name=='search': s.add_argument('query'); s.add_argument('--limit',type=int,default=5); s.add_argument('--neighbors',type=int,default=0)
    a=p.parse_args()
    if a.cmd=='demo': result=demo()
    else:
        try:
            nodes=json.loads((ROOT/'config/nodes.json').read_text(encoding='utf-8-sig'))
            node=nodes[a.node]
            if node.get('enabled') is not True: raise ValueError('Nodo deshabilitado')
            if not Path(a.db).is_file(): raise ValueError('Biblioteca inexistente')
            provider=OllamaEmbeddings(node['url'])
            with Knowledge(a.db) as k:
                h=Hybrid(k,provider)
                if a.cmd=='status': result=h.status(a.document)
                elif a.cmd=='index': result=h.index(a.document,a.batch,a.max_batches)
                else: result=h.search(a.query,a.limit,a.document,a.neighbors)
        except (OSError,ValueError,KeyError) as exc: p.exit(1,f'ERROR: {exc}\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
