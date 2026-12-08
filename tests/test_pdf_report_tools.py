import re

from src.models import CodeIssue
from src.tools.pdf_report_tools import generate_pdf_report, redact


def issue(index=1, **overrides):
    values = dict(agent='security', category='security', severity='high',
                  file=f'src/file{index}.py', line=12, title='Unsafe call',
                  evidence='Detected unsafe call', recommendation='Validate input',
                  rule_id=f'SEC-{index}', confidence='confirmed')
    values.update(overrides)
    return CodeIssue(**values)


def test_pdf_empty_and_optional_metadata():
    pdf = generate_pdf_report({})
    assert pdf.startswith(b'%PDF-')
    assert b'%%EOF' in pdf[-32:]
    assert re.search(rb'/Type\s*/Page\b', pdf)


def test_pdf_multiple_findings_unicode_and_long_text():
    findings = [issue(1, file='src/' + 'deep/' * 80 + 'fichier_é.py',
                      evidence='évidence 安全 ' + 'long_path/' * 180),
                issue(2, severity='low', title='Révision')]
    pdf = generate_pdf_report({'security_issues': findings, 'completed_agents': ['security'],
                               'review_required': True},
                              source={'mode': 'Local folders'},
                              configuration={'execution_mode': 'feedback'}, execution_time=1.2)
    assert pdf.startswith(b'%PDF-') and b'%%EOF' in pdf[-32:]
    assert len(re.findall(rb'/Type\s*/Page\b', pdf)) >= 2


def test_pdf_large_findings_paginate():
    pdf = generate_pdf_report({'security_issues': [issue(i) for i in range(30)]})
    assert len(re.findall(rb'/Type\s*/Page\b', pdf)) > 1


def test_redacts_credentials():
    value = redact('password="secret123" api_key: "abc123" Bearer abc.def.ghi ghp_abcdefghijkl')
    assert 'secret123' not in value and 'abc123' not in value
    assert 'abc.def.ghi' not in value and 'ghp_abcdefghijkl' not in value
