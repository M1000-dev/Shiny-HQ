"""Application facade. All methods are called on workers, never on Qt's GUI thread."""
from pathlib import Path
import hashlib
from threading import Lock
from contextlib import closing
import json
import sqlite3
from src.registry import Registry, ROOT
from src.orchestration.engine import Engine
from src.orchestration.dynamic import DynamicEngine, documentary_retriever
from src.quality.engine import QualityEngine
from src.providers.routing import NodeRouter, inventory
from src.storage.knowledge import Knowledge
from src.desktop.state import project
from src.desktop import conversations
from src.tools.evidence import attachment, search_public, search_brave, NoRelevantEvidence
from src.tools.public_web import configured_provider
from src.tools.projects import wants_project
from src.tools.artifacts import export, wants_pdf, wants_python


class DesktopService:
    def __init__(self, root=ROOT, *, jobs=None, quality=None, knowledge=None, registry=None, factory=None, web_search=None):
        self.root = Path(root)
        self._export_lock = Lock()
        self.jobs = Path(jobs or self.root / 'logs/pilot09_jobs.sqlite3')
        self.quality_path = Path(quality or self.root / 'logs/pilot09_quality.sqlite3')
        self.knowledge = Path(knowledge or self.root / 'knowledge/knowledge.sqlite3')
        if len({p.resolve() for p in (self.jobs, self.quality_path, self.knowledge)}) != 3:
            raise ValueError('Biblioteca, trabajos y revisiones necesitan rutas diferentes')
        self.registry = registry or Registry(self.root)
        # Construction and offline reading work even when all nodes are disabled.
        def providers(*args):
            router = NodeRouter(self.registry, ['SHINY-01'])
            return router(*args)
        self.factory = factory or providers
        def retrieve(queries, document):
            if not self.knowledge.is_file():
                raise NoRelevantEvidence('Biblioteca local no disponible')
            return documentary_retriever(self.knowledge, NodeRouter(self.registry, ['SHINY-01']))(queries, document)
        self.engine = Engine(self.jobs, self.registry, self.factory, mode='real')
        self.quality = QualityEngine(self.quality_path, self.registry, self.factory, mode='real')
        self.public_provider = configured_provider()
        search = {'Wikipedia': search_public, 'Brave Search': search_brave}.get(self.public_provider)
        self.workflow = DynamicEngine(self.engine, self.quality, self.factory, retrieve=retrieve,
                                      web_search=(web_search or search) if self.registry.permissions.get('public_reference_search') is True else None)
        self.workflow.public_provider = self.public_provider
        with self.engine.tx() as c:
            c.execute('CREATE TABLE IF NOT EXISTS desktop_links(child TEXT PRIMARY KEY REFERENCES dynamic_jobs(id), parent TEXT NOT NULL REFERENCES dynamic_jobs(id), answer TEXT NOT NULL)')
            c.execute('CREATE TABLE IF NOT EXISTS desktop_artifacts(job TEXT REFERENCES dynamic_jobs(id), kind TEXT, record TEXT NOT NULL, PRIMARY KEY(job,kind))')

            conversations.initialize(c)

    def _conversation(self, parent, query=''):
        with self.engine.tx(read_only=True) as c:
            return conversations.context(c, parent, query)

    def transcript(self, job):
        with self.engine.tx(read_only=True) as c:
            return [dict(row) for row in conversations.transcript(c, job)]

    def create(self, request, documents='auto', words='', document='', parent='', answer='', *, attachment_path=None, web_query=None, continue_from=None):
        if parent:
            original = self.workflow.status(parent)
            if original['status'] != 'needs_clarification':
                raise ValueError('El trabajo original no solicita aclaración')
            if not answer.strip():
                raise ValueError('Escribe una respuesta a la aclaración')
            options = original['options']
            question = original['plan']['clarification']
            request = f"{original['request']}\n\nAclaración solicitada: {question}\nRespuesta del usuario: {answer.strip()}"
            job = self.workflow.create(request, max_words=options['max_words'], web='forbidden' if options['web_policy']=='forbidden' else None,
                                       documents=options['documents'], queries=options['queries'],
                                       document=options['document'], max_corrections=options['max_corrections'],
                                       conversation=options.get('conversation'))
            with self.engine.tx() as c:
                c.execute('INSERT INTO desktop_links VALUES(?,?,?)', (job, parent, answer.strip()))
        else:
            limit = None if not str(words).strip() else int(words)
            attached = attachment(attachment_path) if attachment_path else None
            project_export = wants_project(request)
            job = self.workflow.create(request, documents=documents, max_words=limit, document=document or None,
                                       web_query=web_query or None, attached=attached, pdf=wants_pdf(request),
                                       python_file=not project_export and wants_python(request), project_export=project_export,
                                       conversation=self._conversation(continue_from, request) if continue_from else None)
        with self.engine.tx() as c:
            conversations.register(c, job, parent or continue_from)
        return job

    def extend_sources(self, job, query):
        state = self.state(job)
        if not state['canRequestWeb'] or not query.strip():
            raise ValueError('La solicitud no permite esta ampliación')
        options = state['options']
        child = self.workflow.create(state['request'], documents=options['documents'],
            document=options['document'], max_words=options['max_words'], queries=options['queries'],
            conversation=options.get('conversation'), web_query=query, extend_from=job,
            max_corrections=options['max_corrections'])
        with self.engine.tx() as c:
            conversations.register(c, child, job)
        return child

    def run(self, job, retry=False, single_step=False):
        result = self.workflow.run(job, retry_failed=retry, max_tasks=1 if single_step else None)
        if result['status'] == 'reviewed_no_blockers':
            for option, kind in (('pdf','pdf'), ('python_file','py'), ('project_export','zip')):
                if not result['options'].get(option):
                    continue
                with self.engine.tx(read_only=True) as c:
                    exists = c.execute('SELECT 1 FROM desktop_artifacts WHERE job=? AND kind=?', (job,kind)).fetchone()
                if not exists:
                    try:
                        self.export_result(job, kind)
                    except Exception as exc:
                        # A reviewed answer remains intact even if its file export fails.
                        self._record_artifact(job, kind, {'kind':kind,'error':f'{type(exc).__name__}: {exc}'})
        return result

    def _record_artifact(self, job, kind, record):
        with self.engine.tx() as c:
            c.execute('INSERT OR REPLACE INTO desktop_artifacts VALUES(?,?,?)', (job, kind, json.dumps(record, ensure_ascii=False)))

    def verified_artifact(self, state, kind):
        if state['status'] != 'reviewed_no_blockers' or not state['final']:
            return None
        directory = self.root.resolve()/'outputs'/'shiny'
        for record in state['artifacts']:
            if record.get('kind') != kind or not record.get('path') or record.get('error'):
                continue
            path = Path(record['path'])
            if (path.parent != directory or directory.resolve() != directory or path.is_symlink()
                    or path.suffix != '.'+kind or not path.name.startswith(state['id'][:8]+'-')
                    or not path.is_file() or path.stat().st_size != record.get('size')):
                continue
            with path.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest() == record.get('sha256'):
                    return record
        return None

    def export_result(self, job, kind, *, regenerate=False):
        with self._export_lock:
            state = self.state(job)
            if not regenerate:
                existing = self.verified_artifact(state, kind)
                if existing:
                    return dict(existing, reused=True)
            record = export(state, self.root, kind)
            self._record_artifact(job, kind, record)
            return record

    def recover(self, job, confirmed=False):
        if not confirmed:
            raise ValueError('Confirma que el proceso anterior terminó antes de recuperar')
        return self.workflow.recover(job)

    def state(self, job):
        state = project(self.workflow.status(job))
        with self.engine.tx(read_only=True) as c:
            row = c.execute('SELECT parent FROM desktop_links WHERE child=?', (job,)).fetchone()
            state['parentJob'] = row['parent'] if row else ''
            thread = c.execute('SELECT root,previous,depth FROM desktop_threads WHERE job=?',(job,)).fetchone()
            state['chatId'] = thread['root'] if thread else job
            state['turn'] = thread['depth'] if thread else 1
            state['previousJob'] = thread['previous'] or '' if thread else ''
            state['canRequestWeb'] = (state['options']['web_policy'] != 'forbidden' and
                                      state['status'] in ('needs_evidence','needs_review','correction_limit') and
                                      not state['options'].get('attached'))
            state['artifacts'] = [json.loads(r['record']) for r in c.execute('SELECT record FROM desktop_artifacts WHERE job=? ORDER BY kind', (job,))]
        return state

    def history(self):
        with closing(sqlite3.connect(self.jobs.resolve().as_uri() + '?mode=ro', uri=True)) as c:
            c.row_factory = sqlite3.Row
            rows = c.execute('SELECT id,request,status,created,error,final FROM dynamic_jobs ORDER BY created DESC').fetchall()
        return [{**dict(r), 'title': r['request'][:110], 'final': json.loads(r['final']) if r['final'] else None} for r in rows]

    def history_index(self):
        """List only metadata; read a result on demand rather than copying all deliveries."""
        with self.engine.tx(read_only=True) as c:
            rows = c.execute('SELECT j.id,substr(j.request,1,110) AS title,j.status,j.created,j.error,j.final IS NOT NULL AS hasFinal,coalesce(t.root,j.id) AS chatId,coalesce(t.depth,1) AS turn,t.previous AS previousJob FROM dynamic_jobs j LEFT JOIN desktop_threads t ON t.job=j.id ORDER BY j.created DESC,j.rowid DESC').fetchall()
        return [dict(row) for row in rows]

    def final_result(self, job):
        with self.engine.tx(read_only=True) as c:
            row = c.execute('SELECT final FROM dynamic_jobs WHERE id=?', (job,)).fetchone()
        if not row or row['final'] is None:
            raise ValueError('No hay resultado final para este encargo')
        return json.loads(row['final'])

    def catalog(self):
        r = self.registry
        departments = []
        profiles = []
        for key, value in r.departments.items():
            agents = []
            for agent, config in r.agents.items():
                if config['department'] != key:
                    continue
                p = r.profile(agent)
                row = {'id': agent, 'department': key, 'model': p['name'], 'temperature': p['options']['temperature'],
                       'context': p['options']['num_ctx'], 'output': p['options']['num_predict'],
                       'think': json.dumps(p['think'], ensure_ascii=False), 'modelKey': config['model'],
                       'policyMode': p['inference_policy']['mode'], 'contextCeiling': p['inference_policy']['context_ceiling'],
                       'outputCeiling': p['inference_policy']['output_ceiling']}
                profiles.append(row)
                agents.append(row)
            departments.append({'id': key, 'name': key.title(), 'description': value['description'], 'agents': agents,
                                'models': ', '.join(dict.fromkeys(a['model'] for a in agents))})
        documents, fragments, library_error = [], 0, ''
        try:
            with Knowledge(self.knowledge, read_only=True) as k:
                documents = k.list_documents()
                for d in documents:
                    d['fragments'] = k.db.execute('SELECT count(*) FROM fragments WHERE document_id=?', (d['id'],)).fetchone()[0]
                fragments = sum(d['fragments'] for d in documents)
        except (OSError, sqlite3.Error) as exc:
            library_error = str(exc)
        return {'departments': departments, 'profiles': profiles, 'documents': documents,
                'documentCount': len(documents) if not library_error else -1,
                'fragmentCount': fragments if not library_error else -1, 'libraryError': library_error,
                'availableModels': [{'value': k, 'label': v['name']} for k, v in r.models.items() if v['kind']=='generation'],
                'publicSearchAvailable': self.workflow.web_search is not None, 'publicProvider': self.public_provider or ''}

    def update_profile(self, agent, model, mode, ceiling, temperature):
        with self.engine.tx() as c:
            if c.execute("SELECT 1 FROM dynamic_jobs WHERE status='running' LIMIT 1").fetchone():
                raise ValueError('No cambies modelos mientras hay un encargo en ejecución')
            self.registry.update_agent(agent, model=model, mode=mode, ceiling=ceiling, temperature=temperature)
        return self.catalog()

    def nodes(self, probe=inventory):
        nodes = []
        for key, value in self.registry.nodes.items():
            row = {'id': key, 'enabled': value.get('enabled') is True, 'connected': False, 'models': [], 'error': ''}
            if row['enabled'] and key == 'SHINY-01':
                try:
                    row['models'] = sorted(probe(value['url']))
                    row['connected'] = True
                except Exception as exc:
                    row['error'] = f'{type(exc).__name__}: {exc}'
            nodes.append(row)
        return nodes

    def inspect_document(self, document):
        with Knowledge(self.knowledge, read_only=True) as k:
            row = k.db.execute('SELECT id,title,source,sha256,text FROM documents WHERE id=?', (document,)).fetchone()
            if row is None:
                raise ValueError('Documento inexistente')
            fragments = [dict(r) for r in k.db.execute('SELECT id,ordinal,start_offset,end_offset,text FROM fragments WHERE document_id=? ORDER BY ordinal', (document,))]
            return {**dict(row), 'fragments': fragments}
