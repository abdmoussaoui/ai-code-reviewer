from src.tools.security_rules import (
    load_security_rules,
    evaluate_security_issues
)

from src.tools.security_comparison import (
    compare_file_security
)


def test_load_security_rules():

    rules = load_security_rules(
        "rules/security_policy.json"
    )

    assert len(rules) == 5
    assert rules["SEC001"]["severity"] == "high"


def test_evaluate_security_regression():

    rules = load_security_rules(
        "rules/security_policy.json"
    )

    result = compare_file_security(
        "examples/before/security.py",
        "examples/after/security.py"
    )

    issues = evaluate_security_issues(
        result["new_issues"],
        rules
    )

    assert len(issues) == 1
    assert issues[0]["rule_id"] == "SEC001"
    assert issues[0]["severity"] == "high"
    assert issues[0]["confidence"] == "probable"

    assert issues[0]["title"] == (
        "Potentially unsafe eval usage"
    )


def test_unknown_security_rule():

    issue = {
        "rule_id": "B602",
        "severity": "medium",
        "message": "Shell execution",
        "recommendation": "Avoid unsafe shell usage.",
        "line": 5,
        "sources": ["Bandit"]
    }

    result = evaluate_security_issues(
        [issue], {}
    )

    assert len(result) == 1
    assert result[0]["rule_id"] == "B602"
    assert result[0]["severity"] == "medium"
    assert result[0]["confidence"] == "to_verify"


def test_empty_security_issues():

    rules = load_security_rules(
        "rules/security_policy.json"
    )

    assert evaluate_security_issues(
        [], rules
    ) == []