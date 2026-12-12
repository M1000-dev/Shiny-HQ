"""Pure projection of persisted backend facts into UI state (no simulated activity)."""
from datetime import datetime, timezone
import json

LABELS = {'idle': 'En espera', 'planning': 'Planificando', 'processing': 'Procesando',
          'retrieving': 'Recuperando evidencia', 'reviewing': 'Revisando', 'correcting': 'Corrigiendo',
          'completed': 'Completado', 'clarification': 'Requiere aclaración', 'review': 'Requiere revisión',
          'error': 'Error', 'disconnected': 'Desconectado', 'paused': 'En pausa', 'awaiting_review': 'En revisión', 'planned': 'Plan listo', 'pending': 'Pendiente'}
TERMINAL = {'reviewed_no_blockers': 'completed', 'needs_clarification': 'clarification',
            'needs_review': 'review', 'needs_evidence': 'review', 'correction_limit': 'review',
            'failed': 'error', 'planning_failed': 'error', 'paused': 'paused', 'needs_real_validation': 'review'}
EVENT_NAMES = {'request.accepted': 'Solicitud guardada', 'workflow.started': 'Ejecución iniciada',
    'planning.started': 'Core está planificando', 'plan.proposed': 'Propuesta de Core registrada',
    'plan.validated': 'Plan validado', 'plan.rejected': 'Plan rechazado; se solicita corrección', 'retrieval.started': 'Recuperación documental iniciada',
    'attachment.loaded': 'Adjunto leído', 'web.started': 'Búsqueda pública iniciada', 'web.finished': 'Referencias públicas recuperadas', 'retrieval.irrelevant': 'Biblioteca sin coincidencias pertinentes',
    'retrieval.finished': 'Evidencia recuperada', 'retrieval.skipped': 'No requiere recuperación',
    'task.created': 'Tarea creada', 'task.reviewed': 'Entrega revisada', 'workflow.state': 'Estado del trabajo',
    'workflow.recovered': 'Trabajo recuperado', 'job.created': 'Ejecución preparada',
    'job.started': 'Especialista iniciado', 'task.started': 'Generando entrega',
    'provider.selected': 'Proveedor seleccionado', 'task.response_received': 'Respuesta recibida',
    'task.finished': 'Entrega guardada', 'task.failed': 'Error del especialista',
    'job.finished': 'Especialista finalizado', 'created': 'Revisión preparada',
    'inference.started': 'Inferencia de Quality', 'response.received': 'Respuesta de revisión recibida',
    'version.created': 'Nueva versión guardada', 'review.recorded': 'Revisión registrada',
    'state.changed': 'Estado de Quality', 'failed': 'Error de Quality',
    'retry.requested': 'Reintento solicitado', 'recovered': 'Operación recuperada',
    'finding.regression': 'Hallazgo reaparecido', 'version.unchanged': 'Versión sin cambios',
    'correction.no_progress': 'Corrección sin progreso',
    'inference.budget': 'Recursos de inferencia', 'inference.metrics': 'Medición de inferencia',
    'inference.retry': 'Reintento con más espacio'}



DEPARTMENTS = {'core': 'Core', 'quality': 'Quality', 'knowledge': 'Biblioteca',
    'research': 'Research', 'education': 'Education', 'development': 'Development',
    'security': 'Security', 'creative': 'Creative', 'business': 'Business',
    'data': 'Data', 'productivity': 'Productivity'}

def compact_view(state):
    fields = ('id','request','status','visual','visualLabel','activeAgent','activityMessage',
              'friendlyError','plan','final','error','completedTasks','totalTasks','elapsedSeconds',
              'corrections','findings','departmentStates','parentJob','artifacts','chatId','turn','previousJob','canRequestWeb')
    result = {key: state.get(key) for key in fields}
    result['versionCount'] = len(state.get('versions', []))
    return result


def needs_periodic_snapshot(selected, state):
    return bool(selected) and (state.get('id') != selected or state.get('status') in ('queued','running'))


def department_name(agent):
    return DEPARTMENTS.get((agent or '').split('.')[0], 'Shiny')


