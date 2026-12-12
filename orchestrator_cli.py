import argparse,json,sys
from pathlib import Path
from src.registry import Registry
from src.providers.mock import MockProvider
from src.orchestration.engine import Engine

REQUEST='Investiga la evidencia adjunta y explica TCP en máximo 200 palabras. No uses internet. Revisa el resultado.'
PLAN={'mode':'multiagent','steps':[{'area':'research','depends_on':[]},{'area':'education','depends_on':[1]},{'area':'quality','depends_on':[1,2]}],'max_words':200,'web_policy':'forbidden'}
EVIDENCE={'DEMO-01':'TCP utiliza números de secuencia y confirmaciones para una entrega ordenada.'}
FIXTURES={1:{'deliverable':'TCP usa números de secuencia y confirmaciones.','evidence_ids':['DEMO-01'],'limitations':['Evidencia sintética de demostración.']},2:{'deliverable':'Imagina páginas numeradas: TCP utiliza números de secuencia para ordenar los datos y confirmaciones para reconocer su recepción.','evidence_ids':['DEMO-01'],'limitations':['Analogía simplificada.']},3:{'findings':[]}}
def factory(agent,step,attempt): return MockProvider([FIXTURES[step]])

def main():
    p=argparse.ArgumentParser(description='Piloto 05: solo MOCK, sin inferencia real')
    p.add_argument('--db',default=str(Path(__file__).resolve().parent/'logs'/'orchestrator.sqlite3'))
    sub=p.add_subparsers(dest='command',required=True)
    d=sub.add_parser('demo'); d.add_argument('--pause-after',type=int)
    sub.add_parser('list')
    for cmd in ['status','resume','recover']:
        a=sub.add_parser(cmd); a.add_argument('--job',required=True)
        if cmd=='resume': a.add_argument('--retry-failed',action='store_true')
        if cmd=='recover': a.add_argument('--confirm-stopped',action='store_true',required=True)
    a=p.parse_args(); e=Engine(a.db,Registry(),factory)
    try:
        if a.command=='demo':
            job=e.create(REQUEST,PLAN,web='forbidden',max_words=200,evidence=EVIDENCE)
            print('MODE: MOCK (no real inference) | JOB: '+job,flush=True)
            out=e.run(job,pause_after=a.pause_after)
        elif a.command=='list': out=e.list()
        elif a.command=='status': out=e.status(a.job)
        elif a.command=='recover': e.recover(a.job); out=e.status(a.job)
        else: out=e.run(a.job,retry_failed=a.retry_failed)
        print(json.dumps(out,ensure_ascii=False,indent=2))
        return 1 if isinstance(out,dict) and out.get('status')=='failed' else 0
    except (ValueError,RuntimeError) as exc:
        print('ERROR: '+str(exc),file=sys.stderr); return 1
if __name__=='__main__': sys.exit(main())
