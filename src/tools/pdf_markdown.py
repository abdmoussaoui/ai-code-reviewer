"""Safe Markdown-to-ReportLab flowables for untrusted synthesis text."""
from html import escape
from urllib.parse import urlsplit
from markdown_it import MarkdownIt
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, Spacer, Table, TableStyle, HRFlowable

PARSER = MarkdownIt('commonmark', {'html': False}).enable('table')


def markdown_flowables(text, body, heading, code_font, width):
    tokens = PARSER.parse(text or '')
    code = ParagraphStyle('MarkdownCode', parent=body, fontName=code_font, fontSize=8,
                          leading=11, backColor=colors.HexColor('#F1F5F9'),
                          borderPadding=6, wordWrap='CJK')
    quote = ParagraphStyle('MarkdownQuote', parent=body, leftIndent=16,
                           textColor=colors.HexColor('#475569'))
    out = []

    def inline(children):
        parts = []
        links = []
        for t in children or []:
            if t.type == 'text': parts.append(escape(t.content))
            elif t.type == 'code_inline': parts.append('<font name="%s">%s</font>' % (code_font, escape(t.content)))
            elif t.type in ('strong_open', 'em_open'): parts.append('<b>' if t.type == 'strong_open' else '<i>')
            elif t.type in ('strong_close', 'em_close'): parts.append('</b>' if t.type == 'strong_close' else '</i>')
            elif t.type in ('softbreak', 'hardbreak'): parts.append('<br/>')
            elif t.type == 'link_open':
                href = t.attrGet('href') or ''
                safe = urlsplit(href).scheme.lower() in ('http', 'https', 'mailto')
                parts.append('<link href="%s" color="#2563EB">' % escape(href, quote=True) if safe else '')
                links.append(safe)
            elif t.type == 'link_close': parts.append('</link>' if links.pop() else '')
            elif t.type == 'image': parts.append(escape(t.content))
            elif t.type in ('html_inline', 'html_block'): parts.append(escape(t.content))
        return ''.join(parts)

    i = 0
    lists = []
    in_quote = False
    while i < len(tokens):
        token = tokens[i]
        if token.type == 'table_open':
            rows, row, header = [], None, False
            i += 1
            while i < len(tokens) and tokens[i].type != 'table_close':
                t = tokens[i]
                if t.type == 'tr_open': row = []
                elif t.type in ('th_open', 'td_open'): header = t.type == 'th_open'
                elif t.type == 'inline' and row is not None:
                    content = inline(t.children)
                    raw = t.content.strip().lower()
                    if raw in ('high', 'medium', 'low'):
                        content = '<font color="%s">%s</font>' % ({'high':'#DC2626','medium':'#D97706','low':'#16A34A'}[raw], content)
                    row.append(Paragraph(content or ' ', body))
                elif t.type == 'tr_close': rows.append(row)
                i += 1
            if rows:
                columns = max(map(len, rows))
                rows = [r + [''] * (columns-len(r)) for r in rows]
                table = Table(rows, colWidths=[width/columns]*columns, repeatRows=1, hAlign='LEFT', splitByRow=1)
                table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#E2E8F0')),
                    ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F8FAFC')]),
                    ('GRID',(0,0),(-1,-1),.4,colors.HexColor('#CBD5E1')),
                    ('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),6),
                    ('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]))
                out.extend([table, Spacer(1, 8)])
        elif token.type in ('bullet_list_open', 'ordered_list_open'):
            lists.append([token.type == 'ordered_list_open', int(token.attrGet('start') or 1)])
        elif token.type in ('bullet_list_close','ordered_list_close'):
            if lists: lists.pop()
        elif token.type == 'blockquote_open': in_quote = True
        elif token.type == 'blockquote_close': in_quote = False
        elif token.type in ('heading_open', 'paragraph_open'):
            if i + 1 < len(tokens) and tokens[i+1].type == 'inline':
                content = inline(tokens[i+1].children)
                if token.type == 'heading_open': style = heading
                elif in_quote: style = quote
                elif lists:
                    ordered, number = lists[-1]
                    prefix = str(number) + '.' if ordered else '\u2022'
                    lists[-1][1] += 1
                    content = escape(prefix) + '  ' + content
                    style = ParagraphStyle('ListItem', parent=body, leftIndent=12*len(lists), firstLineIndent=-8)
                else: style = body
                out.append(Paragraph(content or ' ', style))
                i += 1
        elif token.type in ('fence', 'code_block'):
            # Paragraphs can split at page breaks, unlike a single preformatted block.
            content = escape(token.content).replace(' ', '&#160;').replace('\n', '<br/>')
            out.append(Paragraph(content or ' ', code))
        elif token.type == 'hr': out.append(HRFlowable(width='100%', thickness=.5, color=colors.HexColor('#CBD5E1'), spaceBefore=5, spaceAfter=8))
        i += 1
    return out
