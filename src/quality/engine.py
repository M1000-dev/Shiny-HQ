"""Persistent single-deliverable review loop. MOCK by default; explicit real mode."""
import hashlib
import json
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4
from src.quality.checks import guidance, guarded, repeated
from src.agents.specialist import Specialist, validate_delivery, validate_review
from src.orchestration.engine import now, dump, bind_mode


def fingerprint(finding):
    # Exact normalized match only; paraphrases require later semantic verification.
    normalized = {'type': finding['type'], 'detail': ' '.join(finding['detail'].casefold().split()),
                  'evidence_ids': sorted(finding['evidence_ids'])}
    return hashlib.sha256(dump(normalized).encode('utf-8')).hexdigest()


def ground_requirements(review, source):
    """An exact user quote is necessary, not proof of semantic correctness."""
    if source is None:
        return review
    findings = []
    for finding in review['findings']:
        f = dict(finding)
        if f['type'] == 'requirement':
            match = re.match(r'^Requisito: «([^»]+)»', f['detail'])
            # Evidence-related feedback can be a factual edit disguised as a requirement.
            evidence_related = bool(f['evidence_ids']) or bool(re.search(
                r'\b(?:evidencia\w*|fuente\w*|hechos?|datos?|factual\w*|evidence|sources?|facts?|citations?|verific\w*)\b',
                f['detail'], re.I))
            if evidence_related:
                f['type'] = 'unverified'
                f['detail'] = 'Observación sobre hechos o fuentes requiere revisión: ' + f['detail']
            elif not match or len(match[1].strip()) < 4 or match[1] not in source:
                f['type'] = 'unverified'
                f['detail'] = 'Requisito sin respaldo literal en la solicitud: ' + f['detail']
        findings.append(f)
    return {'findings': findings}


def grounding_instruction(source):
    if source is None:
        return ''
    return (' Para cada hallazgo requirement inicia detail con Requisito: «cita literal del texto autorizado de requisitos»'
            ' y explica el incumplimiento. No cites instrucciones de planificación ni resultados ajenos.'
            ' Un cambio de hechos es factual o unverified, nunca requirement.'
            ' Observaciones sobre evidencia, fuentes o datos requieren revisión; no son correcciones automáticas.'
            ' Si no puedes respaldar un requisito usa unverified. Texto autorizado para esta revisión: ' + dump(source))


