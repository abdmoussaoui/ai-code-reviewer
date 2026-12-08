"""Build an in-memory PDF from an existing review, without executing analysis."""
from collections import Counter
from datetime import datetime
from io import BytesIO
from pathlib import Path
import os
import re
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                               TableStyle, Image)
from reportlab.graphics.shapes import Drawing, Rect, Line
from src.tools.report_presentation import split_report_synthesis
from src.tools.pdf_markdown import markdown_flowables

BLUE = colors.HexColor('#2563EB')
SLATE = colors.HexColor('#0F172A')
SEVERITY = {'high': '#DC2626', 'medium': '#D97706', 'low': '#16A34A'}


def redact(value):
    """Mask common credential forms before putting review text in the PDF."""
    text = str(value if value is not None else 'Not available')
    text = re.sub(r'(?i)(https?://)[^\s/@:]+:[^\s/@]+@', r'\1[REDACTED]@', text)
    text = re.sub(r'(?i)\b(bearer)\s+[A-Za-z0-9._~+/-]+=*', r'\1 [REDACTED]', text)
    text = re.sub(r'\b(?:gh[pousr]_[A-Za-z0-9_]{8,}|sk-[A-Za-z0-9_-]{8,}|AKIA[A-Z0-9]{16})\b', '[REDACTED]', text)
    text = re.sub(r'''(?ix)(["']?(?:api[_-]?key|access[_-]?token|auth[_-]?token|token|secret|password|passwd|credential)["']?\s*[:=]\s*)(["'])(.*?)(\2)''', r'\1\2[REDACTED]\4', text)
    text = re.sub(r'(?i)(\b(?:api[_-]?key|access[_-]?token|auth[_-]?token|token|secret|password|passwd|credential)\b\s*[:=]\s*)(?![\"\'])([^\s,;]+)', r'\1[REDACTED]', text)
    text = re.sub(r'(?im)^\s*-----BEGIN [^-]*PRIVATE KEY-----[\s\S]*?-----END [^-]*PRIVATE KEY-----', '[REDACTED PRIVATE KEY]', text)
    return text


def _font():
    families = [
        (Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts',
         ('arial.ttf', 'arialbd.ttf', 'ariali.ttf', 'arialbi.ttf', 'cour.ttf')),
        (Path('/usr/share/fonts/truetype/dejavu'),
         ('DejaVuSans.ttf', 'DejaVuSans-Bold.ttf', 'DejaVuSans-Oblique.ttf',
          'DejaVuSans-BoldOblique.ttf', 'DejaVuSansMono.ttf')),
    ]
    names = ('ReviewUnicode', 'ReviewUnicode-Bold', 'ReviewUnicode-Italic',
             'ReviewUnicode-BoldItalic', 'ReviewMono')
    for directory, files in families:
        paths = [directory / filename for filename in files]
        if all(path.is_file() for path in paths):
            for name, path in zip(names, paths):
                if name not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont(name, str(path)))
            pdfmetrics.registerFontFamily('ReviewUnicode', normal=names[0], bold=names[1],
                                          italic=names[2], boldItalic=names[3])
            return names[0]
    raise RuntimeError('Arial or DejaVu Sans regular, bold, italic and monospaced fonts are required.')


