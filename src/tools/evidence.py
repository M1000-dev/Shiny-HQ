"""Bounded, explicitly selected evidence. No model chooses a URL or a local path."""
import hashlib
import json
import re
import subprocess
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
import time
from src.tools.public_web import request_json, reference_url

MAX_ATTACHMENT = 5_000_000
MAX_TEXT = 12000
STOP = set('de del la el los las un una unos unas y o en por para con sin sobre que qué se su sus al como cómo es son ser hacer explica explicar acerca tema información informacion investigar investigación resumen documento documentos the a an and or of in on for to with is are about explain research'.split())

class NoRelevantEvidence(ValueError):
    pass


def terms(text):
    text = ''.join(c for c in unicodedata.normalize('NFKD', text.casefold()) if not unicodedata.combining(c))
    return {w for w in re.findall(r'[^\W_]+', text) if len(w) >= 3 and w not in STOP}


def relevant(query, hit):
    """Conservative heuristic, not proof. Ranking alone never establishes relevance."""
    wanted = terms(query)
    actual = terms(hit['title'] + ' ' + hit['text'])
    shared = wanted & actual
    score = hit.get('cosine')
    if not wanted or type(score) not in (int, float):
        return False
    # A lexical anchor plus semantic signal; strong exact lexical matches can
    # survive a lower semantic score. Do not accept a generic top-ranked hit.
    coverage = len(shared) / len(wanted)
    return bool(shared) and ((score >= .42 and coverage >= .25) or (coverage >= .75 and score >= .25))


