from src.agents.security import security_agent
from src.tools.review_tools import prepare_review


def test_security_agent_regression():

    state = prepare_review(
        "examples/before",
        "examples/after"
    )

    result = security_agent(state)

    assert "errors" not in result

    issues = result["security_issues"]

    assert len(issues) == 1
    assert issues[0].rule_id == "SEC001"
    assert issues[0].file == "security.py"
    assert issues[0].line == 6
    assert issues[0].severity == "high"
    assert issues[0].confidence == "probable"


def test_security_agent_sources():

    state = prepare_review(
        "examples/before",
        "examples/after"
    )

    result = security_agent(state)

    issue = result["security_issues"][0]

    assert "AST" in issue.evidence
    assert "Bandit" in issue.evidence
    assert "Semgrep" in issue.evidence


def test_security_agent_no_regression():

    state = prepare_review(
        "examples/after",
        "examples/after"
    )

    result = security_agent(state)

    assert "errors" not in result
    assert result["security_issues"] == []


def test_security_agent_hardcoded_secret(tmp_path):

    before = tmp_path / "before"
    after = tmp_path / "after"

    before.mkdir()
    after.mkdir()

    (before / "config.py").write_text(
        'import os\n'
        'password = os.getenv("DB_PASSWORD")\n',
        encoding="utf-8"
    )

    (after / "config.py").write_text(
        'password = "fake_password_123"\n',
        encoding="utf-8"
    )

    state = prepare_review(str(before), str(after))

    result = security_agent(state)

    assert "errors" not in result

    issues = result["security_issues"]

    assert len(issues) == 1
    assert issues[0].rule_id == "SEC005"
    assert issues[0].severity == "high"

    assert "fake_password_123" not in str(result)