def friendly_error(error):
    error = error or ''
    if error.startswith('Quality · '): return error
    if 'Inferencia incompleta o truncada' in error:
        return 'La respuesta del modelo quedó incompleta. Las entregas anteriores se conservan.'
    if 'Contexto estimado insuficiente' in error:
        return 'El encargo necesita más espacio del disponible. Las entregas anteriores se conservan; prueba dividir la tarea o ajustar el límite del modelo.'
    if 'Perfil o prompt cambió' in error:
        return 'La configuración cambió desde que se creó este encargo. Inicia uno nuevo.'
    if 'Sin nodo disponible' in error or 'Connection refused' in error:
        return 'No se pudo conectar con un servidor que tenga el modelo necesario.'
    if 'timed out' in error.lower() or 'TimeoutError' in error:
        return 'La conexión tardó demasiado. Comprueba el servidor y reintenta. Se conservan los pasos completados.'
    if 'Búsqueda pública' in error or 'Wikipedia' in error or 'Brave Search' in error:
        return 'No se pudo obtener referencias públicas. Comprueba la consulta y tu conexión.'
    if 'Hallazgo factual sin evidencia' in error:
        return 'Quality clasificó incorrectamente un hallazgo sin respaldo documental. Consulta la revisión técnica; no necesitas adjuntar documentos solo por este error.'
    if 'IDs de evidencia inválidos' in error or 'IDs de evidencia en conflicto' in error:
        return 'Se encontraron identificadores de fuentes inválidos o en conflicto. Consulta los detalles técnicos.'
    if any(t in error for t in ('Entregable sin referencias a evidencia', 'Entrega sin referencias documentales requeridas', 'Evidencia no utilizada o insuficiente')):
        return 'La entrega no utilizó las referencias requeridas. Consulta las fuentes y la revisión.'
    if any(t in error for t in ('NoRelevantEvidence', 'Sin evidencia documental pertinente', 'La tarea requiere evidencia documental', 'Sin evidencia pública válida')):
        return 'No hay evidencia pertinente para continuar. Prueba adjuntar un documento, elegir otra fuente o autorizar una consulta pública en Opciones.'
    return 'No se pudo completar este paso. Consulta los detalles técnicos.' if error else ''


def status_label(status):
    return {'correction_limit': 'Correcciones agotadas o sin progreso',
            'needs_evidence': 'Requiere evidencia', 'planning_failed': 'No se pudo planificar',
            'queued': 'Pendiente', 'running': 'En ejecución', 'failed': 'No completado',
            'needs_real_validation': 'Pendiente de validación real'}.get(status, LABELS.get(TERMINAL.get(status, ''), 'Estado desconocido'))


def describe_event(name, payload, agent, target=''):
    """User-facing summary, without pretending low-level events are completed work."""
    dept = department_name(agent)
    affected = department_name(target)
    phase = payload.get('phase')
    descriptions = {
        'request.accepted': 'Guardamos tu solicitud.',
        'workflow.started': 'Comenzamos a trabajar en tu encargo.',
        'planning.started': 'Core está organizando las tareas necesarias.',
        'plan.proposed': 'Core preparó una propuesta de trabajo.',
        'plan.validated': 'El plan está listo para ejecutarse.',
        'plan.rejected': 'Core debe corregir su propuesta antes de continuar.',
        'retrieval.started': 'Estamos buscando información en la biblioteca.',
        'retrieval.finished': f"Se recuperaron {len(payload.get('evidence_ids', []))} fragmentos. Su pertinencia todavía debe comprobarse.",
        'retrieval.skipped': 'No se consultaron documentos adicionales de la biblioteca.',
        'retrieval.irrelevant': 'No encontramos fragmentos pertinentes. Continuamos sin citar la biblioteca.',
        'attachment.loaded': 'Leímos el archivo adjunto seleccionado.',
        'web.started': f"Estamos consultando referencias públicas en {payload.get('provider', 'Wikipedia')}.",
        'web.finished': f"Se obtuvieron {len(payload.get('evidence_ids', []))} referencias públicas.",
        'task.created': f'Se preparó una tarea para {dept}.',
        'task.started': f'{dept} está preparando su entrega.',
        'task.response_received': f'{dept} recibió la respuesta de su modelo.',
        'task.finished': f'{dept} guardó su borrador. Falta revisarlo.',
        'task.failed': f'{dept} no pudo completar su entrega. ' + friendly_error(payload.get('error')),
        'created': f'Quality tiene preparada la revisión de {affected}.',
        'inference.started': f'{dept} está corrigiendo su entrega.' if phase == 'draft' else f'Quality está revisando la entrega de {affected}.',
        'response.received': 'Se recibió una versión corregida.' if phase == 'draft' else 'Se recibió la evaluación de Quality.',
        'version.created': f"Se guardó la versión {payload.get('version', '?')} de {affected}.",
        'version.unchanged': 'La corrección no cambió la entrega anterior.',
        'correction.no_progress': 'Las correcciones no resolvieron el problema.',
        'finding.regression': 'Un problema detectado anteriormente volvió a aparecer.',
        'review.recorded': f'Quality guardó la revisión de {affected}.',
        'task.reviewed': f'La entrega de {affected} pasó la revisión sin hallazgos bloqueantes.' if payload.get('status') == 'reviewed_no_blockers' else 'La revisión de la entrega quedó registrada.',
        'workflow.state': status_label(payload.get('status')) + ('. ' + friendly_error(payload.get('error')) if payload.get('error') else '.'),
        'state.changed': 'La revisión requiere atención.' if payload.get('status') in ('correction_limit', 'needs_review', 'failed') else 'El estado de revisión cambió.',
        'workflow.recovered': 'Se recuperó el encargo interrumpido.',
        'retry.requested': 'Se solicitó un nuevo intento.',
        'provider.selected': f'Se seleccionó un modelo disponible para {dept}.',
        'inference.budget': f'{dept} ajustó los recursos para esta tarea.',
        'inference.metrics': f'{dept} registró las métricas de generación.',
        'inference.retry': f'{dept} necesita más espacio para terminar su respuesta. Está reintentando automáticamente.',
        'job.created': f'Se preparó el trabajo de {dept}.',
        'job.started': f'{dept} inició su trabajo.',
        'job.finished': f'{dept} terminó la etapa de generación.',
        'failed': 'No se pudo completar la revisión. ' + friendly_error(payload.get('error')),
        'recovered': 'Se recuperó una operación interrumpida.'}
    return descriptions.get(name, 'Se registró una actualización del encargo.')

