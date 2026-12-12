import json
import math
import os
import tempfile
from copy import deepcopy
from pathlib import Path
from src.providers.budget import profile_policy, CONTEXTS

ROOT = Path(__file__).resolve().parents[1]

class Registry:
    def __init__(self, root=ROOT):
        self.root = Path(root)
        for name in ('models','departments','agents','nodes','permissions'):
            setattr(self, name, json.loads((self.root/'config'/f'{name}.json').read_text(encoding='utf-8-sig')))
        for key, a in self.agents.items():
            self._validate_agent(key, a)
        if any(type(v) is not bool for v in self.permissions.values()):
            raise ValueError('Permisos deben ser booleanos')

    def _validate_agent(self, key, a):
        if a['department'] not in self.departments or a['model'] not in self.models:
            raise ValueError(f'Agente inválido: {key}')
        model = self.models[a['model']]
        if model['kind'] != 'generation':
            raise ValueError('Agente requiere modelo generativo')
        t = a['think']
        if t is not None and not any(type(t) is type(v) and t == v for v in model['think_values']):
            raise ValueError(f'think incompatible: {key}')
        opt = a['options']
        if (type(opt['num_ctx']) is not int or type(opt['num_predict']) is not int or
                not 0 < opt['num_predict'] < opt['num_ctx'] or not 0 <= opt['temperature'] <= 2):
            raise ValueError(f'Opciones inválidas: {key}')
        profile_policy(key, a, model)

    def profile(self, key):
        a = self.agents[key]
        model = self.models[a['model']]
        return {**deepcopy(a), 'name': model['name'], 'inference_policy': profile_policy(key, a, model)}

    def prompt(self,key):
        p = self.agents[key]['prompt']
        if not p: raise ValueError('Perfil candidato aún sin prompt')
        return (self.root/p).read_text(encoding='utf-8')

    def update_agent(self, agent, *, model, mode, ceiling, temperature):
        """Explicit operator action; do not alter existing job snapshots or node files."""
        if agent not in self.agents or model not in self.models or self.models[model]['kind'] != 'generation':
            raise ValueError('Agente o modelo generativo desconocido')
        if type(ceiling) is not int or ceiling not in CONTEXTS:
            raise ValueError('Límite de contexto inválido')
        if type(temperature) not in (float, int) or not math.isfinite(temperature) or not 0 <= temperature <= 2:
            raise ValueError('Temperatura entre 0 y 2')
        path = self.root/'config'/'agents.json'
        original = path.read_bytes()
        if json.loads(original.decode('utf-8-sig')) != self.agents:
            raise ValueError('La configuración cambió fuera de Shiny. Reinicia la aplicación antes de editarla.')
        updated = deepcopy(self.agents)
        a = updated[agent]
        if model != a['model']:
            values = self.models[model]['think_values']
            a['think'] = next((v for v in (False, 'low') if any(type(v) is type(x) and x==v for x in values)), None)
        a.update(model=model, reasoning_mode=mode, context_ceiling=ceiling)
        a['options']['temperature'] = temperature
        # A smaller ceiling is explicit, but must still accommodate the base profile.
        self._validate_agent(agent, a)
        temp = None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.agents-', suffix='.tmp', delete=False) as f:
                temp = Path(f.name)
                f.write((json.dumps(updated, ensure_ascii=False, indent=2)+'\n').encode('utf-8'))
                f.flush(); os.fsync(f.fileno())
            if path.read_bytes() != original:
                raise ValueError('La configuración cambió durante la edición; no se guardaron cambios.')
            os.replace(temp, path)
        finally:
            if temp is not None: temp.unlink(missing_ok=True)
        self.agents = updated
        return self.profile(agent)
