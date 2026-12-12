"""Real, persistent, single-specialist RAG pilot; no external web or tools."""
import argparse
import json
import sqlite3
import sys
from pathlib import Path
from src.registry import Registry
from src.providers.ollama import OllamaProvider
from src.providers.embeddings import OllamaEmbeddings
from src.storage.knowledge import Knowledge
from src.storage.hybrid import Hybrid
from src.orchestration.engine import Engine
from src.quality.engine import QualityEngine

ROOT=Path(__file__).resolve().parent
DEFAULT_TASK=('Responde en español. Identifica la figura del diagrama de estados TCP en RFC 793 y RFC 9293. '
              'Explica brevemente sus referencias. Usa solo evidencia suministrada, sin inventar secciones.')
DEFAULT_QUERY='TCP state diagram RFC 793 Figure 6'


def retrieve(db, url, queries, document=None):
    if not db.is_file(): raise ValueError('Biblioteca inexistente: '+str(db))
    evidence={}; used=set(); chars=0
    with Knowledge(db) as k:
        h=Hybrid(k,OllamaEmbeddings(url))
        for query in queries:
            result=h.search(query,limit=3,document=document,neighbors=0)
            if result.get('mode')!='hybrid' or result.get('coverage',{}).get('simulated') is not False:
                raise ValueError('Se requiere recuperación híbrida real')
            if result['coverage'].get('pending')!=0: raise ValueError('Indexación incompleta')
            for hit in result['hits']:
                if hit['id'] in used: continue
                text=f"{hit['title']}\nFuente: {hit['source']}\nFragmento: {hit['id']}\nSHA256: {hit['sha256']}\n{hit['text']}"
                if len(evidence)>=8 or chars+len(text)>7000: continue
                evidence['E'+str(len(evidence)+1)]=text
                used.add(hit['id']); chars+=len(text)
    if not evidence: raise ValueError('No se recuperó evidencia; no se inicia la inferencia')
    return evidence


def snapshot(engine,qc,job):
    data=engine.status(job)
    with qc.tx() as c:
        exists=c.execute('SELECT 1 FROM qc_jobs WHERE id=?',(job,)).fetchone()
    return {'orchestration':data,'quality':qc.status(job) if exists else None}


def execute(engine,qc,job,*,max_quality_steps=None,retry=False):
    state=snapshot(engine,qc,job)
    current=state['orchestration']['status']
    if current in ('queued','paused') or (current=='failed' and retry):
        print('Ejecutando especialista...',file=sys.stderr,flush=True)
        engine.run(job,retry_failed=retry)
        state=snapshot(engine,qc,job)
    if state['orchestration']['status']!='executed': return state
    s=state['orchestration']; task=s['tasks'][-1]
    if state['quality'] is None:
        if not task['result']['evidence_ids']:
            raise ValueError('Entregable inicial sin referencias: revisar trabajo '+job)
        try:
            qc.create(s['request'],task['agent'],max_words=s['plan']['max_words'],web=s['plan']['web_policy'],
                      evidence=s['evidence'],max_corrections=2,initial=task['result'],job_id=job)
        except sqlite3.IntegrityError:
            if snapshot(engine,qc,job)['quality'] is None: raise
    if retry and qc.status(job)['status']=='failed': qc.retry_failed(job)
    print('Ejecutando Quality...',file=sys.stderr,flush=True)
    qc.run(job,max_steps=max_quality_steps)
    return snapshot(engine,qc,job)


