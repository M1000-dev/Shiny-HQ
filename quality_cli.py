import argparse,json,sys
from pathlib import Path
from src.registry import Registry
from src.providers.mock import MockProvider
from src.quality.engine import QualityEngine

REQUEST='Explica TCP en máximo 200 palabras, incluye una analogía. No uses internet.'
EVIDENCE={'DEMO-01':'TCP utiliza números de secuencia y confirmaciones para entregar datos ordenados.'}

def delivery(text): return {'deliverable':text,'evidence_ids':['DEMO-01'],'limitations':['Evidencia sintética de demostración.']}
FINDING={'type':'requirement','detail':'Falta la analogía solicitada.','evidence_ids':[]}

def factory(agent,phase,version):
    if phase=='draft':
        value=delivery('TCP utiliza números de secuencia y confirmaciones.' if version==1 else 'Como páginas numeradas de un libro, TCP utiliza números de secuencia y confirmaciones para entregar los datos en orden.')
    else: value={'findings':[FINDING] if version==1 else []}
    return MockProvider([value])

def main():
    p=argparse.ArgumentParser(description='Piloto 06: calidad persistente, solo MOCK')
    p.add_argument('--db',default=str(Path(__file__).resolve().parent/'logs'/'quality.sqlite3'))
    sub=p.add_subparsers(dest='command',required=True)
    d=sub.add_parser('demo'); d.add_argument('--max-corrections',type=int,default=2); d.add_argument('--max-steps',type=int)
    for cmd in ('status','resume'):
        s=sub.add_parser(cmd); s.add_argument('--job',required=True)
        if cmd=='resume': s.add_argument('--max-steps',type=int)
    a=p.parse_args(); e=QualityEngine(a.db,Registry(),factory)
    try:
        if a.command=='demo':
            j=e.create(REQUEST,'education.tutor',max_words=200,web='forbidden',evidence=EVIDENCE,max_corrections=a.max_corrections)
            print('MODE: MOCK | JOB: '+j,flush=True); out=e.run(j,max_steps=a.max_steps)
        elif a.command=='resume': out=e.run(a.job,max_steps=a.max_steps)
        else: out=e.status(a.job)
        print(json.dumps(out,ensure_ascii=False,indent=2)); return int(out['status']=='failed')
    except (ValueError,RuntimeError) as exc:
        print('ERROR: '+str(exc),file=sys.stderr); return 1
if __name__=='__main__': sys.exit(main())
