import argparse
import json
from pathlib import Path
from src.storage.knowledge import Knowledge, evidence_packet
from src.agents.specialist import Specialist
from src.registry import Registry
from src.providers.mock import MockProvider

ROOT=Path(__file__).resolve().parent

def demo():
    # Base separada y efímera: no mezcla textos sintéticos con documentos reales.
    with Knowledge(':memory:') as k:
        k.ingest('TCP usa números de secuencia y confirmaciones para ordenar los datos.','Texto de demostración','demo:synthetic')
        results=k.search('TCP secuencia')
        evidence=evidence_packet(results)
        cid=results[0]['id']
        specialist=Specialist(Registry(),MockProvider([
            {'deliverable':'TCP utiliza números de secuencia y confirmaciones.','evidence_ids':[cid],'limitations':['Fuente sintética de prueba, no oficial.']},
            {'deliverable':'Como páginas numeradas, TCP ordena los datos usando números de secuencia.','evidence_ids':[cid],'limitations':['Analogía simplificada.']},
            {'findings':[]},
        ]))
        task='Explica TCP sin internet.'
        research=specialist.run('research.researcher',task,evidence=evidence,web='forbidden')
        education=specialist.run('education.tutor',task,evidence=evidence,previous=research['deliverable'],web='forbidden',max_words=200)
        review=specialist.run('quality.reviewer',task,evidence=evidence,previous=education['deliverable'],web='forbidden')
        return {'mode':'mock','retrieved':results,'research':research,'education':education,'review':review,'status':'needs_real_validation'}

def main():
    p=argparse.ArgumentParser(description='Shiny Knowledge: biblioteca textual local')
    p.add_argument('--db',default=str(ROOT/'knowledge'/'knowledge.sqlite3'))
    sub=p.add_subparsers(dest='command',required=True)
    imp=sub.add_parser('import'); imp.add_argument('path'); imp.add_argument('--title'); imp.add_argument('--source')
    sea=sub.add_parser('search'); sea.add_argument('query'); sea.add_argument('--limit',type=int,default=5); sea.add_argument('--document')
    show=sub.add_parser('show'); show.add_argument('id')
    sub.add_parser('list'); sub.add_parser('demo')
    a=p.parse_args()
    if a.command=='demo': result=demo()
    else:
        Path(a.db).parent.mkdir(parents=True,exist_ok=True)
        with Knowledge(a.db) as k:
            if a.command=='import': result={'document_id':k.import_file(a.path,a.title,a.source)}
            elif a.command=='list': result=k.list_documents()
            elif a.command=='search': result=k.search(a.query,a.limit,a.document)
            else:
                result=k.get(a.id)
                if result is None: p.error('Fragmento inexistente')
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__': main()
