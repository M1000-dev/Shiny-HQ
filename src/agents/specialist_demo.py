from .specialist import Specialist
from src.providers.mock import MockProvider

def demo(registry):
    evidence={'DEMO-01':'TCP utiliza números de secuencia y confirmaciones para una entrega ordenada y fiable.'}
    fixtures=[
        {'deliverable':'TCP utiliza números de secuencia y confirmaciones para una entrega fiable y ordenada.','evidence_ids':['DEMO-01'],'limitations':['Fragmento de demostración, no una fuente oficial.']},
        {'deliverable':'Imagina páginas numeradas de un libro: TCP usa números de secuencia y confirmaciones para entregar los datos en orden.','evidence_ids':['DEMO-01'],'limitations':['La analogía es simplificada.']},
        {'findings':[]}
    ]
    specialist=Specialist(registry,MockProvider(fixtures))
    task='Explica TCP en máximo 200 palabras. No uses internet.'
    research=specialist.run('research.researcher',task,evidence=evidence,web='forbidden')
    education=specialist.run('education.tutor',task,evidence=evidence,previous=research['deliverable'],max_words=200,web='forbidden')
    review=specialist.run('quality.reviewer',task,evidence=evidence,previous=education['deliverable'],max_words=200,web='forbidden')
    return {'mode':'mock','research':research,'education':education,'review':review,'status':'needs_real_validation'}
