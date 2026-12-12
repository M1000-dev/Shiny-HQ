"""Opt-in sequential acceptance cases using SHINY-01 and disposable test inputs."""
import argparse
from contextlib import closing
from datetime import datetime
import json
from pathlib import Path
import sqlite3
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.desktop.service import DesktopService
from src.providers.routing import NodeRouter, inventory
from src.registry import Registry

CASES = {
    'hola': 'Hola, ¿qué puedes hacer?',
    'matrices': 'Explícame qué son las matrices y dame dos ejemplos de matrices de 2×2.',
    'otro': 'Dame otro ejemplo.',
    'suma': 'Suma las matrices que me acabas de mostrar.',
    'pdf': 'Entrégame esa explicación en un PDF.',
    'programa': 'Desarrolla una calculadora en Python con interfaz gráfica, revisa la seguridad de su código y entrégame el programa.',
    'investigacion': 'Investiga qué es la computación cuántica, sus aplicaciones y sus principales limitaciones.',
    'adjunto': 'Analiza el documento adjunto y resume sus puntos importantes.',
    'recuperacion': 'Explica cómo organizar una lista de tareas con dos prioridades.',
}


def available():
    now = datetime.now().astimezone()
    if now.strftime('%Y-%m-%d') != '2026-12-12' or now.hour >= 7:
        raise RuntimeError('Fuera del periodo autorizado')
    for db in [ROOT/'logs/pilot09_jobs.sqlite3', *(ROOT/'logs/pilot13a').glob('*/logs/pilot09_jobs.sqlite3')]:
        if db.exists():
            with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro', uri=True)) as c:
                if c.execute("SELECT 1 FROM dynamic_jobs WHERE status='running'").fetchone():
                    raise RuntimeError('Hay un encargo activo')
    registry = Registry()
    router = NodeRouter(registry, ['SHINY-01'])
    router.select(registry.profile('core.planner')['name'])
    return router


def run(names):
    root = ROOT/'logs/pilot13a'/datetime.now().strftime('%H%M%S')
    router = available()
    root.mkdir(parents=True, exist_ok=False)
    def factory(*args):
        if datetime.now().hour >= 7:
            raise RuntimeError('Fuera del periodo autorizado')
        return router(*args)
    service = DesktopService(root, registry=router.registry, factory=factory)
    previous = None
    for name in names:
        available()
        options = {}
        if name in ('otro', 'suma', 'pdf'):
            if not previous:
                print('Sin contexto revisado', name, flush=True)
                continue
            options['continue_from'] = previous
        if name == 'investigacion':
            options['web_query'] = 'Computación cuántica'
        if name == 'adjunto':
            path = root/'ejercicio.txt'
            path.write_text('Proyecto de prueba Jardín escolar. El viernes plantaremos diez árboles. El equipo verde prepara el suelo y el equipo azul organiza el riego. El presupuesto máximo es de 1500 pesos.', encoding='utf-8')
            options['attachment_path'] = path
        start = time.monotonic()
        job = service.create(CASES[name], **options)
        print(root.name, name, job, flush=True)
        if name == 'recuperacion':
            # Inject a single local transport failure before the first review.
            def interrupt(*args):
                raise ConnectionError('Interrupción local controlada antes de revisar')
            service.quality.factory = interrupt
            service.run(job)
            service.quality.factory = factory
            first = service.state(job)
            print('Fallo inducido', first['status'], flush=True)
            service.run(job, retry=True)
        else:
            service.run(job)
        state = service.state(job)
        previous = job if state['status']=='reviewed_no_blockers' else None
        metrics = [e['payload'] for e in state['timeline'] if e['event']=='inference.metrics']
        report = {'case': name, 'job': job, 'status': state['status'], 'duration_s': round(time.monotonic()-start, 2),
                  'corrections': state['corrections'], 'metrics': metrics, 'error': state['error'],
                  'files': [a.get('name', a.get('error')) for a in state['artifacts']],
                  'steps': [s['area'] for s in state['planTasks']], 'events': [e['event'] for e in state['timeline']]}
        (root/(name+'.json')).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
        print(name, state['status'], report['steps'], len(metrics), report['error'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--real', action='store_true', required=True)
    parser.add_argument('cases', choices=CASES, nargs='+')
    run(parser.parse_args().cases)