# Low-level duplicates are available in the full technical log, not the default feed.
ACTIVITY_EVENTS = frozenset(('request.accepted', 'planning.started', 'plan.validated', 'plan.rejected',
    'retrieval.started', 'retrieval.finished', 'retrieval.skipped', 'retrieval.irrelevant', 'attachment.loaded', 'web.started', 'web.finished', 'task.started', 'task.finished',
    'task.failed', 'inference.started', 'version.created', 'version.unchanged', 'correction.no_progress',
    'finding.regression', 'review.recorded', 'task.reviewed', 'workflow.state', 'workflow.recovered', 'failed', 'retry.requested', 'inference.retry'))


def version_summary(version):
    delivery = version.get('delivery') or {}
    findings = (version.get('review') or {}).get('findings', [])
    review = ('\n'.join('• ' + f.get('detail', '') for f in findings) if findings else
              ('No se registraron hallazgos en esta revisión.' if version.get('review') is not None else 'Revisión pendiente.'))
    return delivery.get('deliverable', '') + '\n\nLimitaciones:\n' + ('\n'.join(delivery.get('limitations', [])) or 'No registradas.') + '\n\nRevisión:\n' + review


def activity_message(phase, agent, state):
    dept = department_name(agent)
    if agent == 'core.coordinator' and phase == 'processing':
        return 'Core está reuniendo las entregas en una respuesta final.'
    if phase == 'reviewing':
        children = state.get('tasks', [])
        target = next((c['quality']['agent'] for c in reversed(children) if c.get('quality') and c['quality']['status'] in ('running','review')), '')
        return 'Quality está revisando la entrega de ' + department_name(target) + '.'
    return {'planning': 'Core está organizando tu encargo.', 'retrieving': 'La biblioteca está buscando información.',
            'processing': f'{dept} está preparando su entrega.' if agent else 'Preparando el siguiente paso.',
            'correcting': f'{dept} está corrigiendo su entrega.', 'completed': 'Tu encargo terminó. Consulta el resultado.',
            'review': 'El encargo necesita atención antes de continuar.', 'error': friendly_error(state.get('error')) or 'No se pudo completar el encargo.',
            'paused': 'El encargo está en pausa. Puedes reanudarlo.', 'clarification': 'Core necesita un dato adicional.',
            'idle': 'El equipo está listo para tu próximo encargo.'}.get(phase, LABELS.get(phase, ''))

