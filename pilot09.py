"""Piloto 09: Core dinámico, especialistas y Quality persistentes. Inferencia REAL."""
import argparse
import json
import sqlite3
import sys
from pathlib import Path
from src.registry import Registry
from src.providers.routing import NodeRouter
from src.orchestration.engine import Engine
from src.orchestration.dynamic import DynamicEngine, documentary_retriever
from src.quality.engine import QualityEngine

ROOT = Path(__file__).resolve().parent


def summary(state):
    return {k: state[k] for k in ('id', 'mode', 'status', 'error', 'plan', 'final', 'notice')}


def exit_code(state):
    if state['status'] == 'reviewed_no_blockers':
        return 0
    if state['status'] in ('failed', 'planning_failed'):
        return 1
    return 2  # explicit incomplete/unverified outcome, never an approval


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--node', action='append', help='Nodo autorizado; repetible. Predeterminado: SHINY-01')
    parser.add_argument('--knowledge-db', type=Path, default=ROOT / 'knowledge/knowledge.sqlite3')
    parser.add_argument('--jobs-db', type=Path, default=ROOT / 'logs/pilot09_jobs.sqlite3')
    parser.add_argument('--quality-db', type=Path, default=ROOT / 'logs/pilot09_quality.sqlite3')
    sub = parser.add_subparsers(dest='command', required=True)
    run = sub.add_parser('run')
    run.add_argument('--task', required=True)
    run.add_argument('--max-words', type=int)
    run.add_argument('--web', choices=['allowed', 'forbidden', 'unspecified'])
    run.add_argument('--documents', choices=['auto', 'required', 'off'], default='auto')
    run.add_argument('--query', action='append')
    run.add_argument('--document')
    run.add_argument('--max-corrections', type=int, default=2)
    run.add_argument('--max-tasks', type=int, help='Pausa tras N entregas revisadas')
    for command in ('status', 'resume', 'recover'):
        p = sub.add_parser(command)
        p.add_argument('--job', required=True)
        if command == 'resume':
            p.add_argument('--retry-failed', action='store_true')
            p.add_argument('--max-tasks', type=int)
        elif command == 'recover':
            p.add_argument('--confirm-stopped', action='store_true', required=True)
    sub.add_parser('list')
    args = parser.parse_args(argv)
    try:
        paths = [p.resolve() for p in (args.jobs_db, args.quality_db, args.knowledge_db)]
        if len(set(paths)) != 3:
            raise ValueError('Biblioteca, trabajos y Quality requieren rutas distintas')
        # Never bind new workflow tables to the previous pilot's default stores.
        protected = {(ROOT / f'logs/pilot08_{name}.sqlite3').resolve() for name in ('jobs', 'quality')}
        if paths[0] in protected or paths[1] in protected:
            raise ValueError('Usa bases propias del Piloto 09')
        registry = Registry()
        # Offline status/recovery do not depend on node availability or configuration.
        router = None
        if args.command in ('run', 'resume'):
            router = NodeRouter(registry, args.node or ['SHINY-01'])
        def factory(*call):
            if router is None:
                raise RuntimeError('Comando de solo consulta: inferencia deshabilitada')
            return router(*call)
        engine = Engine(args.jobs_db, registry, factory, mode='real')
        quality = QualityEngine(args.quality_db, registry, factory, mode='real')
        workflow = DynamicEngine(engine, quality, factory,
                                 retrieve=documentary_retriever(args.knowledge_db, router) if router else None)
        if args.command == 'list':
            print(json.dumps(workflow.list(), ensure_ascii=True, indent=2))
            return 0
        if args.command == 'run':
            job = workflow.create(args.task, max_words=args.max_words, web=args.web,
                                  documents=args.documents, queries=args.query, document=args.document,
                                  max_corrections=args.max_corrections)
            print('MODE: REAL | JOB: ' + job, file=sys.stderr, flush=True)
            state = workflow.run(job, max_tasks=args.max_tasks)
        elif args.command == 'status':
            print(json.dumps(workflow.status(args.job), ensure_ascii=True, indent=2))
            return 0
        elif args.command == 'recover':
            state = workflow.recover(args.job)
        else:
            state = workflow.run(args.job, retry_failed=args.retry_failed, max_tasks=args.max_tasks)
        print(json.dumps(summary(state), ensure_ascii=True, indent=2))
        return exit_code(state)
    except (ValueError, KeyError, OSError, RuntimeError, sqlite3.Error) as exc:
        print('ERROR: ' + str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
