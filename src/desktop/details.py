"""Read-only, historical event and robot cards derived from persisted facts."""
from datetime import datetime
from .state import department_name, friendly_error, status_label, LABELS


def _list(values):
    return '\n'.join('• ' + str(v) for v in values) or 'No registrados.'


def _steps(plan):
    steps = list(plan.get('steps', []))
    if plan.get('mode') == 'direct':
        steps = [{'area': 'core', 'objective': 'Responde la solicitud original.', 'depends_on': []}]
    if len(steps) > 1:
        steps.append({'area': 'core', 'objective': 'Reúne todas las entregas y conserva sus limitaciones y contradicciones.', 'depends_on': list(range(1, len(steps)+1))})
    return steps


def plan_detail(plan, state):
    steps = _steps(plan)
    options = state.get('options') or {}
    parts = ['Solicitud original\n' + state.get('request', ''), 'Estrategia de trabajo']
    for i, step in enumerate(steps, 1):
        deps = ', '.join(department_name(steps[d-1]['area']) for d in step.get('depends_on', []) if 1 <= d <= len(steps))
        parts.append(f"{i}. {department_name(step['area'])}\n{step.get('objective', '')}\nRecibe de: {deps or 'Ningún departamento anterior'}")
    if plan.get('mode') == 'clarify':
        parts.append('Aclaración necesaria\n' + plan.get('clarification', ''))
    elif steps:
        parts.append('Quality revisará cada entrega antes de continuar. Una revisión sin bloqueantes no equivale a verificación factual independiente.')
    parts.append('Requisitos identificados por Core\n' + _list(plan.get('requirements', [])))
    docs = options.get('documents', 'auto')
    need = plan.get('needs_documents') or docs == 'required' or bool(options.get('queries') or options.get('document'))
    parts.append('Configuración del encargo\nDocumentos: ' + {'off':'Deshabilitados','required':'Obligatorios','auto':'Automáticos'}.get(docs, 'No registrada') + ('; el plan requiere búsqueda documental.' if need else '; el plan no requiere búsqueda documental.') + ('\nInternet: consulta pública autorizada en Wikipedia: ' + options['web_query'] if options.get('web_query') else '\nInternet: no autorizado para este encargo.') + '\nMáximo de palabras: ' + (str(plan.get('max_words')) if plan.get('max_words') else 'Sin límite explícito'))
    if options.get('attached'):
        parts.append('Adjunto local: ' + options['attached'].splitlines()[0])
    if options.get('pdf'):
        parts.append('Formato final: PDF después de la revisión.')
    if options.get('document'):
        parts.append('Se seleccionó un documento específico de la biblioteca.')
    if plan.get('queries'):
        parts.append('Consultas documentales previstas\n' + _list(plan['queries']))
    return '\n\n'.join(parts)


def _child(state, entry):
    source = entry.get('payload', {}).get('child') or entry.get('source', '')
    if source.endswith(':quality'):
        source = source[:-8]
    return next((c for c in state.get('tasks', []) if c['execution']['id'] == source), None)


def _scope(child):
    import json
    try:
        v = json.loads(child['execution'].get('request') or '{}')
        return v if isinstance(v, dict) else {}
    except (ValueError, TypeError):
        return {}


def _delivery(value):
    if not isinstance(value, dict):
        return 'No hay una entrega registrada para este evento.'
    return '\n\n'.join([value.get('deliverable', '') or 'Sin contenido registrado.', 'Limitaciones\n' + _list(value.get('limitations', [])), 'Referencias documentales\n' + _list(value.get('evidence_ids', []))])


def _review(value):
    if not isinstance(value, dict):
        return 'No hay una evaluación registrada en este punto.'
    findings = value.get('findings', [])
    if not findings:
        return 'No se registraron hallazgos. Esto no equivale a verificación factual independiente.'
    names = {'requirement':'Requisito pendiente','factual':'Hallazgo factual','unverified':'Sin verificar','suggestion':'Sugerencia'}
    return '\n'.join('• ' + names.get(f.get('type'), 'Observación') + ': ' + f.get('detail','') for f in findings)


