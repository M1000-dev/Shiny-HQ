"""Deterministic exports of reviewed content; never execute model output."""
import hashlib
import ast
import json
import re
from pathlib import Path
import tempfile
import os
from xml.sax.saxutils import escape
from src.tools.public_web import reference_url
from src.tools.projects import project_files, write_project


def wants_pdf(request):
    if re.search(r'\b(?:sin\s+|no\s+(?:lo\s+)?(?:crees|generes|hagas|exportes|quiero)\s+(?:en\s+)?)(?:un\s+)?(?:archivo\s+)?pdf\b', request, re.I):
        return False
    return bool(re.search(r'\b(?:en\s+(?:un\s+)?(?:archivo\s+)?pdf|(?:genera|crea|haz|exporta|guarda|entrega|dame|quiero)\s+(?:un\s+)?(?:archivo\s+)?pdf)\b', request, re.I))


def wants_python(request):
    """Detect explicit single Python file requests, not every mention of Python."""
    if (re.search(r'\bpython\b', request, re.I) and re.search(r'\bentr[eé]game (?:el|un) programa\b', request, re.I)
            and not re.search(r'\b(?:no|sin)\s+(?:me\s+)?(?:entreg\w*|gener\w*|programa|archivos?)\b', request, re.I)):
        return True
    target = r'(?:archivo|fichero)\s+(?:(?:de|en)\s+)?(?:python\b|\.py\b|[\w-]+\.py\b)'
    if re.search(r'\b(?:sin\s+(?:(?:crear|generar|hacer|guardar|exportar)\s+)?(?:un\s+)?|no\s+(?:lo\s+)?(?:crees|generes|hagas|guardes|exportes|quiero)\s+(?:en\s+)?(?:un\s+)?)' + target, request, re.I):
        return False
    return bool(re.search(r'\b(?:crea|crear|genera|generar|haz|hazme|escribe|dame|entrega|entr[eé]game|guarda|exporta|quiero|necesito|en)\s+(?:un\s+)?' + target, request, re.I) or
                re.search(r'\b(?:gu[aá]rdalo|entr[eé]galo|exporta|genera|crea)\s+(?:en\s+|un\s+)?\.py\b', request, re.I))


def python_source(text):
    if not isinstance(text, str) or len(text) > 300000:
        raise ValueError('La respuesta supera el tamaño permitido para un archivo Python')
    fence = r'^ {0,3}(\x60{3}|~{3})(?:python3?|py)[ \t]*\r?\n(.*?)^ {0,3}\1[ \t]*\r?$'
    # Some complete model replies attach the final fence to the last call.
    # Accept that single formatting defect only at EOF, never infer a missing fence.
    marker = chr(96) * 3
    if text.count(marker) == 2 and text.rstrip().endswith(')' + marker):
        text = text.rstrip()[:-3] + '\n' + marker
    blocks = [m[2] for m in re.finditer(fence, text, re.M | re.S | re.I)]
    openings = re.findall(r'(?im)^ {0,3}(?:\x60{3}|~{3})(?:python3?|py)[ \t]*\r?$', text)
    if len(blocks) != 1 or len(openings) != 1:
        raise ValueError('Se necesita exactamente un bloque Python completo. No se combinarán fragmentos automáticamente.')
    source = blocks[0].rstrip() + '\n'
    if not source.strip() or len(source.encode('utf-8')) > 150000 or '\x00' in source:
        raise ValueError('Código vacío o demasiado grande')
    try:
        # Syntax/compile checks only; never import or execute the generated program.
        compile(source, '<Shiny HQ export>', 'exec', dont_inherit=True)
    except (SyntaxError, ValueError, RecursionError, OverflowError) as exc:
        raise ValueError('El código Python no es sintácticamente válido; no se creó un archivo') from exc
    return source


