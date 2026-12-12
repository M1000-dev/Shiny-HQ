"""Trusted bounded PDF extraction worker. Never execute content or contact URLs."""
import json
import sys
from io import BytesIO


def main():
    try:
        from pypdf import PdfReader
    except ImportError:
        raise ValueError('Instala requirements-tools.txt para leer PDF')
    raw = sys.stdin.buffer.read(5_000_001)
    if len(raw) > 5_000_000:
        raise ValueError('Adjunto supera 5 MB')
    reader = PdfReader(BytesIO(raw))
    if reader.is_encrypted or len(reader.pages) > 20:
        raise ValueError('PDF cifrado o de más de 20 páginas: usa un extracto')
    parts, length = [], 0
    for i, page in enumerate(reader.pages, 1):
        text = page.extract_text() or ''
        length += len(text)
        if length > 12000:
            raise ValueError('Adjunto supera 12000 caracteres de texto; selecciona un extracto')
        parts.append(f'Página {i}\n{text}')
    if not any(p.split('\n', 1)[1].strip() for p in parts):
        raise ValueError('PDF sin texto extraíble; no se admite OCR')
    return {'text': '\n\n'.join(parts)}


if __name__ == '__main__':
    try:
        result = main()
    except ValueError as exc:
        result = {'error': str(exc)[:200]}
    except Exception:
        result = {'error': 'PDF inválido o no compatible'}
    sys.stdout.buffer.write(json.dumps(result, ensure_ascii=False).encode('utf-8'))