def timeline(state):
    rows = []
    child_agents = {c['execution']['id']: (c['execution']['tasks'][0]['agent'] if c['execution']['tasks'] else '') for c in state.get('tasks', [])}
    def add(events, source, agent='', target=''):
        for e in events:
            p = e.get('payload', {})
            name = e['event']
            actor = p.get('agent') or agent
            if name.startswith('planning.') or name.startswith('plan.'):
                actor = 'core.planner'
            elif name.startswith(('retrieval.', 'web.', 'attachment.')):
                actor = 'knowledge'
            elif name == 'task.reviewed':
                actor = 'quality.reviewer'
            rows.append({'key': f"{source}:{e['id']}", 'time': e['time'], 'event': e['event'],
                         'label': EVENT_NAMES.get(e['event'], e['event']), 'source': source,
                         'agent': actor, 'department': department_name(actor), 'payload': p,
                         'summary': describe_event(name, p, actor, child_agents.get(p.get('child'), target)),
                         'tone': 'error' if name in ('task.failed', 'failed') or p.get('status') in ('failed','planning_failed') else 'warning' if name in ('plan.rejected','correction.no_progress','version.unchanged','inference.retry') or p.get('status') in ('correction_limit','needs_review','needs_evidence','paused') else 'success' if name == 'task.reviewed' and p.get('status') == 'reviewed_no_blockers' else 'normal',
                         'detail': json.dumps(p, ensure_ascii=False, sort_keys=True)})
    add(state.get('events', []), 'workflow')
    for child in state.get('tasks', []):
        execution = child['execution']
        agent = execution['tasks'][0]['agent'] if execution['tasks'] else ''
        add(execution['events'], execution['id'], agent)
        if child.get('quality'):
            add(child['quality']['events'], execution['id'] + ':quality', 'quality.reviewer', agent)
    return sorted(rows, key=lambda x: (x['time'], x['key']))


def active_phase(state):
    if state['status'] != 'running':
        return TERMINAL.get(state['status'], 'idle'), ''
    for child in reversed(state.get('tasks', [])):
        q = child.get('quality')
        if q and q['status'] in ('running', 'draft', 'review'):
            starts = [e for e in q['events'] if e['event'] == 'inference.started']
            phase = starts[-1]['payload']['phase'] if q['status'] == 'running' and starts else q['status']
            return ('correcting', q['agent']) if phase == 'draft' else ('reviewing', 'quality.reviewer')
        e = child['execution']
        if e['status'] == 'running':
            return 'processing', next((t['agent'] for t in e['tasks'] if t['status'] == 'running'), '')
    events = state.get('events', [])
    started = next((e for e in reversed(events) if e['event'] in
                    ('retrieval.started', 'retrieval.finished', 'retrieval.skipped', 'web.started', 'web.finished', 'attachment.loaded', 'planning.started', 'plan.validated')), None)
    if started and started['event'] in ('retrieval.started', 'web.started'):
        return 'retrieving', 'knowledge'
    if not state.get('plan'):
        return 'planning', 'core.planner'
    return 'processing', ''


def elapsed_seconds(state, now=None):
    """Sum actual running intervals, excluding queued/paused time; no invented progress."""
    now = now or datetime.now(timezone.utc)
    total, start = 0.0, None
    for e in state.get('events', []):
        when = datetime.fromisoformat(e['time'])
        if e['event'] == 'workflow.started':
            start = when
        elif e['event'] in ('workflow.state', 'workflow.recovered') and start:
            total += max(0, (when - start).total_seconds())
            start = None
    if start and state['status'] == 'running':
        total += max(0, (now - start).total_seconds())
    return int(total)


