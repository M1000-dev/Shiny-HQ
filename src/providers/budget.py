"""Bounded inference policy for one sequential GPU. Estimates are not tokenizers.

The registry snapshots the policy with each profile. The provider never silently
removes user input, evidence, dependencies or previous findings to fit a limit.
"""
import json
import math
import re

REVISION = '11.1'
MODES = ('auto', 'fast', 'balanced', 'deep', 'fixed')
CONTEXTS = (4096, 8192, 16384, 32768)
# The smaller models may use more context. Large models start with a 16K ceiling
# until an operator has measured their memory use on the actual server.
SMALL = {'qwen9', 'oss', 'hermes', 'primus'}
COMPLEX = re.compile(r'\b(?:anal[ií]z\w*|audit\w*|investig\w*|demuestr\w*|demostr\w*|razon\w*|compar\w*|arquitect\w*|sistema\w*|proyecto\w*|optimiz\w*|seguridad|vulnerab\w*|complej\w*|detallad\w*|extens\w*|completo|completa|paso a paso|programa\w*|c[oó]digo|python|debug\w*|prove\w*|design\w*|research\w*|analy[sz]\w*)\b', re.I)
LONG = re.compile(r'\b(?:extens\w*|detallad\w*|exhaustiv\w*|completo|completa|integral|profund\w*|paso a paso|proyecto|informe|manual|documentaci[oó]n)\b', re.I)


def profile_policy(agent, config, model):
    mode = config.get('reasoning_mode', 'auto')
    cap = config.get('context_ceiling', 32768 if config['model'] in SMALL else 16384)
    if mode not in MODES or type(cap) is not int or cap not in CONTEXTS or cap < config['options']['num_ctx']:
        raise ValueError('Política de inferencia inválida: ' + agent)
    return {'revision': REVISION, 'agent': agent, 'mode': mode, 'context_ceiling': cap,
            'output_ceiling': min(cap // 2, 16384), 'think_values': list(model['think_values'])}


def _request(prompt):
    # Only the actual request/objective is used to estimate difficulty, not the
    # surrounding boilerplate or document text. This never grants permissions.
    try:
        p = json.loads(prompt)
        if not isinstance(p, dict): return prompt, 0
        text = p.get('request', p.get('task', prompt))
        if isinstance(text, str):
            try:
                scoped = json.loads(text)
                if isinstance(scoped, dict):
                    text = scoped.get('original_request') or scoped.get('objective') or text
            except (ValueError, TypeError): pass
        contract = p.get('contract') or {}
        words = contract.get('max_words', 0) if isinstance(contract, dict) else 0
        return str(text), words if type(words) is int and words > 0 else 0
    except (ValueError, TypeError):
        return prompt, 0


def estimate_input(system, prompt, schema):
    # Approximate UTF-8 bytes/token; allowance for Ollama template and schema.
    # Not an exact tokenizer, especially for code and non-Latin scripts.
    total = sum(len(x.encode('utf-8')) for x in (system, prompt, json.dumps(schema, ensure_ascii=False)))
    return math.ceil(total / 2.5) + 512


def _thinking(values, level, base):
    if any(type(x) is str for x in values):
        chosen = ('low', 'medium', 'high')[level]
        return chosen if chosen in values else base
    if True in values and False in values:
        return level > 0
    if True in values and level > 0:
        return True
    # Models without a native toggle keep their declared compatible value.
    return base


def _fit(options, desired, estimate, ceiling):
    # Keep headroom for prompt + generated reasoning/output. Never crop inputs.
    output = min(desired, ceiling // 2)
    available = ceiling - estimate - 256
    if available < 512:
        raise ValueError('Contexto estimado insuficiente: divide el encargo o amplía el límite autorizado del modelo')
    output = min(output, available)
    required = estimate + output + 256
    context = next((n for n in CONTEXTS if options['num_ctx'] <= n <= ceiling and n >= required), ceiling)
    return {**options, 'num_ctx': context, 'num_predict': output}


def initial(profile, system, prompt, schema):
    policy = profile.get('inference_policy')
    options = dict(profile['options'])
    if not policy or policy['mode'] == 'fixed':
        return options, profile.get('think'), None
    estimate = estimate_input(system, prompt, schema)
    request, words = _request(prompt)
    agent = policy['agent']
    complex_task = bool(COMPLEX.search(request)) or len(request) > 450
    deep_task = bool(LONG.search(request)) or len(request) > 1800 or words >= 1200
    level = 2 if deep_task else 1 if complex_task else 0
    # Context size governs fit, not reasoning. Preserve depth for explicitly complex work.
    if agent in ('security.auditor','core.reasoning'):
        level = max(1, level)
    if agent in ('core.planner', 'quality.reviewer') and len(request) < 350:
        # A short structured plan/review is not itself a full implementation.
        # Preserve deep reasoning for difficult, explicitly analytical work.
        if not re.search(r'\b(?:arquitectura|algoritmo|concurrencia|prueba formal|demuestra|audita|contradicci[oó]n|paso a paso|complej\w*|exhaustiv\w*|integral|profund\w*)\b', request, re.I):
            level = 0
    if policy['mode'] != 'auto':
        level = {'fast': 0, 'balanced': 1, 'deep': 2}[policy['mode']]
    think = _thinking(policy['think_values'], level, profile.get('think'))
    # A normal long task must not be penalized by fast reasoning; estimate its
    # output separately. Planner/reviewer produce short structured records.
    desired = max(options['num_predict'], 2048 if level == 0 else 4096 if level == 1 else 8192)
    if agent in ('core.planner', 'core.router'):
        desired = max(options['num_predict'], (1024, 3072, 6144)[level])
    elif agent == 'quality.reviewer':
        desired = max(options['num_predict'], (2048, 4096, 6144)[level])
    else:
        if deep_task: desired = max(desired, 8192)
        if words: desired = max(desired, math.ceil(words * 2.5) + 512)
    if estimate > 4800 and agent not in ('core.planner','quality.reviewer'):
        desired = max(desired, 4096)
    desired = min(desired, policy['output_ceiling'])
    options = _fit(options, desired, estimate, policy['context_ceiling'])
    return options, think, estimate


def expand(profile, options, estimate, result):
    """One larger request, if feasible; no accepting incomplete JSON."""
    policy = profile.get('inference_policy')
    if estimate is None or not policy or policy['mode'] == 'fixed': return None
    ceiling = policy['context_ceiling']
    measured = result.get('prompt_eval_count')
    if type(measured) is int and measured >= 0:
        estimate = max(estimate, measured + 256)
    desired = min(policy['output_ceiling'], max(options['num_predict'] * 2, options['num_predict'] + 1024))
    try:
        updated = _fit(options, desired, estimate, ceiling)
    except ValueError:
        return None
    # If context was full, increase it even when no larger output is possible.
    if updated['num_ctx'] == options['num_ctx'] and options['num_ctx'] < ceiling:
        updated['num_ctx'] = next(n for n in CONTEXTS if n > options['num_ctx'] and n <= ceiling)
    if updated['num_predict'] < options['num_predict']:
        return None
    return updated if updated != options else None
