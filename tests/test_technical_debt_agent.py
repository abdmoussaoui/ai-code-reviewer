from src.agents.technical_debt import technical_debt_agent
from src.tools.review_tools import prepare_review


def test_technical_debt_agent_regressions():

    state = prepare_review(
        "examples/before",
        "examples/after"
    )

    result = technical_debt_agent(state)

    assert "errors" not in result

    issues = result["quality_issues"]

    assert len(issues) == 3

    rule_ids = {issue.rule_id for issue in issues}

    assert rule_ids == {
        "QUAL001",
        "QUAL002",
        "F401"
    }


def test_technical_debt_agent_complexity():

    state = prepare_review(
        "examples/before",
        "examples/after"
    )

    result = technical_debt_agent(state)

    issue = next(
        issue for issue in result["quality_issues"]
        if issue.rule_id == "QUAL001"
    )

    assert issue.file == "orders.py"
    assert issue.line == 4
    assert issue.severity == "medium"
    assert "2 -> 5" in issue.evidence


def test_technical_debt_agent_no_regression():

    state = prepare_review(
        "examples/after",
        "examples/after"
    )

    result = technical_debt_agent(state)

    assert "errors" not in result
    assert result["quality_issues"] == []


def test_technical_debt_agent_duplication(tmp_path):

    before = tmp_path / "before"
    after = tmp_path / "after"

    before.mkdir()
    after.mkdir()

    (before / "prices.py").write_text(
        "def calculate(x):\n"
        "    return x * 2\n",
        encoding="utf-8"
    )

    (after / "prices.py").write_text(
        "def calculate(x):\n"
        "    return x * 2\n"
        "\n"
        "def calculate_total(x):\n"
        "    return x * 2\n",
        encoding="utf-8"
    )

    state = prepare_review(str(before), str(after))
    result = technical_debt_agent(state)

    assert "errors" not in result

    assert len(result["quality_issues"]) == 1
    assert result["quality_issues"][0].rule_id == "QUAL004"