def python_warnings(source):
    """Small, conservative advisory checks. Not a sandbox or proof of correctness."""
    tree = ast.parse(source)
    warnings = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ('eval','exec'):
            warnings.append('Usa eval/exec: revisa que no se interprete entrada no confiable; para cálculos prefiere operaciones explícitas.')
            break
    for scope in ast.walk(tree):
        if not isinstance(scope, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        seen = {}
        containers = {}
        for statement in scope.body:
            if isinstance(statement, ast.Assign):
                for target in statement.targets:
                    if not isinstance(target, ast.Name):
                        continue
                    seen.pop(('widget', target.id), None)
                    containers.pop(target.id, None)
                    call = statement.value
                    if (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                            and call.func.attr in ('Button','Label','Canvas','Entry','Frame','Text','Scrollbar')
                            and call.args and isinstance(call.args[0], ast.Name)):
                        containers[target.id] = call.args[0].id
            if not isinstance(statement, ast.Expr) or not isinstance(statement.value, ast.Call):
                continue
            fn = statement.value.func
            if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and fn.attr in ('pack','grid'):
                widget = fn.value.id
                key = ('container', containers[widget]) if widget in containers else ('widget', widget)
                methods = seen.setdefault(key, set())
                methods.add(fn.attr)
                if len(methods) == 2:
                    warnings.append(f'Línea {statement.lineno}. Se combinan pack y grid. Utiliza un solo gestor por contenedor.')
    import sys
    from importlib.metadata import packages_distributions
    known = None
    protected = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Try) and any(h.type is None or any(
            isinstance(n, ast.Name) and n.id in ('ValueError','Exception','BaseException')
            for n in ast.walk(h.type)) for h in node.handlers):
            for stmt in node.body:
                protected.update(ast.walk(stmt))
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ('int','float')
                and node not in protected and node.args and isinstance(node.args[0], ast.Call)
                and isinstance(node.args[0].func, ast.Name) and node.args[0].func.id == 'input'):
            warnings.append(f'Línea {node.lineno}. Valida la entrada numérica y gestiona ValueError.')
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or '']
            for name in names:
                base = name.split('.')[0]
                if base and base not in sys.stdlib_module_names:
                    if known is None:
                        known = packages_distributions()
                    if base not in known:
                        warnings.append(f'Línea {node.lineno}. Dependencia no localizada en este entorno: {base}. Declara cómo obtenerla o usa la biblioteca estándar.')
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body[1:] if ast.get_docstring(node) is not None else node.body
            if len(body)==1 and (isinstance(body[0], ast.Pass) or
                    isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and body[0].value.value is Ellipsis):
                warnings.append(f'Línea {node.lineno}. La función {node.name} está vacía. Implementa su comportamiento.')
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Div,ast.FloorDiv,ast.Mod)) and isinstance(node.right, ast.Constant) and node.right.value == 0:
            warnings.append(f'Línea {node.lineno}. División por cero. Comprueba el divisor antes de calcular.')
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ('eval','exec'):
            warnings.append(f'Línea {node.lineno}. Revisa eval/exec y evita evaluar entradas como código.')
    return list(dict.fromkeys(warnings))


def portable_report(state):
    if state.get('status') != 'reviewed_no_blockers' or not state.get('final'):
        raise ValueError('Solo se exportan entregas reales revisadas')
    final = state['final']
    # Explicitly share final, plan, and public references only; no snapshots,
    # raw events, attachment text, absolute paths, internal configs or credentials.
    return {'schema': 'shiny-hq-report-v1', 'job': state['id'], 'status': state['status'],
            'created': state.get('created',''), 'title': state['request'][:160],
            'deliverable': final['deliverable'], 'limitations': final['limitations'],
            'steps': [{'department': r['department'], 'objective': r['objective'], 'done': r['done']} for r in state['planTasks']],
            'sources': [{'id': r['id'], 'title': r['title'],
                         **({'origin': r.get('fragment', ''), 'sha256': r.get('sha256', '')}
                            if re.fullmatch(r'W[1-3]', r['id']) else {}),
                         'url': r['source'] if re.fullmatch(r'W[1-3]', r['id']) and (re.fullmatch(r'https://es\.wikipedia\.org/\?curid=[1-9]\d*', r['source']) or (r.get('fragment','').startswith('Brave Search,') and reference_url(r['source']))) else ''} for r in state['sources']
                        if r['id'] in final['evidence_ids']],
            'elapsed_seconds': state['elapsedSeconds']}


