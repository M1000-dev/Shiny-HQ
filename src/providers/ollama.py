import json
from urllib.request import Request, build_opener, ProxyHandler
from src.providers.embeddings import NoRedirect
from src.providers.budget import initial, expand


class OllamaProvider:
    simulated=False
    def __init__(self, url, timeout=180):
        self.url=url.rstrip('/'); self.timeout=timeout
        self.on_inference=None

    def _emit(self, event, **payload):
        if self.on_inference is not None:
            self.on_inference(event, payload)

    def generate(self, profile, system, prompt, schema):
        options, think, estimate = initial(profile, system, prompt, schema)
        for attempt in range(1, 3):
            payload={'model':profile['name'],'system':system,'prompt':prompt,'options':options,'format':schema,'stream':False,'keep_alive':0}
            if profile.get('inference_policy', {}).get('think_values') == [False]:
                think = None
            if think is not None: payload['think']=think
            info={'attempt':attempt,'model':profile['name'],'node':getattr(self,'node_id',None),
                  'num_ctx':options.get('num_ctx'),'num_predict':options.get('num_predict'),
                  'think':think,'estimated_input':estimate}
            self._emit('inference.budget', **info)
            req=Request(self.url+'/api/generate',data=json.dumps(payload).encode('utf-8'),headers={'Content-Type':'application/json'})
            timeout=max(self.timeout, 600 if estimate is not None and (think not in (None, False, 'low') or options['num_predict'] >= 4096) else self.timeout)
            with build_opener(ProxyHandler({}), NoRedirect()).open(req,timeout=timeout) as r: result=json.load(r)
            reason = result.get('done_reason')
            reason = reason if reason in ('length', 'stop', 'load', 'unload') else 'desconocido'
            counts={k:result[k] for k in ('prompt_eval_count','eval_count','total_duration','load_duration','prompt_eval_duration','eval_duration') if type(result.get(k)) is int and result[k]>=0}
            self._emit('inference.metrics', **info, done=result.get('done') is True, reason=reason, **counts)
            if result.get('done') is True and reason=='stop':
                return json.loads(result['response'])
            updated = expand(profile, options, estimate, result) if reason=='length' and attempt==1 else None
            if updated is not None:
                self._emit('inference.retry', **info, reason=reason, next_context=updated['num_ctx'], next_output=updated['num_predict'])
                options=updated
                continue
            details=', '.join(f'{k}={counts[k]}' for k in ('prompt_eval_count','eval_count') if k in counts)
            raise ValueError(f'Inferencia incompleta o truncada (motivo: {reason}; contexto: {options.get("num_ctx", "?")}; salida máxima: {options.get("num_predict", "?")}' + (f'; {details}' if details else '') + ')')
