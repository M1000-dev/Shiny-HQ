"""Read only the main Word XML text. No extraction, relationships or active content."""
from io import BytesIO
import json
import sys
from xml.etree import ElementTree
from zipfile import ZipFile, ZIP_STORED, ZIP_DEFLATED


def extract(raw):
    if len(raw) > 5_000_000:
        raise ValueError('Adjunto supera 5 MB')
    with ZipFile(BytesIO(raw)) as doc:
        entries = doc.infolist()
        if len(entries) > 500 or doc.namelist().count('word/document.xml') != 1:
            raise ValueError('Estructura de DOCX no admitida')
        entry = doc.getinfo('word/document.xml')
        if (entry.flag_bits & 1 or entry.compress_type not in (ZIP_STORED, ZIP_DEFLATED)
                or entry.file_size > 1_000_000):
            raise ValueError('DOCX cifrado o demasiado grande')
        with doc.open(entry) as stream:
            xml = stream.read(1_000_001).decode('utf-8-sig')
    if len(xml) > 1_000_000 or '<!' in xml or '\x00' in xml:
        raise ValueError('XML de DOCX no admitido')
    ns = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
    output = []
    parsed = ElementTree.iterparse(BytesIO(xml.encode('utf-8')), events=('end',))
    for _, node in parsed:
        if node.tag == ns + 't':
            output.append(node.text or '')
        elif node.tag in (ns + 'p', ns + 'br'):
            output.append('\n')
        elif node.tag == ns + 'tab':
            output.append('\t')
        node.clear()
    if parsed.root.tag != ns + 'document':
        raise ValueError('Documento de Word no reconocido')
    text = ''.join(output).strip()
    if not text or len(text) > 12000:
        raise ValueError('DOCX vacío o con más de 12000 caracteres. Selecciona un extracto.')
    return text


if __name__ == '__main__':
    try:
        result = {'text': extract(sys.stdin.buffer.read(5_000_001))}
    except ValueError as exc:
        result = {'error': str(exc)[:200]}
    except Exception:
        result = {'error': 'DOCX inválido o no compatible'}
    sys.stdout.buffer.write(json.dumps(result, ensure_ascii=False).encode('utf-8'))