def summary(state):
    o=state['orchestration']; q=state['quality']
    last=q['versions'][-1] if q and q['versions'] else None
    return {'mode':'real','job':o['id'],'orchestration_status':o['status'],
            'quality_status':q['status'] if q else None,'error':q['error'] if q else None,
            'attempt_errors':[a['error'] for a in o['attempts'] if a['error']],
            'versions':len(q['versions']) if q else 0,
            'delivery':last['delivery'] if last else None,'review':last['review'] if last else None,
            'sources':{k:v.split('\n')[:4] for k,v in o['evidence'].items()},
            'notice':'Sin hallazgos bloqueantes no equivale a verificación factual independiente.'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--node',default='SHINY-01')
    p.add_argument('--knowledge-db',type=Path,default=ROOT/'knowledge/knowledge.sqlite3')
    p.add_argument('--jobs-db',type=Path,default=ROOT/'logs/pilot08_jobs.sqlite3')
    p.add_argument('--quality-db',type=Path,default=ROOT/'logs/pilot08_quality.sqlite3')
    sub=p.add_subparsers(dest='command',required=True)
    r=sub.add_parser('run'); r.add_argument('--task',default=DEFAULT_TASK); r.add_argument('--query',action='append'); r.add_argument('--document'); r.add_argument('--max-words',type=int,default=120)
    r.add_argument('--max-quality-steps',type=int)
    for cmd in ('status','resume','recover'):
        a=sub.add_parser(cmd); a.add_argument('--job',required=True)
        if cmd=='resume':
            a.add_argument('--max-quality-steps',type=int); a.add_argument('--retry-failed',action='store_true')
        if cmd=='recover': a.add_argument('--confirm-stopped',action='store_true',required=True)
    sub.add_parser('list')
    a=p.parse_args()
    try:
        if a.jobs_db.resolve()==a.quality_db.resolve(): raise ValueError('Usa bases distintas')
        reg=Registry(); node=reg.nodes[a.node]
        if node.get('enabled') is not True: raise ValueError('Nodo deshabilitado')
        url=node['url']; provider=OllamaProvider(url,timeout=240)
        e=Engine(a.jobs_db,reg,lambda *_:provider,mode='real')
        q=QualityEngine(a.quality_db,reg,lambda *_:provider,mode='real')
        if a.command=='list': print(json.dumps(e.list(),ensure_ascii=True,indent=2)); return 0
        if a.command=='run':
            if not 1<=a.max_words<=600: raise ValueError('Usa de 1 a 600 palabras')
            queries=a.query or ([DEFAULT_QUERY] if a.task==DEFAULT_TASK else [a.task])
            print('Recuperando evidencia...',file=sys.stderr,flush=True)
            evidence=retrieve(a.knowledge_db,url,queries,a.document)
            plan={'mode':'specialized','steps':[{'area':'research','depends_on':[]}],'max_words':a.max_words,'web_policy':'forbidden'}
            job=e.create(a.task,plan,web='forbidden',max_words=a.max_words,evidence=evidence)
            with e.tx() as c: e.event(c,job,'pilot.node',node=a.node)
            print('MODE: REAL | JOB: '+job,file=sys.stderr,flush=True)
            state=execute(e,q,job,max_quality_steps=a.max_quality_steps)
        else:
            job=a.job; state=snapshot(e,q,job)
            node_events=[x['payload']['node'] for x in state['orchestration']['events'] if x['event']=='pilot.node']
            if a.command=='status': print(json.dumps(state,ensure_ascii=True,indent=2)); return 0
            if node_events!=[a.node]: raise ValueError('Nodo no coincide con el trabajo original')
            if a.command=='recover':
                if state['orchestration']['status']=='running': e.recover(job)
                elif state['quality'] and state['quality']['status']=='running': q.recover(job)
                else: raise ValueError('No hay ejecución interrumpida')
                state=snapshot(e,q,job)
            else: state=execute(e,q,job,max_quality_steps=a.max_quality_steps,retry=a.retry_failed)
        out=summary(state); print(json.dumps(out,ensure_ascii=True,indent=2))
        return int(out['orchestration_status']=='failed' or out['quality_status'] in ('failed','needs_review','correction_limit'))
    except (ValueError,KeyError,OSError,RuntimeError,sqlite3.Error) as exc:
        print('ERROR: '+str(exc),file=sys.stderr); return 1

if __name__=='__main__': sys.exit(main())
