from src.tools.security_comparison import (
    normalize_rule,
    analyze_file_security,
    compare_file_security,
    compare_security_issues
)


def test_normalize_security_rules():

    assert normalize_rule("B307") == "SEC001"

    assert normalize_rule(
        "semgrep-unsafe-eval"
    ) == "SEC001"


def test_security_deduplication():

    issues = analyze_file_security(
        "examples/after/security.py"
    )

    assert len(issues) == 1
    assert issues[0]["rule_id"] == "SEC001"
    assert issues[0]["severity"] == "high"

    assert set(issues[0]["sources"]) == {
        "AST", "Bandit", "Semgrep"
    }


def test_new_security_regression():

    result = compare_file_security(
        "examples/before/security.py",
        "examples/after/security.py"
    )

    assert result["before_issues"] == []

    assert len(result["new_issues"]) == 1

    assert result["new_issues"][0]["rule_id"] == (
        "SEC001"
    )


def test_no_new_security_regression():

    result = compare_file_security(
        "examples/after/security.py",
        "examples/after/security.py"
    )

    assert result["new_issues"] == []


def test_security_line_changed():

    before = [{
        "rule_id": "SEC001",
        "line": 6
    }]

    after = [{
        "rule_id": "SEC001",
        "line": 10
    }]

    assert compare_security_issues(
        before, after
    ) == []