def project(state, now=None):
    phase, agent = active_phase(state)
    events = timeline(state)
    plan = state.get('plan') or {}
    steps = list(plan.get('steps', []))
    if plan.get('mode') == 'direct':
        steps = [{'area': 'core', 'objective': 'Respuesta directa', 'depends_on': []}]
    if len(steps) > 1:
        steps.append({'area': 'core', 'objective': 'Consolidación final', 'depends_on': list(range(1, len(steps) + 1))})
    reviewed = {e['payload']['step'] for e in state.get('events', []) if e['event'] == 'task.reviewed'}
    task_rows = []
    versions, findings = [], []
    dept_states = {}
    for i, step in enumerate(steps, 1):
        task_rows.append({**step, 'step': i, 'done': i in reviewed, 'dependencies': ', '.join(map(str, step['depends_on'])) or 'Sin dependencias'})
        dept_states[step['area']] = 'completed' if i in reviewed else 'idle'
    if state['status'] == 'running' and plan and dept_states.get('core', 'idle') == 'idle':
        dept_states['core'] = 'planned'
    for child in state.get('tasks', []):
        q = child.get('quality')
        if not q:
            continue
        for v in q['versions']:
            versions.append({'key': f"{q['id']}:{v['version']}", 'agent': q['agent'], 'version': v['version'],
                             'delivery': v['delivery'], 'review': v['review'], 'created': v['created'],
                             'label': f"{department_name(q['agent'])} · Versión {v['version']}"})
        findings.extend({**f, 'agent': q['agent']} for f in q['findings'])
    if any(e['event'] in ('retrieval.finished','web.finished','attachment.loaded') for e in state.get('events', [])):
        dept_states['knowledge'] = 'completed'
    if reviewed:
        dept_states['quality'] = 'completed'
    if agent:
        dept_states[agent.split('.')[0]] = phase
        if phase == 'reviewing':
            current = next((c['quality'] for c in reversed(state.get('tasks', [])) if c.get('quality') and c['quality']['status'] in ('running','review')), None)
            if current:
                dept_states[current['agent'].split('.')[0]] = 'awaiting_review'
    elif phase in ('error', 'review', 'clarification'):
        if state['status'] in ('planning_failed', 'needs_clarification'):
            dept_states['core'] = phase
        elif state['status'] == 'needs_evidence':
            dept_states['knowledge'] = phase
        for child in state.get('tasks', []):
            q = child.get('quality')
            if q and q['status'] in ('needs_review', 'correction_limit', 'failed'):
                dept_states['quality'] = phase
                dept_states[q['agent'].split('.')[0]] = phase
            elif child['execution']['status'] == 'failed':
                for task in child['execution']['tasks']:
                    if task['status'] == 'failed':
                        dept_states[task['agent'].split('.')[0]] = 'error'
    if phase == 'completed':
        dept_states['quality'] = 'completed'
    for row in task_rows:
        row['department'] = department_name(row['area'])
        row['dependencyNames'] = ', '.join(department_name(steps[d-1]['area']) for d in row['depends_on'] if 1 <= d <= len(steps))
    sources = []
    for key, text in (state.get('evidence') or {}).items():
        lines = text.splitlines()
        fields = {line.split(': ', 1)[0]: line.split(': ', 1)[1] for line in lines[1:4] if ': ' in line}
        sources.append({'id': key, 'title': lines[0] if lines else key, 'text': text,
                        'source': fields.get('Fuente', ''), 'fragment': fields.get('Fragmento', ''),
                        'sha256': fields.get('SHA256', '')})
    # Expose reviews with blockers; successful reviews already have task.reviewed.
    blocking_reviews = {(c['execution']['id'] + ':quality', v['version']) for c in state.get('tasks', [])
                        for v in (c.get('quality') or {}).get('versions', [])
                        if any(f.get('type') != 'suggestion' for f in (v.get('review') or {}).get('findings', []))}
    activity = [e for e in events if e['event'] in ACTIVITY_EVENTS and
                (e['event'] != 'review.recorded' or (e['source'], e['payload'].get('version')) in blocking_reviews)]
    for e in activity:
        if e['event'] == 'review.recorded':
            e['tone'] = 'warning'
            e['summary'] = 'Quality encontró puntos que requieren atención. Consulta la revisión.'
    return {**state, 'visual': phase, 'visualLabel': {'correction_limit': 'Correcciones agotadas o sin progreso', 'needs_evidence': 'Requiere evidencia'}.get(state['status'], LABELS[phase]), 'activeAgent': agent,
            'timeline': events, 'activity': activity,
            'activityMessage': activity_message(phase, agent, state), 'friendlyError': friendly_error(state.get('error')), 'planTasks': task_rows, 'completedTasks': len(reviewed),
            'totalTasks': len(steps), 'versions': versions, 'findings': findings, 'sources': sources,
            'corrections': sum(max(0, len(c['quality']['versions']) - 1) for c in state.get('tasks', []) if c.get('quality')),
            'departmentStates': dept_states, 'elapsedSeconds': elapsed_seconds(state, now)}
