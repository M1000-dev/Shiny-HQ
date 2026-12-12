"""Fixed public JSON endpoints. No proxy, model URL, redirect or result-page fetch."""
from http.client import HTTPSConnection, HTTPException
from ipaddress import ip_address
import json
import os
import socket
import time
from urllib.parse import urlencode, urlsplit

ENDPOINTS = {'Wikipedia': ('es.wikipedia.org', '/w/api.php'),
             'Brave Search': ('api.search.brave.com', '/res/v1/web/search')}


def configured_provider():
    name = os.getenv('SHINY_SEARCH_PROVIDER', 'Wikipedia')
    token = os.getenv('BRAVE_SEARCH_API_KEY', '')
    if name not in ENDPOINTS or (name == 'Brave Search' and not (
            token and token.isascii() and token.isprintable() and not any(c.isspace() for c in token))):
        return None
    return name


def public_address(address):
    ip = ip_address(address)
    return ip.is_global and not ip.is_multicast and not ip.is_reserved


def reference_url(url):
    # References are displayed as inert text, never opened or fetched by this module.
    try:
        parsed = urlsplit(url)
        host = parsed.hostname or ''
        return (len(url) <= 600 and parsed.scheme == 'https' and not parsed.username
                and not parsed.password and parsed.port in (None, 443) and '.' in host
                and not host.endswith(('.local', '.internal', '.localhost')) and host[-1:].isalpha()
                and not any(c.isspace() or ord(c) < 32 or c == '\\' for c in url))
    except (TypeError, ValueError):
        return False


class PublicConnection(HTTPSConnection):
    def connect(self):
        # Pin the validated address while keeping TLS hostname verification and SNI.
        addresses = socket.getaddrinfo(self.host, 443, type=socket.SOCK_STREAM)
        if not addresses or not all(public_address(a[4][0]) for a in addresses):
            raise ValueError('Dirección de proveedor no permitida')
        address = next((a for a in addresses if a[0] == socket.AF_INET), addresses[0])
        sock = socket.socket(*address[:3])
        try:
            sock.settimeout(self.timeout)
            sock.connect(address[4])
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
        except BaseException:
            sock.close()
            raise


def request_json(name, params):
    host, path = ENDPOINTS[name]
    headers = {'User-Agent': 'ShinyHQ/1.0 (desktop educational reference search)',
               'Accept': 'application/json', 'Accept-Encoding': 'identity'}
    if name == 'Brave Search':
        if configured_provider() != name:
            raise ValueError('Proveedor de búsqueda no configurado')
        headers['X-Subscription-Token'] = os.environ['BRAVE_SEARCH_API_KEY']
    conn = PublicConnection(host, timeout=8)
    deadline = time.monotonic()+15
    try:
        conn.request('GET', path+'?'+urlencode(params), headers=headers)
        with conn.getresponse() as response:
            if response.status != 200 or response.headers.get_content_type() != 'application/json':
                raise ValueError(f'Búsqueda pública no disponible en {name} (HTTP {response.status})')
            raw = bytearray()
            while len(raw) <= 1_000_000:
                if time.monotonic() > deadline:
                    raise TimeoutError()
                chunk = response.read1(32768)
                if not chunk:
                    break
                raw.extend(chunk)
            if len(raw) > 1_000_000:
                raise ValueError('Respuesta de búsqueda demasiado grande')
            result = json.loads(raw)
            if not isinstance(result, dict) or 'error' in result:
                raise ValueError('Respuesta pública inválida')
            return result
    except (HTTPException, OSError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError('Búsqueda pública no disponible en ' + name) from exc
    finally:
        conn.close()
