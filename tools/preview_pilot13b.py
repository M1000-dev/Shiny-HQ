"""Capture the actual QML scene with an isolated offline provider and disposable history."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'tests')]
from test_pilot10b import DesktopVisualTests
from PySide6.QtTest import QTest

SIZES = [(1100,700),(1220,760),(1440,900),(1680,1000),(1920,1080)]


def main(destination):
    destination.mkdir(exist_ok=True,parents=True)
    DesktopVisualTests.setUpClass()
    case = DesktopVisualTests()
    case.setUp()
    window, bridge = case.window, case.bridge
    paths = []
    def save(name, wait=230):
        QTest.qWait(wait)
        image = window.grabWindow()
        if not image.save(str(destination/(name+'.png'))):
            raise RuntimeError(name)
        paths.append(name)
    try:
        case.wait(lambda: bridge.connection['checked'] and bridge.catalog['departments'])
        for w,h in SIZES:
            window.resize(w,h)
            save(f'idle_{w}x{h}')
        window.resize(1100,700)
        QTest.qWait(250)
        composer = case.item('requestComposer')
        composer.setProperty('advanced',True)
        save('options')
        composer.setProperty('advanced',False)
        if (ROOT/'ui/components/CoreSummary.qml').exists():
            from src.desktop.service import DesktopService
            def offline_probe(url):
                raise ConnectionError("Escenario local sin servidor")
            srv=case.fixture.service
            srv.nodes=lambda: DesktopService.nodes(srv,offline_probe)
            bridge.refreshNodes()
            case.wait(lambda: bool(bridge.nodesModel.rows))
            for section in [2,3,4,5]:
                window.setProperty('section',section)
                save('synthetic_section_'+str(section))
            window.setProperty('section',0)
            for key in ['library','web']:
                case.item('tool_'+key).click()
                save('synthetic_'+key)
                composer.setProperty('advanced',False)
        window.setProperty('robotCardVisible',True)
        save('core')
        window.setProperty('robotCardVisible',False)
        window.resize(1440,900)
        QTest.qWait(250)
        srv = case.fixture.service
        root = srv.create('Explica el concepto de matriz',documents='off')
        srv.run(root)
        for title in ['Incluye un ejemplo de suma','Explica la matriz identidad']:
            branch = srv.create(title,documents='off',continue_from=root)
            srv.run(branch)
        bridge.refreshHistory()
        bridge.selectJob(branch)
        case.wait(lambda: bridge.current['id']==branch and len(bridge.historyModel.rows)==3)
        save('synthetic_execution')
        window.setProperty('section',1)
        save('synthetic_history')
        window.setProperty('section',0)
        if (ROOT/'ui/components/CoreSummary.qml').exists():
            case.item('executionPanel').setProperty('tab',1)
            save('synthetic_result')
            panel = case.item('executionPanel')
            job = dict(bridge.view)
            job['request']='Prueba visual · respuesta larga y formato de texto'
            job['final']=dict(job['final'], deliverable=(
                '# Matriz identidad\nUna matriz **cuadrada** con unos en la diagonal.\n'
                '- Elementos diagonales iguales a 1\n- Los demás son 0\n\n'
                '| Fila | A | B |\n|---|---|---|\n| 1 | 1 | 0 |\n| 2 | 0 | 1 |\n\n'
                'Ejemplo en Python\n~~~python\nI = [[1, 0], [0, 1]]\n~~~\n'
                'En notación de índices, $I_1$ y $x^2$.\n' + 'Contenido sintético para desplazamiento.\n'*80))
            panel.setProperty('job',job)
            save('synthetic_long')
            panel.setProperty('tab',0)
            bridge.newChat()
            bridge.eventsModel.replace([])
            job.update(id='',chatId='',request='Prueba de movimiento · transferencia sintética',status='running',
                       visualLabel='Revisando',visual='reviewing',final=None,totalTasks=0,completedTasks=0)
            panel.setProperty('job',job)
            scene=case.item('buildingScene')
            scene.setProperty('states',{'data':'awaiting_review','quality':'reviewing'})
            scene.setProperty('liveTransfers', True)
            for n in [1,2]:
                scene.setProperty('transferState',{'id':'demo','status':'running',
                    'tasks':[{'execution':{'id':'child'},'quality':{'agent':'data.analyst'}}],
                    'timeline':[{'key':str(n),'source':'child:quality','event':'inference.started',
                                 'payload':{'phase':'review','version':n}}]})
            case.wait(lambda: case.item('transferRobot').property('position').x()==535)
            save('synthetic_transfer',200)
        window.showMinimized()
        QTest.qWait(100)
        window.showMaximized()
        QTest.qWait(100)
        window.showNormal()
        QTest.qWait(100)
    finally:
        case.tearDown()
    print(json.dumps(dict(captures=paths,mode='synthetic_offline',warnings=case.messages)))


if __name__=='__main__':
    main(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'evidencia/despues')
