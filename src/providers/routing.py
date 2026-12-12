"""Sequential, model-aware routing over authorized loopback tunnels only."""
import json
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler
from src.providers.embeddings import NoRedirect, OllamaEmbeddings
from src.providers.ollama import OllamaProvider


def local_endpoint(url):
    u = urlsplit(url)
    if (u.scheme != 'http' or u.hostname not in ('localhost', '127.0.0.1', '::1')
            or u.username or u.password or u.path not in ('', '/') or u.query or u.fragment):
        raise ValueError('Solo túneles HTTP locales autorizados')
    return url.rstrip('/')


def inventory(url):
    opener = build_opener(ProxyHandler({}), NoRedirect())
    with opener.open(Request(local_endpoint(url) + '/api/tags'), timeout=5) as response:
        data = json.load(response)
    return {name for item in data['models'] for name in (item.get('name'), item.get('model')) if name}


class NodeRouter:
    """No model substitution/download. Re-probe before each sequential operation."""
    def __init__(self, registry, nodes=('SHINY-01',), *, probe=inventory, provider_class=OllamaProvider):
        self.registry, self.nodes = registry, tuple(nodes)
        self.probe, self.provider_class = probe, provider_class
        if not self.nodes or len(set(self.nodes)) != len(self.nodes):
            raise ValueError('Lista de nodos inválida')
        for name in self.nodes:
            node = registry.nodes[name]
            if node.get('enabled') is not True:
                raise ValueError('Nodo deshabilitado: ' + name)
            local_endpoint(node['url'])

    def select(self, model):
        failures = []
        for name in self.nodes:
            node = self.registry.nodes[name]
            if node.get('enabled') is not True:
                failures.append(name + ': deshabilitado')
                continue
            url = local_endpoint(node['url'])
            try:
                if model in self.probe(url):
                    return name, url
                failures.append(name + ': modelo ausente')
            except (OSError, ValueError, KeyError, TypeError) as exc:
                failures.append(name + ': no disponible (' + type(exc).__name__ + ')')
        raise RuntimeError('Sin nodo disponible para ' + model + '; ' + '; '.join(failures))

    def __call__(self, agent, *_):
        model = self.registry.profile(agent)['name']
        name, url = self.select(model)
        provider = self.provider_class(url, timeout=240)
        provider.node_id = name
        return provider

    def embeddings(self):
        model = self.registry.models['embedding']['name']
        name, url = self.select(model)
        provider = OllamaEmbeddings(url, model=model)
        provider.node_id = name
        return provider
