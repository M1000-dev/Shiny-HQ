"""Opt-in REAL desktop acceptance run. Creates two new persisted jobs; no fixtures.

Run from repository root: .venv/Scripts/python.exe tools/validate_pilot10.py --real
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--real',action='store_true',required=True)
    args=p.parse_args()
    from PySide6.QtCore import QTimer, qInstallMessageHandler
    from shiboken6 import delete
    from pilot10 import create_app
    from src.desktop.state import project
    destination=ROOT/'logs/pilot10_validation'
    destination.mkdir(parents=True,exist_ok=True)
    library=ROOT/'knowledge/knowledge.sqlite3'
    before=hashlib.sha256(library.read_bytes()).hexdigest() if library.exists() else None
    messages=[]
    qInstallMessageHandler(lambda kind,context,text: messages.append(text))
    app,engine,bridge=create_app()
    if not engine.rootObjects():
        print('\n'.join(messages));bridge.shutdown();return 1
    window=engine.rootObjects()[0]
    cases=[
        ('simple','Responde con una sola frase breve: ¿cuánto es 2 + 2? Máximo 20 palabras. Sin internet.','off','20'),
        ('documental','Investiga en RFC 793 cuál es la figura del diagrama de estados TCP. Después, a partir de esa evidencia, prepara una breve guía educativa que explique su referencia. Usa solo evidencia suministrada. Máximo 100 palabras. Sin internet.','required','100'),
    ]
    report={'mode':'REAL','cases':[],'heartbeat_ms':50,'max_gui_gap_ms':0,'gui_ticks_while_busy':0,
            'visual_states':[],'qml_errors':[]}
    current=[-1]
    last=[time.monotonic()]
    snapshots=set()
    def heartbeat():
        t=time.monotonic()
        if bridge.busy:
            report['max_gui_gap_ms']=max(report['max_gui_gap_ms'],round((t-last[0])*1000,2))
            report['gui_ticks_while_busy']+=1
        last[0]=t
    timer=QTimer();timer.timeout.connect(heartbeat);timer.start(50)
    def next_case():
        current[0]+=1
        if current[0]>=len(cases):
            finish();return
        name,request,policy,words=cases[current[0]]
        document=next((d['id'] for d in bridge.catalog['documents'] if d['title']=='RFC 793'),'') if name=='documental' else ''
        print('REAL DESKTOP:',name,flush=True)
        bridge.submit(request,policy,words,document,False)
    def initialized():
        if current[0]<0 and bridge.ready and bridge.connection['checked'] and bridge.catalog['documentCount']>=0:
            if not bridge.connection['online']:
                report['error']='No hay nodos conectados';finish();return
            next_case()
    def state_changed():
        state=bridge.current
        if current[0]<0 or not state['id']: return
        visual=state['visual']
        pair=(state['id'],visual)
        if pair not in snapshots:
            snapshots.add(pair)
            report['visual_states'].append({'job':state['id'],'visual':visual,'active_agent':state['activeAgent']})
            window.grabWindow().save(str(destination/f'{cases[current[0]][0]}_{visual}.png'))
    def finished(job):
        state=bridge.current
        assert state['id']==job
        name=cases[current[0]][0]
        final=state.get('final')
        report['cases'].append({'name':name,'job':job,'status':state['status'],
            'mode':(state.get('plan') or {}).get('mode'),'tasks':state['totalTasks'],
            'reviewed':state['completedTasks'],'versions':len(state['versions']),
            'words':len(final['deliverable'].split()) if final else None,
            'error':state['error'],'has_sources':bool(state['sources'])})
        (destination/f'{name}.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(report['cases'][-1],ensure_ascii=True),flush=True)
        QTimer.singleShot(800,next_case)
    def finish():
        timer.stop();starter.stop()
        report['library_unchanged']=before==hashlib.sha256(library.read_bytes()).hexdigest() if before else None
        report['qml_errors']=[m for m in messages if any(s in m for s in ('TypeError','ReferenceError','failed to load','Binding loop','Cannot assign'))]
        (destination/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(report,ensure_ascii=True,indent=2),flush=True)
        window.close()
    bridge.currentChanged.connect(state_changed)
    bridge.operationFinished.connect(finished)
    starter=QTimer();starter.timeout.connect(initialized);starter.start(200)
    app.exec()
    bridge.shutdown();delete(engine)
    return int(bool(report['qml_errors']) or len(report['cases'])!=2 or any(c['status']!='reviewed_no_blockers' for c in report['cases']))


if __name__=='__main__':sys.exit(main())
