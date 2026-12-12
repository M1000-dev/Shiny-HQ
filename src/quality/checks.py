"""Deterministic checks augment the reviewer. Never execute generated code."""
import json
import re

from src.tools.projects import project_files
from src.tools.artifacts import python_source, python_warnings

RUBRICS = {
    'education': 'Nivel, claridad y ejemplos. Recalcula cada operación y usa los ejemplos concretos previos.',
    'data': 'Recalcula resultados, dimensiones, unidades y supuestos. No pidas citas para operaciones.',
    'development': 'Lógica, sintaxis, casos límite, entradas, APIs y seguridad. No presupongas ejecución.',
    'security': 'Contrasta cada riesgo con el material entregado, su impacto y una mitigación viable.',
    'research': 'Comprueba pertinencia y respaldo de cada afirmación esencial con el fragmento citado.',
    'business': 'Distingue cifras reales y supuestos. Comprueba viabilidad, costes y riesgos.',
    'creative': 'Respeta voz, audiencia, originalidad y restricciones de la pieza.',
    'productivity': 'Verifica estructura, prioridades, dependencias y formato del contenido.',
    'core': 'En conversación valora pertinencia y naturalidad. En síntesis verifica los requisitos y dependencias.',
}


def guidance(agent, phase, history):
    if phase == 'draft':
        return ('Corrige en la versión completa cada punto abierto. Conserva el contenido correcto y las citas válidas. '
                'Si falta respaldo para un detalle secundario, elimínalo o limita la afirmación a la evidencia. '
                'No inventes fuentes. Si el problema es esencial, explica la limitación. Hallazgos abiertos: '
                + json.dumps([h['finding'] for h in history if h['status'] == 'open'], ensure_ascii=False))
    return RUBRICS.get(agent.split('.')[0], '') + (
        ' Evalúa solo la última versión contra el objetivo de este paso. Verifica cada hallazgo anterior. '
        'Distingue contexto, datos del usuario, resultados de herramientas, dependencias y documentos. '
        'El backend se encarga del archivo tras la revisión. No pidas que ya exista.')


def repeated(versions):
    if len(versions) < 2:
        return False
    # Do not let whitespace or a changed disclaimer erase a previous blocker.
    def key(v):
        text = v['delivery']['deliverable']
        if re.search(r'(?m)^ {0,3}(?:\x60{3}|~{3})', text):
            return '\n'.join(line.rstrip() for line in text.strip().splitlines())
        return ' '.join(text.split())
    return any(key(v) == key(versions[-1]) for v in versions[:-1])


def guarded(review, versions, request, evidence, *, grounded=True, agent=None):
    findings = [dict(f) for f in review['findings']]
    current = versions[-1]['delivery']
    # Legacy standalone reviewers can withdraw a non-grounded requirement.
    # All workflow jobs include their explicit requirement source.
    if repeated(versions):
        for earlier in reversed(versions[:-1]):
            if repeated([earlier, versions[-1]]):
                for f in (earlier['review'] or {}).get('findings', []):
                    if not grounded and f['type'] == 'requirement' and not f['detail'].startswith('Requisito: «'):
                        continue
                    if f['type'] != 'suggestion' and f not in findings:
                        findings.append(dict(f))
                break
    try:
        scope = json.loads(request)
    except ValueError:
        scope = {}
    if not isinstance(scope, dict):
        scope = {}
    if scope.get('project_export_instruction') or scope.get('python_export_instruction') or agent == 'development.programmer':
        problems = []
        try:
            if scope.get('project_export_instruction'):
                for name, content in project_files(current['deliverable']).items():
                    if name.endswith('.py'):
                        problems.extend(f'{name}. {w}' for w in python_warnings(content))
            else:
                text = current['deliverable']
                requested = scope.get('python_export_instruction') and re.search(r'(?m)^ {0,3}(?:\x60{3}|~{3})', text)
                single_python = len(re.findall(r'(?im)^ {0,3}(?:\x60{3}|~{3})(?:python3?|py)[ \t]*\r?$', text)) == 1
                if requested or single_python:
                    problems = python_warnings(python_source(text))
        except (ValueError, RecursionError) as exc:
            problems = [str(exc)]
        for problem in problems:
            kind = 'suggestion' if 'Dependencia no localizada' in problem else 'programming'
            item = {'type': kind, 'detail': 'Bloque Python. ' + problem, 'evidence_ids': []}
            if item not in findings:
                findings.append(item)
    for finding in findings:
        if finding['type'] == 'requirement' and not re.search(
                r'\b(?:no|incumple)\s+(?:se\s+)?cumple\b', finding['detail'].split('»')[-1], re.I) and re.search(
                r'\b(?:se cumple (?:correctamente|por completo)|cumple (?:con )?(?:todos los requisitos|el requisito)|no (?:hay|existen) (?:errores|incumplimientos))\b',
                finding['detail'].split('»')[-1], re.I):
            # Preserve contradictory assessments for human inspection, never silently approve.
            finding['type'] = 'unverified'
            finding['detail'] = 'Valoración contradictoria de Quality. ' + finding['detail']
        if finding['type'] == 'unsupported_secondary' and not evidence:
            finding['type'] = 'unverified'
    return {'findings': findings}
