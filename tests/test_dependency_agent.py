from src.agents.dependencies import dependency_agent
from src.tools.review_tools import prepare_review
from src.tools.architecture_tools import load_architecture_rules


def test_dependency_agent_cycle():
    state = prepare_review(
        "examples/before",
        "examples/after"
    )

    result = dependency_agent(state)
    issues = result["dependency_issues"]

    assert "errors" not in result
    assert len(issues) == 1
    assert issues[0].rule_id == "DEP001"
    assert issues[0].file == "prices.py"
    assert issues[0].severity == "high"
    assert issues[0].line == 1


def test_dependency_agent_architecture():
    state = prepare_review(
        "examples/before",
        "examples/after"
    )

    state["architecture_rules"] = load_architecture_rules(
        "rules/architecture.json"
    )

    result = dependency_agent(state)
    issues = result["dependency_issues"]

    assert "errors" not in result
    assert len(issues) == 2

    rule_ids = {issue.rule_id for issue in issues}

    assert rule_ids == {"DEP001", "ARCH001"}


def test_dependency_agent_no_regression():
    state = prepare_review(
        "examples/after",
        "examples/after"
    )

    result = dependency_agent(state)

    assert "errors" not in result
    assert result["dependency_issues"] == []
    
def test_dependency_agent_nested_project(tmp_path):
    before = tmp_path / "before"
    after = tmp_path / "after"

    for root in (before, after):
        services = root / "services"
        services.mkdir(parents=True)

        (services / "orders.py").write_text(
            "from .prices import calculate_price\n",
            encoding="utf-8"
        )

        (services / "prices.py").write_text(
            "def calculate_price(amount):\n"
            "    return amount * 1.2\n",
            encoding="utf-8"
        )

    (after / "services" / "prices.py").write_text(
        "from .orders import create_order\n"
        "\n"
        "def calculate_price(amount):\n"
        "    return amount * 1.2\n",
        encoding="utf-8"
    )

    state = prepare_review(str(before), str(after))
    result = dependency_agent(state)

    assert "errors" not in result

    issues = result["dependency_issues"]

    assert len(issues) == 1
    assert issues[0].rule_id == "DEP001"
    assert issues[0].file == "services/prices.py"
    assert issues[0].line == 1