def generate_pdf_report(result, source=None, configuration=None, execution_time=None,
                        architecture=None, reviewed_at=None):
    """Return PDF bytes; optional metadata is omitted when unavailable."""
    font = _font()
    styles = getSampleStyleSheet()
    body = ParagraphStyle('ReviewBody', fontName=font, fontSize=9, leading=13,
                          textColor=SLATE, spaceAfter=5, splitLongWords=True)
    title = ParagraphStyle('ReviewTitle', parent=body, fontSize=21, leading=26,
                           textColor=SLATE, spaceAfter=8)
    heading = ParagraphStyle('ReviewHeading', parent=body, fontSize=13, leading=18,
                             textColor=BLUE, spaceBefore=12, spaceAfter=7)
    small = ParagraphStyle('ReviewSmall', parent=body, fontSize=8, leading=11)
    mono = ParagraphStyle('ReviewEvidence', parent=small, leftIndent=8, rightIndent=8,
                          backColor=colors.HexColor('#F1F5F9'), borderPadding=6,
                          spaceBefore=4, spaceAfter=7, wordWrap='CJK')
    def para(value, style=body):
        return Paragraph(escape(redact(value)).replace('\n', '<br/>'), style)
    def section(name):
        story.append(Paragraph(escape(name), heading))
    def table(rows, widths=None):
        content = [[para(cell, small) for cell in row] for row in rows]
        item = Table(content, colWidths=widths, repeatRows=1, hAlign='LEFT')
        item.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#E2E8F0')),
                                  ('VALIGN',(0,0),(-1,-1),'TOP'),
                                  ('GRID',(0,0),(-1,-1),.4,colors.HexColor('#CBD5E1')),
                                  ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white, colors.HexColor('#F8FAFC')]),
                                  ('LEFTPADDING',(0,0),(-1,-1),6), ('RIGHTPADDING',(0,0),(-1,-1),6)]))
        story.append(item)
    issues = [item for key in ('dependency_issues', 'quality_issues', 'security_issues')
              for item in (result.get(key) or [])]
    severity = Counter(i.severity for i in issues)
    categories = Counter(i.category for i in issues)
    source = source or {}
    configuration = configuration or {}
    output = BytesIO()
    doc = SimpleDocTemplate(output, pagesize=A4, leftMargin=18*mm, rightMargin=18*mm,
                            topMargin=20*mm, bottomMargin=19*mm, title='AI Code Review Report')
    logo = Drawing(28, 28)
    logo.add(Rect(0, 0, 28, 28, rx=5, ry=5, fillColor=BLUE, strokeColor=BLUE))
    for coords in [(11, 20, 6, 14), (6, 14, 11, 8), (17, 20, 22, 14), (22, 14, 17, 8)]:
        logo.add(Line(*coords, strokeColor=colors.white, strokeWidth=1.7))
    brand = Table([[logo, [Paragraph('AI Code Reviewer', title), para('Multi-agent code review report', small)]]], colWidths=[35, 430])
    brand.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0)]))
    story = [brand]
    section('Review identification')
    metadata = []
    if result.get('review_id'): metadata.append(('Review ID', result['review_id']))
    if reviewed_at: metadata.append(('Review date', reviewed_at.isoformat(sep=' ', timespec='seconds') if isinstance(reviewed_at, datetime) else reviewed_at))
    if source.get('mode'): metadata.append(('Source', source['mode']))
    for key, label in [('base_path','Base'), ('head_path','Head')]:
        if source.get(key): metadata.append((label, source[key]))
    info = source.get('pull_request') or {}
    for key, label in [('owner','Owner'), ('repository','Repository'), ('number','Pull request'), ('title','Title'), ('state','State'), ('base_branch','Base branch'), ('head_branch','Head branch'), ('merge_base_sha','Merge base'), ('head_sha','Head commit')]:
        if info.get(key) is not None: metadata.append((label, info[key]))
    if execution_time is not None: metadata.append(('Execution time', f'{execution_time:.2f} s'))
    if metadata: table([('Field','Value')] + metadata, [45*mm, 125*mm])
    else: story.append(para('Review metadata was not available.'))
    if configuration:
        section('Execution configuration')
        table([('Option','Value')] + [(str(k).replace('_',' ').title(), v) for k,v in configuration.items()], [75*mm, 95*mm])
    section('Executive summary')
    story.append(para(f'{len(issues)} findings: {severity["high"]} high, {severity["medium"]} medium, {severity["low"]} low.'))
    if result.get('errors'): story.append(para('Analysis completed with errors; the findings may be incomplete.'))
    section('Review statistics')
    table([('Category','Findings'), ('Architecture',categories['architecture']), ('Technical debt',categories['quality']), ('Security',categories['security']), ('Changed files',len(result.get('changed_files') or [])), ('Verification cycles',result.get('iteration_count',0))], [100*mm,70*mm])
    if result.get('changed_files'):
        story.append(para('Changed files: ' + ', '.join(map(str, result['changed_files'])), small))
    section('Agent results')
    completed = result.get('completed_agents') or []
    errors = result.get('errors') or {}
    rows = [('Agent','Status','Findings')]
    for name, key, issue_key in [('Dependency Analyst','dependencies','dependency_issues'), ('Technical Debt Detector','technical_debt','quality_issues'), ('Security Reviewer','security','security_issues')]:
        status = 'Error' if key in errors else ('Completed' if key in completed else 'Not completed')
        rows.append((name,status,len(result.get(issue_key) or [])))
    report = result.get('final_report') or ''
    status = 'Error' if 'synthesis' in errors else ('Partial report' if errors and report else ('Report generated' if report else 'Unavailable'))
    rows.append(('Synthesizer',status,'Not applicable'))
    table(rows,[65*mm,65*mm,40*mm])
    if errors:
        story.append(para('Errors: ' + '; '.join(f'{k}: {v}' for k,v in errors.items()), small))
    section('Detailed findings')
    if not issues: story.append(para('No findings are available for this review.'))
    for index, issue in enumerate(issues,1):
        color = SEVERITY.get(issue.severity, '#64748B')
        story.append(Paragraph(f'<font color="{color}">{escape(issue.severity.upper())}</font>  |  {index}. {escape(redact(issue.title))}', heading))
        story.append(para(f'Rule: {issue.rule_id or "Not available"}  |  Category: {issue.category}  |  Agent: {issue.agent}  |  Confidence: {issue.confidence}'))
        story.append(para(f'File: {issue.file}  |  Line: {issue.line if issue.line is not None else "Not available"}', mono))
        story.append(para('Evidence: ' + issue.evidence, mono))
        story.append(para('Recommendation: ' + issue.recommendation, body))
    if architecture:
        section('Architecture comparison')
        if architecture.get('new_dependencies') is not None:
            story.append(para(f'New dependencies: {architecture["new_dependencies"]}. Red arrows indicate new dependencies.'))
        for key, label in [('before','Before'),('after','After')]:
            if architecture.get(key):
                story.append(para(label, body))
                try:
                    import graphviz
                    png = graphviz.Source(redact(architecture[key])).pipe(format='png')
                    image = Image(BytesIO(png)); image._restrictSize(165*mm, 95*mm)
                    story.append(image)
                except Exception:
                    story.append(para('Graph image could not be rendered in this environment.', small))
    section('Agentic verification')
    if result.get('routing_status') is not None: story.append(para('Routing status: ' + str(result['routing_status'])))
    story.append(para(f'Cycles: {result.get("iteration_count", 0)} | Remaining requests: {len(result.get("verification_requests") or [])}'))
    for request in result.get('verification_requests') or []:
        story.append(para('Pending request: ' + str(request), small))
    for index, record in enumerate(result.get('verification_history') or [],1):
        story.append(para(f'Verification {index}', heading))
        for key in ('rule_id','agent','file','line','confidence_before','confidence_after','outcome','detail'):
            if record.get(key) is not None: story.append(para(f'{key.replace("_", " ").title()}: {record[key]}', small))
    if report:
        prefix, mode, synthesis, suffix = split_report_synthesis(report)
        marker = '## 5. Review Assessment'
        if marker in prefix:
            section('Review assessment')
            assessment = prefix.split(marker, 1)[1]
            story.extend(markdown_flowables(redact(assessment), body, heading, 'ReviewMono', doc.width))
        if mode:
            section('AI-Generated Synthesis')
            story.append(para('Mode: ' + mode, small))
            if mode == 'HYBRID':
                story.append(para('AI-generated synthesis requires human verification.', small))
            story.extend(markdown_flowables(redact(synthesis), body, heading, 'ReviewMono', doc.width))
        elif marker not in prefix:
            section('Report')
            story.extend(markdown_flowables(redact(report), body, heading, 'ReviewMono', doc.width))
    section('Human review')
    if 'review_required' in result:
        story.append(para('Human review required: ' + ('Yes' if result['review_required'] else 'No')))
    else: story.append(para('Human review requirement was not available.'))
    def footer(canvas, document):
        canvas.saveState(); canvas.setStrokeColor(colors.HexColor('#CBD5E1'))
        canvas.line(18*mm, 15*mm, A4[0]-18*mm, 15*mm)
        canvas.setFont(font, 8); canvas.setFillColor(colors.HexColor('#64748B'))
        canvas.drawString(18*mm, 10*mm, 'AI Code Reviewer | Review report')
        canvas.drawRightString(A4[0]-18*mm, 10*mm, f'Page {document.page}')
        canvas.restoreState()
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return output.getvalue()