def event_detail(state, entry):
    name, p = entry['event'], entry.get('payload', {})
    stamp = entry.get('time', '')
    try:
        when = datetime.fromisoformat(stamp).astimezone().strftime('%d/%m/%Y · %H:%M:%S')
    except ValueError:
        when = stamp
    parts = [entry.get('summary', ''), when]
    title = entry.get('department', 'Shiny')
    child = _child(state, entry)
    if name in ('plan.validated','plan.proposed') and isinstance(p.get('plan'), dict):
        title = 'Plan de trabajo de Core' if name == 'plan.validated' else 'Propuesta de Core (sin validar)'
        parts.append(plan_detail(p['plan'], state))
    elif name in ('planning.started','request.accepted'):
        parts.append('Solicitud original\n' + state.get('request', ''))
        if name == 'planning.started':
            parts.append('Core está organizando el trabajo. En este momento todavía no hay un plan validado para este evento.')
    elif name == 'retrieval.started':
        parts.append('Consultas previstas\n' + _list(p.get('queries', [])))
    elif name == 'web.started':
        parts.append('Consulta pública autorizada\n' + p.get('query',''))
    elif name in ('web.finished','attachment.loaded','retrieval.finished'):
        parts.append('Fragmentos recuperados\n' + _list(p.get('evidence_ids', [])))
    elif child:
        e, q = child['execution'], child.get('quality') or {}
        scope = _scope(child)
        if scope.get('objective'):
            parts.append('Tarea asignada\n' + scope['objective'])
        steps = state.get('planTasks') or []
        deps = [d.get('step') for d in scope.get('dependencies', [])]
        if deps:
            parts.append('Entregas recibidas\n' + _list(f"{i}. {steps[i-1]['department']}" if isinstance(i, int) and 1 <= i <= len(steps) else str(i) for i in deps))
        versions = q.get('versions', [])
        vn = p.get('version') or (p.get('versions') if name == 'task.reviewed' else None)
        v = next((x for x in versions if x['version'] == vn), None)
        if name == 'task.finished':
            attempt = next((a for a in e.get('attempts', []) if a.get('attempt') == p.get('attempt') and a.get('status') == 'done'), None)
            result = attempt.get('result') if attempt else None
            if result is None:
                # Each successful engine child has one immutable initial result.
                result = (e.get('tasks') or [{}])[0].get('result')
            title = 'Entrega de ' + department_name((e.get('tasks') or [{}])[0].get('agent'))
            parts.append('Borrador guardado (aún no revisado en este evento)\n' + _delivery(result))
        elif name == 'inference.started':
            if p.get('phase') == 'draft':
                prev = next((x for x in versions if x['version'] == (vn or 1)-1), None)
                if prev:
                    parts.append('Observaciones que motivaron la corrección\n' + _review(prev.get('review')))
            elif v:
                parts.append('Versión enviada a revisión\n' + _delivery(v.get('delivery')))
                parts.append('La evaluación aún estaba pendiente en este evento.')
        elif name in ('version.created','version.unchanged','correction.no_progress') and v:
            parts.append(f"Versión {vn}\n" + _delivery(v.get('delivery')))
            prev = next((x for x in versions if x['version'] == vn-1), None)
            if prev:
                parts.append('Observaciones de la versión anterior\n' + _review(prev.get('review')))
                parts.append('Versión anterior\n' + _delivery(prev.get('delivery')))
            if name == 'correction.no_progress':
                parts.append('Resultado de la revisión\n' + _review(v.get('review')))
        elif name in ('task.reviewed','review.recorded') and v:
            title = 'Revisión de ' + department_name(q.get('agent'))
            parts.append(f"Evaluación de la versión {vn}\n" + _review(v.get('review')))
            parts.append('Entrega revisada\n' + _delivery(v.get('delivery')))
    if name in ('inference.budget', 'inference.metrics', 'inference.retry'):
        parts.append('Recursos utilizados o solicitados\nContexto: ' + str(p.get('num_ctx', 'No registrado')) + ' tokens\nSalida máxima: ' + str(p.get('num_predict', 'No registrada')) + ' tokens\nRazonamiento solicitado: ' + {True:'Activado', False:'Desactivado', None:'Predeterminado', 'low':'Bajo','medium':'Medio','high':'Alto'}.get(p.get('think'),'Predeterminado'))
        if name == 'inference.retry':
            parts.append('Próximo intento\nContexto: ' + str(p['next_context']) + ' tokens\nSalida máxima: ' + str(p['next_output']) + ' tokens. No se aceptó la respuesta incompleta.')
        if name == 'inference.metrics':
            parts.append('Medición de Ollama\nEntrada: ' + str(p.get('prompt_eval_count','No registrada')) + ' tokens\nGeneración: ' + str(p.get('eval_count','No registrada')) + ' tokens')
    if p.get('error'):
        parts.append('Qué ocurrió\n' + (friendly_error(p['error']) or 'No se pudo completar este paso.') + '\nConsulta la información técnica para ver la causa registrada.')
    if name == 'workflow.state' and p.get('status') == 'reviewed_no_blockers' and state.get('final'):
        parts.append('Resultado final\n' + _delivery(state['final']))
    if name == 'workflow.state' and p.get('status') == 'paused':
        parts.append('Puedes continuar con Reanudar cuando estés listo. Las entregas ya revisadas se conservan.')
    # Only display model/node recorded at or before the selected event, never future selections.
    if p.get('model'):
        parts.append('Modelo registrado: ' + str(p['model']) + ('\nServidor: ' + str(p['node']) if p.get('node') else ''))
    elif child or name in ('plan.validated','plan.proposed','plan.rejected'):
        source = child['execution']['id'] + ':quality' if child and name == 'task.reviewed' else entry.get('source')
        candidates = [r for r in state.get('timeline', []) if r.get('source') == source and r.get('agent') == entry.get('agent') and r.get('time','') <= stamp and r.get('payload',{}).get('model')]
        if candidates:
            m = candidates[-1]['payload']; parts.append('Último modelo registrado hasta este evento: ' + str(m['model']) + ('\nServidor: ' + str(m['node']) if m.get('node') else ''))
    return title, '\n\n'.join(s for s in parts if s)


def robot_card(department, state, catalog):
    d = next((d for d in catalog.get('departments', []) if d['id'] == department), {})
    profiles = d.get('agents', [])
    recorded = [e for e in state.get('timeline', []) if e.get('agent','').split('.')[0] == department and e.get('payload',{}).get('model')]
    last = recorded[-1]['payload'] if recorded else {}
    models = ', '.join(dict.fromkeys(a['model'] for a in profiles))
    return {'name': 'Knowledge Center' if department == 'knowledge' else department_name(department),
            'state': LABELS.get(state.get('departmentStates', {}).get(department,'idle'), 'En espera'),
            'description': d.get('description', 'Biblioteca documental; no es un departamento de inferencia.' if department == 'knowledge' else ''),
            'model': last.get('model') or models or 'Sin modelo registrado',
            'modelLabel': 'Último modelo registrado en este encargo' if last else 'Modelos configurados (sin ejecución registrada)',
            'node': last.get('node') or 'Sin servidor registrado'}