def attachment(path):
    p = Path(path)
    if not p.is_absolute() or str(p).startswith(('\\\\', '//')) or not p.is_file() or p.is_symlink():
        raise ValueError('Selecciona un archivo local normal')
    if p.suffix.lower() not in ('.txt', '.md', '.csv', '.pdf', '.docx'):
        raise ValueError('Adjuntos admitidos: TXT, Markdown, CSV, DOCX y PDF con texto')
    with p.open('rb') as f:
        raw = f.read(MAX_ATTACHMENT + 1)
    if len(raw) > MAX_ATTACHMENT:
        raise ValueError('Adjunto supera 5 MB')
    if p.suffix.lower() in ('.pdf', '.docx'):
        kind = p.suffix[1:].lower()
        try:
            proc = subprocess.run([sys.executable, '-I', str(Path(__file__).with_name(kind + '_extract.py'))],
                                  input=raw, capture_output=True, timeout=20, check=True,
                                  creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            result = json.loads(proc.stdout)
        except subprocess.TimeoutExpired as exc:
            raise ValueError(f'{kind.upper()} demasiado complejo. Utiliza un extracto de texto') from exc
        except (subprocess.CalledProcessError, ValueError) as exc:
            raise ValueError(f'No se pudo extraer texto del {kind.upper()}') from exc
        if 'error' in result:
            raise ValueError(result['error'])
        text = result['text']
    else:
        try:
            text = raw.decode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig')
        except UnicodeDecodeError as exc:
            raise ValueError('Guarda el archivo como UTF-8') from exc
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    if not text.strip() or '\x00' in text or len(text) > MAX_TEXT:
        raise ValueError('Adjunto vacío, binario o superior a 12000 caracteres; selecciona un extracto')
    # Local absolute paths are deliberately not persisted in model evidence.
    name = ' '.join(p.name.split())[:160]
    return f'{name}\nFuente: Adjunto local seleccionado por el usuario\nFragmento: texto extraído\nSHA256: {hashlib.sha256(raw).hexdigest()}\n{text}'


def public_query(value):
    if type(value) is not str or not 1 <= len(value.strip()) <= 240 or any(ord(c) < 32 for c in value):
        raise ValueError('Escribe una consulta pública de 1 a 240 caracteres')
    return value.strip()


def extend_public(fresh, previous):
    # Keep the leading new hit, a distinct retained reference and the next
    # pertinent hit. Provenance stays intact. No previous text goes to the API.
    old = [v for k, v in previous.items() if re.fullmatch(r'W[1-3]', k)]
    new = list(fresh.values())
    merged, seen = {}, set()
    for text in new[:1] + old[:1] + new[1:] + old[1:]:
        if not isinstance(text, str):
            raise ValueError('Referencia pública inválida')
        url = next((line for line in text.splitlines()[:2] if line.startswith('Fuente: ')), text)
        if url in seen or sum(map(len,merged.values())) + len(text) > 11500:
            continue
        merged[f'W{len(merged)+1}'] = text
        seen.add(url)
        if len(merged) == 3:
            break
    if not merged:
        raise NoRelevantEvidence('Sin referencias públicas válidas')
    return merged


def _get_wiki(params):
    return request_json('Wikipedia', params)


def passages(text, query, limit=3500):
    """Rank intact paragraphs or complete sentences. Omit a truncated final sentence."""
    wanted = terms(query)
    section = 'Introducción'
    candidates = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith('=='):
            section = line.strip('= ')[:120]
            continue
        if section.casefold() in ('véase también', 'referencias', 'enlaces externos', 'bibliografía'):
            continue
        if len(line) > 900:
            pieces = re.split(r'(?<=[.!?])\s+', line)
        else:
            pieces = [line]
        if len(candidates) >= 4000:
            break
        for piece in pieces:
            if len(candidates) >= 4000:
                break
            if len(piece) > limit or not piece:
                continue
            if piece.endswith(('…', '...')) or ((len(piece) > 75 or '. ' in piece) and piece[-1] not in '.!?»”)]'):
                last = max(piece.rfind(mark) for mark in ('. ', '! ', '? '))
                if last < 0:
                    continue
                piece = piece[:last+1]
            score = len(wanted & terms(section+' '+piece))
            if not candidates:
                score += 4
            if re.search(r'\b(?:aplicaciones|limitaciones|desafíos|decoherencia|obstáculos|ventajas)\b', piece, re.I):
                score += 2
            if re.search(r'aplicaci|limitaci|desafío|riesgo|problema', section, re.I):
                score += 1
            candidates.append((score, len(candidates), section, piece))
    chosen = []
    used = 0
    for score, index, heading, piece in sorted(candidates, key=lambda r: (-r[0], r[1])):
        if not score and index > 1:
            continue
        if used + len(piece)+len(heading)+5 <= limit:
            chosen.append((index, heading, piece))
            used += len(piece)+len(heading)+5
    return '\n'.join(f'[{heading}] {piece}' for _, heading, piece in sorted(chosen))


def _reference(title, url, origin, text):
    stamp = datetime.now(timezone.utc).isoformat()
    return (f'{" ".join(title.split())[:200]}\nFuente: {url}\nFragmento: {origin}\n'
            f'SHA256: {hashlib.sha256(text.encode()).hexdigest()}\nConsultado: {stamp}\n{text}')


def search_public(query, *, get=_get_wiki):
    query = public_query(query)
    common = {'action':'query', 'format':'json', 'formatversion':2}
    result = get({**common, 'generator':'search', 'gsrsearch':query, 'gsrnamespace':0,
                  'gsrlimit':3, 'prop':'info'})
    def page_list(response):
        data = response.get('query', {})
        if not isinstance(data, dict) or not isinstance(data.get('pages', []), list):
            raise ValueError('Respuesta de búsqueda inválida')
        return [p for p in data.get('pages', []) if isinstance(p, dict)]
    pages = page_list(result)
    evidence = {}
    wanted = terms(query)
    deadline = time.monotonic()+25
    for page in sorted(pages, key=lambda p: p.get('index') if type(p.get('index')) is int else 100)[:3]:
        pid, title = page.get('pageid'), page.get('title')
        if type(pid) is not int or pid <= 0 or type(title) is not str or time.monotonic() > deadline:
            continue
        if 'extract' not in page:
            try:
                details = get({**common, 'pageids':pid, 'prop':'extracts|info', 'explaintext':1, 'exsectionformat':'wiki'})
            except ValueError:
                if evidence:
                    break
                raise
            page = next((p for p in page_list(details) if p.get('pageid') == pid), {})
        extract = page.get('extract')
        if not isinstance(extract, str) or not extract.strip():
            continue
        fragment = passages(extract, query, 4300 if not evidence else 2200)
        overlap = wanted & terms(title+' '+fragment)
        if not fragment or not overlap or len(overlap) < min(len(wanted), 2):
            continue
        rev = page.get('lastrevid')
        source = 'Wikipedia (CC BY-SA), secciones seleccionadas'
        if type(rev) is int:
            source += f', revisión {rev}'
        evidence[f'W{len(evidence)+1}'] = _reference(title, 'https://es.wikipedia.org/?curid='+str(pid), source, fragment)
    if not evidence:
        raise NoRelevantEvidence('Sin referencias públicas pertinentes en Wikipedia')
    return evidence


def search_brave(query, *, get=request_json):
    """Optional general search. Results are snippets, not visits to result URLs."""
    query = public_query(query)
    result = get('Brave Search', {'q':query, 'count':5, 'search_lang':'es', 'text_decorations':'false'})
    evidence = {}
    web = result.get('web', {})
    if not isinstance(web, dict) or not isinstance(web.get('results', []), list):
        raise ValueError('Respuesta de búsqueda inválida')
    for hit in web.get('results', [])[:5]:
        if not isinstance(hit, dict) or not all(isinstance(hit.get(k), str) for k in ('title','url','description')):
            continue
        url = hit.get('url', '')
        if not reference_url(url):
            continue
        title = re.sub(r'<[^>]{0,500}>', '', hit['title'][:500])
        text = re.sub(r'<[^>]{0,500}>', '', hit['description'][:8000])
        fragment = passages(text, query, 1500)
        if not fragment or not terms(query) & terms(title+' '+fragment):
            continue
        evidence[f'W{len(evidence)+1}'] = _reference(title, url, 'Brave Search, extracto de búsqueda', fragment)
        if len(evidence) == 3:
            break
    if not evidence:
        raise NoRelevantEvidence('Sin referencias públicas pertinentes en Brave Search')
    return evidence
