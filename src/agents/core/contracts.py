def router_schema(areas):
    return {'type':'object','properties':{'area':{'type':'string','enum':list(areas)}},'required':['area'],'additionalProperties':False}

def planner_schema(areas):
    step={'type':'object','properties':{'area':{'type':'string','enum':list(areas)},'depends_on':{'type':'array','items':{'type':'integer'}}},'required':['area','depends_on'],'additionalProperties':False}
    return {'type':'object','properties':{'mode':{'enum':['direct','specialized','multiagent','clarify'],'type':'string'},'steps':{'type':'array','items':step},'max_words':{'type':'integer','minimum':0},'web_policy':{'type':'string','enum':['allowed','forbidden','unspecified']}},'required':['mode','steps','max_words','web_policy'],'additionalProperties':False}

def validate_route(value, areas):
    if not isinstance(value,dict) or set(value)!= {'area'} or value['area'] not in areas:
        raise ValueError('Ruta inválida')
    return value

def validate_plan(p, areas):
    if not isinstance(p,dict) or set(p)!= {'mode','steps','max_words','web_policy'}:
        raise ValueError('Campos de plan inválidos')
    if p['mode'] not in ('direct','specialized','multiagent','clarify') or type(p['steps']) is not list:
        raise ValueError('Modo o pasos inválidos')
    n=len(p['steps'])
    if (p['mode'] in ('direct','clarify') and n != 0) or (p['mode']=='specialized' and n!=1) or (p['mode']=='multiagent' and n<2):
        raise ValueError('Número de pasos incompatible')
    if type(p['max_words']) is not int or p['max_words']<0 or p['web_policy'] not in ('allowed','forbidden','unspecified'):
        raise ValueError('Restricciones inválidas')
    for i,s in enumerate(p['steps'],1):
        if not isinstance(s,dict) or set(s)!= {'area','depends_on'} or s['area'] not in areas or type(s['depends_on']) is not list:
            raise ValueError('Paso inválido')
        deps=s['depends_on']
        if any(type(d) is not int or not 1<=d<i for d in deps) or len(set(deps))!=len(deps):
            raise ValueError('Dependencia inválida o ciclo')
    return p


def dynamic_schema(areas):
    """Quality is an obligatory backend gate, never a planner delivery task."""
    from copy import deepcopy
    schema = deepcopy(planner_schema([a for a in areas if a != 'quality']))
    props = schema['properties']
    props['steps']['maxItems'] = 6
    step = props['steps']['items']
    step['properties']['objective'] = {'type': 'string', 'minLength': 1, 'maxLength': 240}
    step['required'].append('objective')
    props.update({
        'requirements': {'type': 'array', 'maxItems': 12, 'items': {'type': 'string'}},
        'needs_documents': {'type': 'boolean'},
        'queries': {'type': 'array', 'maxItems': 3, 'items': {'type': 'string'}},
        'clarification': {'type': 'string'},
    })
    schema['required'] = list(props)
    return schema


def validate_dynamic_plan(value, areas, request, *, web, max_words):
    from src.policies.engine import enforce
    if type(value) is not dict or set(value) != set(dynamic_schema(areas)['required']):
        raise ValueError('Campos de planificación dinámica inválidos')
    if type(value['steps']) is not list or len(value['steps']) > 6:
        raise ValueError('Máximo seis tareas de especialistas')
    steps = []
    for step in value['steps']:
        if type(step) is not dict or set(step) != {'area', 'depends_on', 'objective'}:
            raise ValueError('Campos de tarea inválidos')
        if type(step['objective']) is not str or not 1 <= len(step['objective'].strip()) <= 240:
            raise ValueError('Objetivo de tarea inválido')
        steps.append({k: step[k] for k in ('area', 'depends_on')})
    basic = {k: value[k] for k in ('mode', 'max_words', 'web_policy')}
    basic['steps'] = steps
    enforce(validate_plan(basic, {k: v for k, v in areas.items() if k != 'quality'}),
            web=web, max_words=max_words)
    # Targeted guard for reviews of code produced in this very plan. Do not
    # require all specialists to depend on all previous tasks.
    import re
    for i, step in enumerate(value['steps'], 1):
        objective = step['objective']
        if step['area'] == 'security' and re.search(r'\b(?:c[oó]digo|code|implementaci[oó]n)\b', objective, re.I):
            producers = [j for j, earlier in enumerate(value['steps'][:i-1], 1)
                         if earlier['area'] == 'development']
            if producers and not set(producers).issubset(step['depends_on']):
                raise ValueError('Dependencia semántica: Security debe recibir el código de Development')
    reqs = value['requirements']
    if (type(reqs) is not list or len(reqs) > 12 or
            any(type(q) is not str or not q.strip() or q not in request for q in reqs)):
        raise ValueError('Requisitos sin cita literal de la solicitud')
    if type(value['needs_documents']) is not bool:
        raise ValueError('Decisión documental inválida')
    queries = value['queries']
    if (type(queries) is not list or len(queries) > 3 or
            any(type(q) is not str or not 1 <= len(q.strip()) <= 500 for q in queries)):
        raise ValueError('Consultas documentales inválidas')
    if type(value['clarification']) is not str or len(value['clarification']) > 1200:
        raise ValueError('Aclaración inválida')
    if value['mode'] == 'clarify' and not value['clarification'].strip():
        raise ValueError('Falta pregunta de aclaración')
    if value['mode'] != 'clarify' and value['clarification'].strip():
        raise ValueError('Plan ejecutable contiene aclaración pendiente')
    if any(s['area'] == 'research' for s in steps) and not value['needs_documents']:
        raise ValueError('Research requiere recuperación documental en este piloto')
    if value['needs_documents'] and not queries:
        raise ValueError('Faltan consultas documentales')
    if not value['needs_documents'] and queries:
        raise ValueError('Consultas sin recuperación documental')
    return value