def render_pdf(report, target):
    try:
        from reportlab.lib import colors
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.enums import TA_LEFT
        from reportlab.lib.pagesizes import A4
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
    except ImportError as exc:
        raise ValueError('Instala requirements-tools.txt para generar PDF') from exc
    # ReportLab ships Bitstream Vera; use a system Unicode font where available.
    import reportlab
    candidates = [Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/'arial.ttf',
                  Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'),
                  Path(reportlab.__file__).parent/'fonts'/'Vera.ttf']
    font_path = next((p for p in candidates if p.is_file()), None)
    font = 'Helvetica'
    if font_path:
        font = 'ShinyExport'
        pdfmetrics.registerFont(TTFont(font, str(font_path)))
        bold = font_path.with_name({'arial.ttf':'arialbd.ttf','DejaVuSans.ttf':'DejaVuSans-Bold.ttf'}.get(font_path.name,'VeraBd.ttf'))
        if bold.is_file():
            pdfmetrics.registerFont(TTFont(font+'Bold', str(bold)))
            pdfmetrics.registerFontFamily(font, normal=font, bold=font+'Bold')
    base = ParagraphStyle('body', fontName=font, fontSize=10, leading=15, textColor=colors.HexColor('#172b45'), spaceAfter=5, splitLongWords=1, alignment=TA_LEFT)
    heading = ParagraphStyle('heading', parent=base, keepWithNext=True, fontSize=15, leading=20, spaceBefore=10, spaceAfter=8, textColor=colors.HexColor('#283d78'))
    title = ParagraphStyle('title', parent=heading, fontSize=21, leading=27)
    doc = SimpleDocTemplate(str(target), pagesize=A4, rightMargin=45, leftMargin=45, topMargin=48, bottomMargin=48, title='Shiny HQ — Entrega revisada', author='Shiny HQ')
    story = [Paragraph('Shiny HQ', title), Paragraph(escape(report['title']), heading), Paragraph('Entrega revisada', base), Spacer(1, 8)]
    from src.tools.report_layout import append_blocks
    def add_text(text):
        append_blocks(story, text, base, heading)
    add_text(report['deliverable'])
    if report['limitations']:
        story.append(Paragraph('Limitaciones', heading))
        for item in dict.fromkeys(report['limitations']):
            add_text('• ' + item)
    if report['sources']:
        story.append(Paragraph('Referencias utilizadas', heading))
        for ref in report['sources']:
            # Display provenance literally, even if a title contains markup.
            label = f"[{ref['id']}] {ref['title']} — {ref['url'] or 'Fuente local (ruta omitida)'}"
            story.append(Paragraph(escape(label), base))
            if ref.get('origin'):
                story.append(Paragraph(escape(ref['origin']), base))
    def footer(canvas, doc):
        canvas.saveState(); canvas.setFont(font, 8); canvas.setFillColor(colors.HexColor('#53647c'))
        canvas.drawString(45, 27, 'SHINY HQ  |  Entrega revisada'); canvas.drawRightString(A4[0]-45, 27, str(doc.page)); canvas.restoreState()
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def export(state, root, kind):
    report = portable_report(state)
    if kind not in ('pdf','json','py','zip') or not re.fullmatch(r'[0-9a-f]{32}', report['job']):
        raise ValueError('Tipo de exportación o identificador inválido')
    source = python_source(report['deliverable']) if kind == 'py' else None
    project = project_files(report['deliverable']) if kind == 'zip' else None
    root = Path(root).resolve()
    directory = root/'outputs'/'shiny'
    if not directory.resolve().is_relative_to(root):
        raise ValueError('Carpeta de exportación fuera del proyecto')
    directory.mkdir(parents=True, exist_ok=True)
    # Unique name, never overwrite an existing file, no user/model path.
    with tempfile.NamedTemporaryFile(dir=directory, prefix=f"{report['job'][:8]}-", suffix='.'+kind, delete=False) as f:
        path = Path(f.name)
    try:
        if kind == 'pdf': render_pdf(report, path)
        elif kind == 'zip': write_project(project, path)
        elif kind == 'py': path.write_text(source, encoding='utf-8', newline='\n')
        else: path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        record = {'kind':kind, 'name':path.name, 'path':str(path), 'sha256':hashlib.sha256(path.read_bytes()).hexdigest(), 'size':path.stat().st_size}
        if kind == 'zip':
            record['warnings'] = ['Proyecto sin ejecutar. Revisa los archivos antes de usarlos.']
        if kind == 'py': record['warnings'] = python_warnings(source)
        return record
    except BaseException:
        path.unlink(missing_ok=True)
        raise
