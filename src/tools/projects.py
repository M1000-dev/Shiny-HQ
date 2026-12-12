"""Bounded Python project manifests. Archive entries never become local paths."""
import json
import re
from zipfile import ZipFile, ZIP_DEFLATED

INSTRUCTION = (
    'El sistema creará el ZIP tras Quality. Entrega un único bloque Markdown json con el objeto '
    '{"files":[{"path":"main.py","content":"..."},{"path":"README.md","content":"..."}]}. '
    'Incluye el programa completo y sus módulos. De 2 a 16 archivos de texto UTF-8, al menos un .py. '
    'Extensiones .py, .md, .txt, .json. Rutas relativas sencillas ASCII con /, sin rutas ocultas. '
    'Hasta 60 KB por archivo y 180 KB en total. Conserva el manifiesto al consolidar. '
    'El sistema no ejecuta, descomprime ni instala nada.'
)
RESERVED = re.compile(r'(?:con|prn|aux|nul|com[0-9]|lpt[0-9])(?:\.|$)', re.I)


def wants_project(text):
    if re.search(r'\b(?:no\s+(?:me\s+)?(?:generes|crees|entregues|hagas|quiero)|sin)\b[^.,\n]{0,60}\b(?:zip|archivos|proyecto)\b', text, re.I):
        return False
    return all(re.search(pattern, text, re.I) for pattern in (
        r'\bpython\b', r'\b(?:crea|desarrolla|genera|quiero|necesito|dame|entr[eé]game|prepara|haz)\b',
        r'\b(?:(?:en|dividido en|separado en|proyecto[\w ]{0,40}con) (?:varios|m[uú]ltiples|dos|tres|cuatro|[2-9]) archivos|multifichero|(?:en|un|el|como) zip)\b'))


def _unique(pairs):
    obj = dict(pairs)
    if len(pairs) != len(obj):
        raise ValueError('Clave duplicada en el proyecto')
    return obj


def project_files(text):
    if not isinstance(text, str) or len(text) > 300000:
        raise ValueError('Proyecto demasiado grande')
    blocks = re.findall(r'^ {0,3}\x60{3}json[ \t]*\r?\n(.*?)^ {0,3}\x60{3}[ \t]*\r?$', text, re.M | re.S | re.I)
    if len(blocks) != 1:
        raise ValueError('Entrega un solo bloque json completo con los archivos del proyecto')
    try:
        manifest = json.loads(blocks[0], object_pairs_hook=_unique)
    except (ValueError, RecursionError) as exc:
        raise ValueError('El manifiesto del proyecto debe ser JSON válido sin claves duplicadas') from exc
    if (type(manifest) is not dict or set(manifest) != {'files'} or
            type(manifest['files']) is not list or not 2 <= len(manifest['files']) <= 16):
        raise ValueError('El proyecto requiere de 2 a 16 archivos')
    files, paths, folders = {}, set(), set()
    total = 0
    for entry in manifest['files']:
        if type(entry) is not dict or set(entry) != {'path','content'}:
            raise ValueError('Cada archivo requiere path y content')
        name, content = entry['path'], entry['content']
        if not isinstance(name, str) or len(name) > 160 or not name.endswith(('.py','.txt','.md','.json')):
            raise ValueError('Nombre o extensión no permitidos en el proyecto')
        parts = name.lower().split('/')
        if len(parts) > 5 or any(not re.fullmatch(r'[a-z0-9_][a-z0-9_.-]{0,62}', p)
                                 or p.endswith('.') or RESERVED.match(p) for p in parts):
            raise ValueError('Ruta de proyecto no permitida')
        parents = {'/'.join(parts[:i]) for i in range(1, len(parts))}
        if name.lower() in paths | folders or parents & paths:
            raise ValueError('Rutas de proyecto repetidas o en conflicto')
        if type(content) is not str or '\x00' in content:
            raise ValueError('Contenido de proyecto inválido')
        size = len(content.encode('utf-8'))
        total += size
        if size > 60000 or total > 180000:
            raise ValueError('El proyecto supera el límite de tamaño')
        try:
            if name.endswith('.py'):
                compile(content, name, 'exec', dont_inherit=True)
            elif name.endswith('.json'):
                json.loads(content, object_pairs_hook=_unique)
        except (ValueError, SyntaxError, OverflowError, RecursionError) as exc:
            raise ValueError('Sintaxis inválida en ' + name) from exc
        files[name] = content
        paths.add(name.lower())
        folders.update(parents)
    if not any(k.endswith('.py') and v.strip() for k,v in files.items()):
        raise ValueError('Falta un programa Python en el proyecto')
    return files


def write_project(files, target):
    # target is a new backend-generated file. Never extract model-provided names.
    with ZipFile(target, 'w', compression=ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content.encode('utf-8'))
