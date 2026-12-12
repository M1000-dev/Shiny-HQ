"""Restricted Markdown and math to ReportLab flowables. No HTML or TeX engine."""
import re
from xml.sax.saxutils import escape


def math_text(text):
    def matrix(match):
        rows = re.split(r'\\\\', match[1])
        return '[ ' + ', '.join('[' + ', '.join(cell.strip() for cell in row.split('&')) + ']'
                                  for row in rows if row.strip()) + ' ]'
    text = re.sub(r'\\+begin\{[bp]?matrix\}(.{1,3000}?)\\+end\{[bp]?matrix\}', matrix, text, flags=re.S)
    text = re.sub(r'\\frac\{([^{}]+)\}\{([^{}]+)\}', r'(\1)/(\2)', text)
    text = re.sub(r'\\sqrt\{([^{}]+)\}', r'√(\1)', text)
    for name, symbol in {'times':'×', 'cdot':'·', 'div':'÷', 'leq':'≤', 'geq':'≥', 'neq':'≠',
                         'pi':'π', 'alpha':'α', 'beta':'β', 'pm':'±', 'approx':'≈'}.items():
        text = re.sub(r'\\'+name+r'\b', symbol, text)
    text = re.sub(r'\\\[(.{0,4096}?)\\\]|\\\((.{0,4096}?)\\\)|\$\$(.{0,4096}?)\$\$', lambda m: next(g for g in m.groups() if g is not None).strip(), text, flags=re.S)
    return re.sub(r'(?<!\\)\$([^$\n]{1,250})\$', r'\1', text)


def append_blocks(story, text, body, heading):
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

    code = ParagraphStyle('source', parent=body, fontName='Courier', fontSize=9, leading=12,
                          backColor=colors.HexColor('#edf2f8'), leftIndent=8, spaceAfter=1)
    cell = ParagraphStyle('cell', parent=body, fontSize=9, leading=12, spaceAfter=0)

    def inline(line):
        safe = escape(line)
        safe = re.sub(r'\*\*([^*\n]+)\*\*', r'<b>\1</b>', safe)
        return re.sub(r'\x60([^\x60\n]+)\x60', r'<font name="Courier">\1</font>', safe)

    def prose(chunk):
        lines = math_text(chunk).splitlines()
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            i += 1
            if not line or line == '---':
                if story and not getattr(getattr(story[-1], 'style', None), 'keepWithNext', False):
                    story.append(Spacer(1, 5))
                continue
            if '|' in line and i < len(lines) and re.fullmatch(r'[| :\-]+', lines[i]) and '---' in lines[i]:
                def split(row):
                    return [v.strip() for v in row.strip().strip('|').split('|')]
                rows = [split(line)]
                if 1 < len(rows[0]) <= 8:
                    i += 1
                    while i < len(lines) and '|' in lines[i] and len(split(lines[i])) == len(rows[0]):
                        rows.append(split(lines[i]))
                        i += 1
                    data = [[Paragraph(inline(v), cell) for v in r] for r in rows]
                    table = Table(data, colWidths=[480/len(rows[0])]*len(rows[0]), repeatRows=1, splitInRow=1)
                    table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#dce6fa')),
                                               ('GRID',(0,0),(-1,-1),0.4,colors.HexColor('#c0cadb')),
                                               ('VALIGN',(0,0),(-1,-1),'TOP')]))
                    story.extend([table, Spacer(1,8)])
                    continue
            header = re.match(r'^#{1,6}\s+(.+)', line)
            if header:
                story.append(Paragraph(inline(header[1]), heading))
            else:
                line = re.sub(r'^[-*+]\s+', '• ', line)
                story.append(Paragraph(inline(line), body))

    pending, fenced = [], False
    for raw in text.splitlines():
        line = ''.join(c for c in raw if c >= ' ' or c == '\t').expandtabs(4)
        if line.lstrip().startswith(chr(96)*3):
            if not fenced:
                prose('\n'.join(pending))
                pending = []
            fenced = not fenced
        elif fenced:
            story.append(Paragraph(escape(line).replace(' ', '&#160;') or '&#160;', code))
        else:
            pending.append(line)
    prose('\n'.join(pending))
