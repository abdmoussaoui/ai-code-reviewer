from src.models import CodeIssue


def test_valid_issue():
    issue = CodeIssue(
        agent="dependencies",
        category="architecture",
        severity="high",
        file="orders.py",
        line=1,
        title="Circular dependency",
        evidence="orders -> prices -> orders",
        recommendation="Remove circular import",
        rule_id="ARCH-001",
        confidence="confirmed"
    )

    assert issue.severity == "high"
    assert issue.category == "architecture"