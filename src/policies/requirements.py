"""Conservative parsing of explicit numeric limits; ambiguous prose remains in the request."""
import re


def explicit_contract(request, *, max_words=None, web=None):
    if type(request) is not str or not request.strip() or len(request) > 12000:
        raise ValueError('Solicitud debe contener entre 1 y 12000 caracteres')
    limits = {int(m) for m in re.findall(
        r'(?:m[aá]ximo(?:\s+de)?|hasta|no\s+m[aá]s\s+de|maximum(?:\s+of)?|at\s+most|max\.?)\s+(\d+)\s+(?:palabras|words)\b',
        request, re.I)}
    if len(limits) > 1:
        raise ValueError('Límites de palabras contradictorios; aclara la solicitud')
    detected = next(iter(limits), 0)
    if max_words is not None and limits and max_words != detected:
        raise ValueError('--max-words contradice la solicitud')
    limit = detected if max_words is None else max_words
    if type(limit) is not int or not 0 <= limit <= 4000:
        raise ValueError('Límite de palabras entre 0 y 4000 (0: sin límite explícito)')
    forbidden = bool(re.search(
        r'\b(?:sin\s+(?:acceso\s+a\s+)?(?:internet|web)|no\s+(?:uses|usar|consultes|consultar|busques|buscar|accedas\s+a)\s+(?:en\s+)?(?:la\s+)?(?:internet|web|wikipedia)|without\s+(?:internet|web))\b'
        r'|\b(?:sin|no)\s+(?:consultar|consultes|usar|uses|busques|buscar)\s+[^.;!?\n]{0,100}\b(?:ni|o)\s+(?:internet|web)\b'
        r'|\bno\s+(?:ejecutes|ejecutar)\b[^.;!?\n]{0,100}\bni\s+(?:consultes|consultar|uses|usar)\s+(?:(?:documentos|fuentes)\s+(?:ni|o)\s+)?(?:internet|web)\b', request, re.I)) or bool(re.search(r'\bno\s+quiero\s+que\s+(?:consultes|uses|busques|navegues)\s+(?:en\s+)?(?:la\s+)?(?:internet|web|wikipedia)\b|\bdo not (?:browse|search|use) (?:the )?(?:web|internet)\b', request, re.I))
    if web is not None and web not in ('allowed', 'forbidden', 'unspecified'):
        raise ValueError('Política web inválida')
    if forbidden and web not in (None, 'forbidden'):
        raise ValueError('Política web contradice la solicitud')
    return {'max_words': limit, 'web_policy': 'forbidden' if forbidden else web or 'unspecified'}


def forbids_documents(request):
    """Recognize explicit common prohibitions, not general natural language."""
    return bool(re.search(
        r'\bsin\s+(?:(?:consultar|usar|buscar)\s+)?(?:documentos|(?:la\s+)?biblioteca)\b'
        r'|\bno\s+(?:consultes|consultar|uses|usar)\s+(?:documentos|(?:la\s+)?biblioteca)\b'
        r'|\bno\s+(?:ejecutes|ejecutar)\b[^.;!?\n]{0,100}\bni\s+(?:consultes|consultar|uses|usar)\s+(?:documentos|(?:la\s+)?biblioteca)\b',
        request, re.I))


def requires_library(request):
    return not forbids_documents(request) and bool(re.search(
        r'\b(?:usa|utiliza|consulta|busca\s+en|basad[oa]\s+en|seg[uú]n|a\s+partir\s+de)\s+(?:solo\s+|[uú]nicamente\s+)?(?:mi\s+biblioteca|la\s+biblioteca|mis\s+documentos|documentos\s+locales)\b', request, re.I))


def requires_sources(request):
    return bool(re.search(r'\b(?:con\s+fuentes|cita\s+(?:las\s+)?fuentes|referencias\s+documentales|fuentes\s+verificables)\b', request, re.I))


def declines_more_help(text):
    """Only explicit conversational closure; bare 'no' may answer a yes/no question."""
    return bool(re.fullmatch(r'\s*(?:no\s*,?\s*gracias|no\s+necesito\s+(?:nada\s+)?m[aá]s|no\s+quiero\s+(?:nada\s+)?m[aá]s|eso\s+es\s+todo|hasta\s+luego|adi[oó]s)[.!¡¿?\s]*', text, re.I))


def suggest_search(request):
    """UI hint only. Never authorizes a query or copies user content into it."""
    try:
        if explicit_contract(request)['web_policy'] == 'forbidden' or requires_library(request):
            return False
    except ValueError:
        return False
    return requires_sources(request) or bool(re.search(
        r'\b(?:investiga\w*|actualidad|recientes?|noticias|busca en internet|busca en la web|wikipedia|fuentes públicas)\b',
        request, re.I))
