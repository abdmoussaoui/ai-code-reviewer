from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import HRFlowable, Paragraph, Table

from src.tools.pdf_markdown import markdown_flowables
from src.tools.pdf_report_tools import _font, generate_pdf_report
from src.tools.report_presentation import split_report_synthesis
from src.tools.report_tools import literal_block


FIXTURE = '''## Résumé — “risque” →

**Important** and *probable* with `inline_code` and [documentation](https://example.org).

| Severity | Finding |
| --- | --- |
| High | Risque élevé |
| Low | Vérifié |

- First recommendation
- Second recommendation

1. First step
2. Second step

> Review needed.

---

```python
print("é →")
```
'''


def flowables(markdown):
    font = _font()
    body = ParagraphStyle('testbody', fontName=font, fontSize=9, leading=13)
    heading = ParagraphStyle('testheading', parent=body, fontSize=13)
    return markdown_flowables(markdown, body, heading, 'ReviewMono', 450)


def test_markdown_elements_are_native_flowables():
    items = flowables(FIXTURE)
    assert any(isinstance(item, Table) for item in items)
    assert any(isinstance(item, HRFlowable) for item in items)
    paragraphs = [item for item in items if isinstance(item, Paragraph)]
    assert any('<b>Important</b>' in item.text and '<i>probable</i>' in item.text for item in paragraphs)
    assert any('ReviewMono' in item.text and 'inline_code' in item.text for item in paragraphs)
    assert any('https://example.org' in item.text for item in paragraphs)
    assert any('First recommendation' in item.text for item in paragraphs)
    assert any('1.' in item.text and 'First step' in item.text for item in paragraphs)
    assert any('print(' in item.text for item in paragraphs)
    table = next(item for item in items if isinstance(item, Table))
    assert table.repeatRows == 1
    assert '#DC2626' in table._cellvalues[1][0].text


def test_untrusted_markup_is_not_interpreted():
    items = flowables('<script>alert(1)</script> [bad](javascript:alert(1)) ![image](https://example.org/x.png)')
    text = ''.join(item.text for item in items if isinstance(item, Paragraph))
    assert '<script>' not in text and '&lt;script&gt;' in text
    assert '<link' not in text and '<img' not in text


def test_unwrap_only_outer_synthesis_fence_and_preserve_nested_code():
    report = 'before\n## 6. AI-Generated Synthesis\n\nMode: HYBRID\n\n' + literal_block(FIXTURE) + '\n\n## 7. Verification Status\nDone'
    prefix, mode, synthesis, suffix = split_report_synthesis(report)
    assert prefix == 'before\n' and mode == 'HYBRID'
    assert synthesis == FIXTURE.strip('\n')
    assert '```python' in synthesis and '## 7.' in suffix


def test_local_fallback_and_empty_synthesis():
    for mode in ('LOCAL_ONLY', 'FALLBACK'):
        _, actual, content, suffix = split_report_synthesis('## 6. AI-Generated Synthesis\n\nMode: ' + mode + '\n\nUnavailable.\n\n## 7. Verification Status\nOK')
        assert actual == mode and content == 'Unavailable.' and '## 7.' in suffix
    assert split_report_synthesis('plain report') == ('plain report', None, '', '')
    assert flowables('') == []
    assert flowables('**malformed [link\n\n| unclosed')


def test_large_table_and_long_paragraph_produce_pdf():
    table = '| Name | Severity |\n| --- | --- |\n' + ''.join(f'| item {i} | High |\n' for i in range(120))
    report = '## 5. Review Assessment\n\nOK\n\n## 6. AI-Generated Synthesis\n\nMode: HYBRID\n\n' + literal_block(FIXTURE + '\n' + ('Long paragraph. ' * 300) + '\n\n' + table)
    pdf = generate_pdf_report({'final_report': report})
    assert pdf.startswith(b'%PDF-') and b'%%EOF' in pdf[-32:]
    assert pdf.count(b'/Type /Page\n') > 1


def test_streamlit_markdown_does_not_load_remote_images():
    from src.tools.report_presentation import safe_display_markdown
    text = '![remote](https://example.org/a.png)\n\n`![literal](x)`\n\n```python\n![literal](x)\n```'
    result = safe_display_markdown(text)
    assert result.startswith(r'\![remote]')
    assert '`![literal](x)`' in result and '```python\n![literal](x)' in result


def test_pdf_extracted_synthesis_content():
    from io import BytesIO
    import pytest
    pypdf = pytest.importorskip('pypdf')
    report = '## 6. AI-Generated Synthesis\n\nMode: HYBRID\n\n' + literal_block(FIXTURE)
    reader = pypdf.PdfReader(BytesIO(generate_pdf_report({'final_report': report})))
    text = '\n'.join(page.extract_text() for page in reader.pages)
    for expected in ('Résumé', 'Important', 'probable', 'inline_code', 'Risque élevé', 'First step', 'print('):
        assert expected in text
    assert '**Important**' not in text
    assert '| --- |' not in text
