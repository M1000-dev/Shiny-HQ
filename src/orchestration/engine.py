"""Persistent, sequential orchestration. MOCK by default; explicit real mode; no tool execution."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from src.agents.core.contracts import validate_plan
from src.policies.engine import enforce
from src.agents.specialist import Specialist

AGENTS = {'core':'core.assistant','research':'research.researcher','education':'education.tutor',
          'creative':'creative.writer','development':'development.programmer','productivity':'productivity.planner',
          'business':'business.strategist','security':'security.auditor','data':'data.analyst','quality':'quality.reviewer'}

def now(): return datetime.now(timezone.utc).isoformat()
def dump(value): return json.dumps(value, ensure_ascii=False, sort_keys=True)

def bind_mode(c, mode):
    if mode not in ('mock', 'real'): raise ValueError('Modo inválido')
    c.execute('CREATE TABLE IF NOT EXISTS pilot_mode (id INTEGER PRIMARY KEY CHECK(id=1), mode TEXT NOT NULL)')
    c.execute('INSERT OR IGNORE INTO pilot_mode VALUES(1,?)',(mode,))
    if c.execute('SELECT mode FROM pilot_mode WHERE id=1').fetchone()[0]!=mode:
        raise ValueError('Base de datos pertenece a otro modo')

class Engine:
    def __init__(self, path, registry, provider_factory, *, mode="mock"):
        self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True)
        self.registry=registry; self.provider_factory=provider_factory; self.mode=mode
        with self.tx() as c:
            # Existing unmarked databases are legacy MOCK, never silently relabel them.
            if c.execute("SELECT 1 FROM sqlite_master WHERE name='jobs'").fetchone() and not c.execute("SELECT 1 FROM sqlite_master WHERE name='pilot_mode'").fetchone():
                bind_mode(c,'mock')
            bind_mode(c,mode)
            c.executescript('''
            CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, request TEXT NOT NULL, plan TEXT NOT NULL,
              evidence TEXT NOT NULL, status TEXT NOT NULL, owner TEXT, created TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS tasks(job TEXT NOT NULL REFERENCES jobs(id), step INTEGER NOT NULL,
              agent TEXT NOT NULL, deps TEXT NOT NULL, profile TEXT NOT NULL, prompt TEXT NOT NULL,
              status TEXT NOT NULL, result TEXT, PRIMARY KEY(job,step));
            CREATE TABLE IF NOT EXISTS attempts(job TEXT NOT NULL, step INTEGER NOT NULL, attempt INTEGER NOT NULL,
              status TEXT NOT NULL, started TEXT NOT NULL, finished TEXT, result TEXT, error TEXT,
              PRIMARY KEY(job,step,attempt), FOREIGN KEY(job,step) REFERENCES tasks(job,step));
            CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT, job TEXT NOT NULL REFERENCES jobs(id),
              time TEXT NOT NULL, event TEXT NOT NULL, step INTEGER, payload TEXT NOT NULL);
            ''')
    @contextmanager
    def tx(self, *, read_only=False):
        c=sqlite3.connect(self.path,timeout=10); c.row_factory=sqlite3.Row
        try:
            c.execute('PRAGMA foreign_keys=ON')
            if read_only: c.execute('PRAGMA query_only=ON')
            c.execute('BEGIN' if read_only else 'BEGIN IMMEDIATE')
            yield c; c.commit()
        except BaseException:
            c.rollback(); raise
        finally: c.close()
    def event(self,c,job,event,step=None,**payload):
        c.execute('INSERT INTO events(job,time,event,step,payload) VALUES(?,?,?,?,?)',(job,now(),event,step,dump(payload)))
    def create(self,request,plan,*,web='unspecified',max_words=0,evidence=None,job_id=None,delivery_agent=None):
        if type(request) is not str or not request.strip(): raise ValueError('Solicitud vacía')
        plan=enforce(validate_plan(plan,self.registry.departments),web=web,max_words=max_words)
        if evidence is None: evidence={}
        if type(evidence) is not dict or any(type(k) is not str or not k.strip() or type(v) is not str or not v.strip() for k,v in evidence.items()): raise ValueError('Evidencia inválida')
        steps=plan['steps'] if plan['mode']!='direct' else [{'area':'core','depends_on':[]}]
        if delivery_agent is not None and not (plan['mode']=='direct' and delivery_agent=='core.coordinator'):
            raise ValueError('Override permitido solo para consolidación Core directa')
        job=uuid4().hex if job_id is None else job_id
        if type(job) is not str or not job.strip(): raise ValueError('ID inválido')
        status='needs_clarification' if plan['mode']=='clarify' else 'queued'
        with self.tx() as c:
            c.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?)',(job,request,dump(plan),dump(evidence),status,None,now()))
            for i,s in enumerate(steps,1):
                agent=delivery_agent or AGENTS[s['area']]
                c.execute('INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?)',(job,i,agent,dump(s['depends_on']),dump(self.registry.profile(agent)),self.registry.prompt(agent),'pending',None))
            self.event(c,job,'job.created',mode=self.mode,status=status)
        return job
    def _job(self,c,job):
        row=c.execute('SELECT * FROM jobs WHERE id=?',(job,)).fetchone()
        if row is None: raise ValueError('Trabajo inexistente')
        return row
    def _owned(self,c,job,owner):
        row=self._job(c,job)
        if row['owner']!=owner or row['status']!='running': raise RuntimeError('Ejecución ya no posee el trabajo')
        return row
    def recover(self,job):
        """Explicit recovery ONLY after confirming the former runner stopped."""
        with self.tx() as c:
            j=self._job(c,job)
            if j['status']!='running': raise ValueError('Solo se recuperan trabajos running')
            c.execute("UPDATE attempts SET status='interrupted',finished=? WHERE job=? AND status='running'",(now(),job))
            c.execute("UPDATE tasks SET status='pending' WHERE job=? AND status='running'",(job,))
            c.execute("UPDATE jobs SET status='paused',owner=NULL WHERE id=?",(job,)); self.event(c,job,'job.recovered')
    def run(self,job,*,pause_after=None,retry_failed=False):
        if pause_after is not None and (type(pause_after) is not int or pause_after<1): raise ValueError('pause_after debe ser positivo')
        owner=uuid4().hex
        with self.tx() as c:
            j=self._job(c,job)
            allowed={'queued','paused'} | ({'failed'} if retry_failed else set())
            if j['status'] not in allowed: raise ValueError('Estado no ejecutable: '+j['status'])
            if j['status']=='failed': c.execute("UPDATE tasks SET status='pending' WHERE job=? AND status='failed'",(job,))
            c.execute("UPDATE jobs SET status='running',owner=? WHERE id=?",(owner,job)); self.event(c,job,'job.started')
        completed=0
        while True:
            with self.tx() as c:
                j=self._owned(c,job,owner); plan=json.loads(j['plan']); evidence=json.loads(j['evidence'])
                rows=list(c.execute('SELECT * FROM tasks WHERE job=? ORDER BY step',(job,)))
                done={r['step']:json.loads(r['result']) for r in rows if r['status']=='done'}
                pending=[r for r in rows if r['status']=='pending']
                if not pending:
                    if len(done)!=len(rows): raise RuntimeError('Estado de tareas inconsistente; recuperar trabajo')
                    final='needs_real_validation' if self.mode=='mock' else 'executed'
                    c.execute("UPDATE jobs SET status=?,owner=NULL WHERE id=?",(final,job)); self.event(c,job,'job.finished',status=final); break
                if pause_after is not None and completed>=pause_after:
                    c.execute("UPDATE jobs SET status='paused',owner=NULL WHERE id=?",(job,)); self.event(c,job,'job.paused'); break
                step=next((r for r in pending if all(d in done for d in json.loads(r['deps']))),None)
                if step is None: raise RuntimeError('No hay tareas ejecutables')
                i=step['step']; agent=step['agent']; deps=json.loads(step['deps'])
                attempt=c.execute('SELECT COALESCE(MAX(attempt),0)+1 FROM attempts WHERE job=? AND step=?',(job,i)).fetchone()[0]
                c.execute('INSERT INTO attempts VALUES(?,?,?,?,?,?,?,?)',(job,i,attempt,'running',now(),None,None,None))
                c.execute("UPDATE tasks SET status='running' WHERE job=? AND step=?",(job,i)); self.event(c,job,'task.started',i,agent=agent,attempt=attempt,**({'model':json.loads(step['profile']).get('name')} if self.mode=='real' else {}))
                previous=dump([{'step':d,'result':done[d]} for d in deps]) if deps else None
                request=j['request']
            try:
                # Snapshot protects against silently changing prompts/model config during resume.
                if dump(self.registry.profile(agent))!=step['profile'] or self.registry.prompt(agent)!=step['prompt']:
                    raise ValueError('Perfil o prompt cambió desde la creación del trabajo')
                provider=self.provider_factory(agent,i,attempt)
                if getattr(provider,'simulated',None) is not (self.mode=='mock'): raise ValueError('Proveedor incompatible con modo '+self.mode)
                with self.tx() as c:
                    self._owned(c,job,owner)
                    self.event(c,job,'provider.selected',i,agent=agent,model=json.loads(step['profile']).get('name'),node=getattr(provider,'node_id',None))
                if hasattr(provider, 'on_inference'):
                    def inference_event(event, payload):
                        with self.tx() as c:
                            self._owned(c,job,owner)
                            self.event(c,job,event,i,agent=agent,**payload)
                    provider.on_inference = inference_event
                def record_response(value):
                    with self.tx() as c:
                        self._owned(c,job,owner)
                        c.execute('UPDATE attempts SET result=? WHERE job=? AND step=? AND attempt=?',(dump(value),job,i,attempt))
                        self.event(c,job,'task.response_received',i,attempt=attempt)
                result=Specialist(self.registry,provider).run(agent,request,evidence=evidence,previous=previous,max_words=plan['max_words'],web=plan['web_policy'],on_response=record_response)
                if self.mode=='real' and agent=='research.researcher' and evidence and not result['evidence_ids']:
                    raise ValueError('Entregable sin referencias a evidencia')
            except Exception as exc:
                with self.tx() as c:
                    self._owned(c,job,owner)
                    error=f'{type(exc).__name__}: {exc}'
                    c.execute("UPDATE attempts SET status='failed',finished=?,error=? WHERE job=? AND step=? AND attempt=?",(now(),error,job,i,attempt))
                    c.execute("UPDATE tasks SET status='failed' WHERE job=? AND step=?",(job,i))
                    c.execute("UPDATE jobs SET status='failed',owner=NULL WHERE id=?",(job,)); self.event(c,job,'task.failed',i,error=error,attempt=attempt)
                break
            with self.tx() as c:
                self._owned(c,job,owner)
                c.execute("UPDATE attempts SET status='done',finished=?,result=? WHERE job=? AND step=? AND attempt=?",(now(),dump(result),job,i,attempt))
                c.execute("UPDATE tasks SET status='done',result=? WHERE job=? AND step=?",(dump(result),job,i)); self.event(c,job,'task.finished',i,attempt=attempt)
                if agent=='quality.reviewer' and any(f['type']!='suggestion' for f in result['findings']):
                    c.execute("UPDATE jobs SET status='needs_review',owner=NULL WHERE id=?",(job,)); self.event(c,job,'job.review_required',i); break
            completed+=1
        return self.status(job)
    def status(self,job):
        with self.tx(read_only=True) as c:
            j=dict(self._job(c,job)); j.pop('owner'); j['plan']=json.loads(j['plan']); j['evidence']=json.loads(j['evidence']); j['mode']=self.mode
            j['tasks']=[]
            for row in c.execute('SELECT step,agent,deps,status,result FROM tasks WHERE job=? ORDER BY step',(job,)):
                t=dict(row); t['deps']=json.loads(t['deps']); t['result']=json.loads(t['result']) if t['result'] is not None else None; j['tasks'].append(t)
            j['attempts']=[{**dict(r),'result':json.loads(r['result']) if r['result'] is not None else None} for r in c.execute('SELECT step,attempt,status,started,finished,error,result FROM attempts WHERE job=? ORDER BY step,attempt',(job,))]
            j['events']=[{**dict(r),'payload':json.loads(r['payload'])} for r in c.execute('SELECT id,time,event,step,payload FROM events WHERE job=? ORDER BY id',(job,))]
            return j
    def list(self):
        with self.tx() as c: return [dict(r) for r in c.execute('SELECT id,status,created FROM jobs ORDER BY created DESC')]