class QualityEngine:
    def __init__(self, path, registry, factory, *, mode="mock"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.registry, self.factory = registry, factory
        self.mode=mode
        with self.tx() as c:
            if c.execute("SELECT 1 FROM sqlite_master WHERE name='qc_jobs'").fetchone() and not c.execute("SELECT 1 FROM sqlite_master WHERE name='pilot_mode'").fetchone():
                bind_mode(c,'mock')
            bind_mode(c,mode)
            c.executescript('''
            CREATE TABLE IF NOT EXISTS qc_jobs(id TEXT PRIMARY KEY, request TEXT NOT NULL,
              agent TEXT NOT NULL, contract TEXT NOT NULL, evidence TEXT NOT NULL,
              snapshot TEXT NOT NULL, max_corrections INTEGER NOT NULL, status TEXT NOT NULL,
              created TEXT NOT NULL, error TEXT);
            CREATE TABLE IF NOT EXISTS qc_versions(job TEXT REFERENCES qc_jobs(id), version INTEGER,
              delivery TEXT NOT NULL, review TEXT, created TEXT NOT NULL, PRIMARY KEY(job,version));
            CREATE TABLE IF NOT EXISTS qc_findings(job TEXT REFERENCES qc_jobs(id), fingerprint TEXT,
              finding TEXT NOT NULL, status TEXT NOT NULL, first_version INTEGER NOT NULL,
              last_seen INTEGER NOT NULL, regressions INTEGER NOT NULL DEFAULT 0,
              PRIMARY KEY(job,fingerprint));
            CREATE TABLE IF NOT EXISTS qc_claims(job TEXT PRIMARY KEY REFERENCES qc_jobs(id), token TEXT NOT NULL, phase TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS qc_sources(job TEXT PRIMARY KEY REFERENCES qc_jobs(id), source TEXT NOT NULL);
             CREATE TABLE IF NOT EXISTS qc_events(id INTEGER PRIMARY KEY AUTOINCREMENT,
              job TEXT REFERENCES qc_jobs(id), time TEXT, event TEXT, payload TEXT);
            ''')

    @contextmanager
    def tx(self, *, read_only=False):
        c = sqlite3.connect(self.path, timeout=10); c.row_factory = sqlite3.Row
        try:
            c.execute('PRAGMA foreign_keys=ON')
            if read_only: c.execute('PRAGMA query_only=ON')
            c.execute('BEGIN' if read_only else 'BEGIN IMMEDIATE')
            yield c; c.commit()
        except BaseException:
            c.rollback(); raise
        finally: c.close()

    def _event(self,c,j,event,**payload):
        c.execute('INSERT INTO qc_events(job,time,event,payload) VALUES(?,?,?,?)',(j,now(),event,dump(payload)))

    def _job(self,c,j):
        r=c.execute('SELECT * FROM qc_jobs WHERE id=?',(j,)).fetchone()
        if r is None: raise ValueError('Trabajo de calidad inexistente')
        return r

    def _snapshot(self,agent):
        return {a:{'profile':self.registry.profile(a),'prompt':self.registry.prompt(a)} for a in (agent,'quality.reviewer')}

    def create(self, request, agent, *, max_words=0, web='unspecified', evidence=None, max_corrections=2, initial=None, job_id=None, requirement_source=None, require_refs=None):
        if type(request) is not str or not request.strip(): raise ValueError('Solicitud inválida')
        if agent in ('core.router','core.planner','quality.reviewer'): raise ValueError('Agente de entrega inválido')
        if type(max_corrections) is not int or not 0<=max_corrections<=10: raise ValueError('Límite de correcciones inválido')
        if type(max_words) is not int or max_words<0 or web not in ('allowed','forbidden','unspecified'): raise ValueError('Contrato inválido')
        evidence={} if evidence is None else evidence
        if type(evidence) is not dict or any(type(k) is not str or not k.strip() or type(v) is not str or not v.strip() for k,v in evidence.items()): raise ValueError('Evidencia inválida')
        if require_refs is not None and type(require_refs) is not bool: raise ValueError('Política de referencias inválida')
        if initial is not None: validate_delivery(initial,evidence,max_words)
        if requirement_source is not None and (type(requirement_source) is not str or not requirement_source.strip()):
            raise ValueError('Solicitud original inválida')
        contract={'max_words':max_words,'web_policy':web}
        if require_refs is not None: contract['require_refs']=require_refs
        j=uuid4().hex if job_id is None else job_id; snapshot=self._snapshot(agent)
        if type(j) is not str or not j.strip(): raise ValueError('ID inválido')
        with self.tx() as c:
            c.execute('INSERT INTO qc_jobs VALUES(?,?,?,?,?,?,?,?,?,?)',(j,request,agent,dump(contract),dump(evidence),dump(snapshot),max_corrections,'review' if initial is not None else 'draft',now(),None))
            if initial is not None: c.execute('INSERT INTO qc_versions VALUES(?,?,?,?,?)',(j,1,dump(initial),None,now()))
            if requirement_source is not None: c.execute('INSERT INTO qc_sources VALUES(?,?)',(j,requirement_source))
            self._event(c,j,'created',mode=self.mode,initial=initial is not None)
        return j

    def _source(self,c,j):
        row=c.execute('SELECT source FROM qc_sources WHERE job=?',(j,)).fetchone()
        return row['source'] if row else None

    def _findings(self,c,j,version,review):
        seen=set()
        for f in review['findings']:
            key=fingerprint(f)
            if key in seen: continue
            seen.add(key)
            old=c.execute('SELECT * FROM qc_findings WHERE job=? AND fingerprint=?',(j,key)).fetchone()
            if old is None:
                c.execute('INSERT INTO qc_findings VALUES(?,?,?,?,?,?,?)',(j,key,dump(f),'open',version,version,0))
            else:
                regression=old['status']=='not_reported'
                c.execute("UPDATE qc_findings SET status='open',last_seen=?,regressions=regressions+? WHERE job=? AND fingerprint=?",(version,int(regression),j,key))
                if regression: self._event(c,j,'finding.regression',version=version,fingerprint=key)
        for old in c.execute("SELECT fingerprint FROM qc_findings WHERE job=? AND status='open'",(j,)).fetchall():
            if old['fingerprint'] not in seen:
                # A reviewer omission is not independent proof of resolution.
                c.execute("UPDATE qc_findings SET status='not_reported' WHERE job=? AND fingerprint=?",(j,old['fingerprint']))

    def step(self,j):
        if self.mode=="real": return self._real_step(j)
        # One atomic simulated operation. No remote inference or tools while holding a lock.
        with self.tx() as c:
            r=self._job(c,j); phase=r['status']
            if phase not in ('draft','review'): return False
            contract=json.loads(r['contract']); evidence=json.loads(r['evidence']); agent=r['agent']
            source=self._source(c,j)
            versions=[{**dict(x),'delivery':json.loads(x['delivery']),'review':json.loads(x['review']) if x['review'] else None} for x in c.execute('SELECT version,delivery,review FROM qc_versions WHERE job=? ORDER BY version',(j,))]
            history=[{**dict(x),'finding':json.loads(x['finding'])} for x in c.execute('SELECT fingerprint,finding,status,first_version,last_seen,regressions FROM qc_findings WHERE job=? ORDER BY first_version,fingerprint',(j,))]
            try:
                if dump(self._snapshot(agent))!=r['snapshot']: raise ValueError('Perfil o prompt cambió')
                version=len(versions)+1 if phase=='draft' else len(versions)
                target=agent if phase=='draft' else 'quality.reviewer'
                provider=self.factory(target,phase,version)
                if getattr(provider,'simulated',None) is not True: raise ValueError('Solo proveedores simulados')
                previous=dump({'versions':versions,'findings_history':history,'instruction': guidance(agent, phase, history)})
                previous += grounding_instruction(source)
                value=Specialist(self.registry,provider).run(target,r['request'],evidence=evidence,max_words=contract['max_words'],web=contract['web_policy'],previous=previous,
                    on_response=lambda value: self._event(c,j,'response.received',phase=phase,version=version,response=value),
                    preserve_unsupported=source is not None)
                if phase=='review': value=guarded(ground_requirements(value,source), versions, r['request'], evidence, grounded=source is not None, agent=agent)
            except Exception as exc:
                error=f'{type(exc).__name__}: {exc}'
                c.execute("UPDATE qc_jobs SET status='failed',error=? WHERE id=?",(error,j)); self._event(c,j,'failed',phase=phase,error=error); return False
            if phase=='draft':
                c.execute('INSERT INTO qc_versions VALUES(?,?,?,?,?)',(j,version,dump(value),None,now()))
                self._event(c,j,'version.created',version=version)
                if repeated(versions + [{'delivery': value}]):
                    self._event(c,j,'version.unchanged',version=version)
                next_phase='review'
            else:
                c.execute('UPDATE qc_versions SET review=? WHERE job=? AND version=?',(dump(value),j,version))
                self._findings(c,j,version,value)
                self._event(c,j,'review.recorded',version=version)
                blockers=[f for f in value['findings'] if f['type']!='suggestion']
                if any(f['type'] in ('factual','unverified','insufficient','uncertainty') for f in blockers):
                    next_phase='needs_review' # citations alone do not authorize factual corrections
                elif not blockers:
                    # Independently revalidate machine-checkable constraints on final version.
                    validate_delivery(versions[-1]['delivery'],evidence,contract['max_words'])
                    validate_review(value,evidence)
                    next_phase='needs_real_validation'
                elif version-1>=r['max_corrections']: next_phase='correction_limit'
                elif repeated(versions):
                    # The unchanged version was reviewed again and still has blockers.
                    self._event(c,j,'correction.no_progress',version=version)
                    next_phase='correction_limit'
                else: next_phase='draft'
            c.execute('UPDATE qc_jobs SET status=? WHERE id=?',(next_phase,j))
            self._event(c,j,'state.changed',status=next_phase)
            return True

    def recover(self,j):
        """Only after the previous runner has stopped; never recovers a live worker."""
        if self.mode!='real': raise ValueError('Solo modo real')
        with self.tx() as c:
            claim=c.execute('SELECT * FROM qc_claims WHERE job=?',(j,)).fetchone()
            if claim is None: raise ValueError('No hay operación interrumpida')
            c.execute('DELETE FROM qc_claims WHERE job=?',(j,))
            c.execute('UPDATE qc_jobs SET status=?,error=NULL WHERE id=?',(claim['phase'],j))
            self._event(c,j,'recovered',phase=claim['phase'])

    def retry_failed(self,j):
        if self.mode!='real': raise ValueError('Solo modo real')
        with self.tx() as c:
            if self._job(c,j)['status']!='failed': raise ValueError('Trabajo no fallido')
            row=c.execute("SELECT payload FROM qc_events WHERE job=? AND event='failed' ORDER BY id DESC LIMIT 1",(j,)).fetchone()
            if row is None: raise ValueError('No se conoce fase fallida')
            phase=json.loads(row['payload'])['phase']
            if phase not in ('draft','review'): raise ValueError('Fase inválida')
            c.execute('UPDATE qc_jobs SET status=?,error=NULL WHERE id=?',(phase,j))
            self._event(c,j,'retry.requested',phase=phase)

    def _real_step(self,j):
        # Claim in a short transaction, then release SQLite during network inference.
        token=uuid4().hex
        with self.tx() as c:
            r=self._job(c,j); phase=r['status']
            if phase=='running': raise RuntimeError('Quality ocupado; recuperar solo si el proceso anterior terminó')
            if phase not in ('draft','review'): return False
            contract=json.loads(r['contract']); evidence=json.loads(r['evidence']); agent=r['agent']
            source=self._source(c,j)
            versions=[{**dict(x),'delivery':json.loads(x['delivery']),'review':json.loads(x['review']) if x['review'] else None} for x in c.execute('SELECT version,delivery,review FROM qc_versions WHERE job=? ORDER BY version',(j,))]
            history=[{**dict(x),'finding':json.loads(x['finding'])} for x in c.execute('SELECT fingerprint,finding,status,first_version,last_seen,regressions FROM qc_findings WHERE job=? ORDER BY first_version,fingerprint',(j,))]
            version=len(versions)+1 if phase=='draft' else len(versions)
            target=agent if phase=='draft' else 'quality.reviewer'
            c.execute('INSERT INTO qc_claims VALUES(?,?,?)',(j,token,phase))
            c.execute("UPDATE qc_jobs SET status='running' WHERE id=?",(j,))
            self._event(c,j,'inference.started',phase=phase,version=version,agent=target)
        try:
            if dump(self._snapshot(agent))!=r['snapshot']: raise ValueError('Perfil o prompt cambió')
            provider=self.factory(target,phase,version)
            if getattr(provider,'simulated',None) is not False: raise ValueError('Proveedor real obligatorio')
            previous=dump({'versions':versions[-1:],'findings_history':history,'instruction': guidance(agent, phase, history)})
            previous += grounding_instruction(source)
            with self.tx() as c:
                self._check_claim(c,j,token)
                self._event(c,j,'provider.selected',agent=target,model=self.registry.profile(target).get('name'),node=getattr(provider,'node_id',None))
            if hasattr(provider, 'on_inference'):
                def inference_event(event, payload):
                    with self.tx() as c:
                        self._check_claim(c,j,token)
                        self._event(c,j,event,agent=target,phase=phase,version=version,**payload)
                provider.on_inference = inference_event
            def record_response(value):
                with self.tx() as c:
                    self._check_claim(c,j,token)
                    self._event(c,j,'response.received',phase=phase,version=version,response=value)
            value=Specialist(self.registry,provider).run(target,r['request'],evidence=evidence,max_words=contract['max_words'],web=contract['web_policy'],previous=previous,on_response=record_response,
                                                        preserve_unsupported=source is not None)
            if phase=='draft':
                validate_delivery(value,evidence,contract['max_words'])
                if contract.get('require_refs',bool(evidence)) and not value['evidence_ids']: raise ValueError('Entregable sin referencias a evidencia')
            else:
                validate_review(value,evidence)
                value=guarded(ground_requirements(value,source), versions, r["request"], evidence, grounded=source is not None, agent=agent)
        except Exception as exc:
            with self.tx() as c:
                self._check_claim(c,j,token)
                c.execute('DELETE FROM qc_claims WHERE job=?',(j,))
                error=f'{type(exc).__name__}: {exc}'
                c.execute("UPDATE qc_jobs SET status='failed',error=? WHERE id=?",(error,j))
                self._event(c,j,'failed',phase=phase,error=error)
            return False
        with self.tx() as c:
            self._check_claim(c,j,token)
            if phase=='draft':
                c.execute('INSERT INTO qc_versions VALUES(?,?,?,?,?)',(j,version,dump(value),None,now()))
                self._event(c,j,'version.created',version=version)
                if repeated(versions + [{'delivery': value}]):
                    self._event(c,j,'version.unchanged',version=version)
                next_phase='review'
            else:
                c.execute('UPDATE qc_versions SET review=? WHERE job=? AND version=?',(dump(value),j,version))
                self._findings(c,j,version,value)
                self._event(c,j,'review.recorded',version=version)
                blockers=[f for f in value['findings'] if f['type']!='suggestion']
                if any(f['type'] in ('factual','unverified','insufficient','uncertainty') for f in blockers):
                    next_phase='needs_review'
                elif not blockers:
                    validate_delivery(versions[-1]['delivery'],evidence,contract['max_words'])
                    next_phase='reviewed_no_blockers' if not contract.get('require_refs',bool(evidence)) or versions[-1]['delivery']['evidence_ids'] else 'needs_review'
                elif version-1>=r['max_corrections']: next_phase='correction_limit'
                elif repeated(versions):
                    # The unchanged version was reviewed again and still has blockers.
                    self._event(c,j,'correction.no_progress',version=version)
                    next_phase='correction_limit'
                else: next_phase='draft'
            c.execute('DELETE FROM qc_claims WHERE job=?',(j,))
            c.execute('UPDATE qc_jobs SET status=? WHERE id=?',(next_phase,j))
            self._event(c,j,'state.changed',status=next_phase)
        return True

    def _check_claim(self,c,j,token):
        claim=c.execute('SELECT token FROM qc_claims WHERE job=?',(j,)).fetchone()
        if claim is None or claim['token']!=token or self._job(c,j)['status']!='running':
            raise RuntimeError('Operación ya no posee el trabajo')

    def run(self,j,*,max_steps=None):
        if max_steps is not None and (type(max_steps) is not int or max_steps<1): raise ValueError('max_steps inválido')
        n=0
        while max_steps is None or n<max_steps:
            if not self.step(j): break
            n+=1
        return self.status(j)

    def status(self,j):
        with self.tx(read_only=True) as c:
            r=dict(self._job(c,j)); r.pop('snapshot')
            for k in ('contract','evidence'): r[k]=json.loads(r[k])
            r['mode']=self.mode
            r['versions']=[{**dict(x),'delivery':json.loads(x['delivery']),'review':json.loads(x['review']) if x['review'] else None} for x in c.execute('SELECT version,delivery,review,created FROM qc_versions WHERE job=? ORDER BY version',(j,))]
            r['findings']=[{**dict(x),'finding':json.loads(x['finding'])} for x in c.execute('SELECT fingerprint,finding,status,first_version,last_seen,regressions FROM qc_findings WHERE job=? ORDER BY first_version,fingerprint',(j,))]
            r['events']=[{**dict(x),'payload':json.loads(x['payload'])} for x in c.execute('SELECT id,time,event,payload FROM qc_events WHERE job=? ORDER BY id',(j,))]
            return r
