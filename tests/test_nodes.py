import pytest

from unittest.mock import patch

from src.models import CodeIssue

from src.orchestration.nodes import (
    dependencies_node,
    technical_debt_node,
    security_node,
    synthesis_node
)


def make_state():

    return {
        "dependency_issues": [],
        "quality_issues": [],
        "security_issues": [],
        "completed_agents": [],
        "errors": {},
        "use_llm": False
    }


@pytest.mark.parametrize(
    "node, function_name, agent_name, result_key, category",
    [
        (
            dependencies_node,
            "dependency_agent",
            "dependencies",
            "dependency_issues",
            "architecture"
        ),
        (
            technical_debt_node,
            "technical_debt_agent",
            "technical_debt",
            "quality_issues",
            "quality"
        ),
        (
            security_node,
            "security_agent",
            "security",
            "security_issues",
            "security"
        )
    ]
)
def test_analysis_node(
    node,
    function_name,
    agent_name,
    result_key,
    category
):

    issue = CodeIssue(
        agent=agent_name,
        category=category,
        severity="high",
        file="example.py",
        line=1,
        title="Test finding",
        evidence="Test evidence",
        recommendation="Review the finding.",
        rule_id="TEST001",
        confidence="probable"
    )

    state = make_state()

    with patch(
        f"src.orchestration.nodes.{function_name}",
        return_value={
            result_key: [issue],
            "errors": {}
        }
    ) as mock_agent:

        result = node(state)

        assert result[result_key] == [issue]

        assert result["completed_agents"] == [
            agent_name
        ]

        assert result["errors"] == {}

        mock_agent.assert_called_once()


def test_node_preserves_original_state():

    state = make_state()

    state["changed_files"] = ["example.py"]

    def fake_agent(local_state):

        local_state["changed_files"].append(
            "another.py"
        )

        return {
            "dependency_issues": [],
            "errors": {}
        }

    with patch(
        "src.orchestration.nodes.dependency_agent",
        side_effect=fake_agent
    ):

        result = dependencies_node(state)

        assert state["changed_files"] == [
            "example.py"
        ]

        assert state["completed_agents"] == []

        assert result["completed_agents"] == [
            "dependencies"
        ]


def test_node_handles_exception():

    with patch(
        "src.orchestration.nodes.security_agent",
        side_effect=TimeoutError("Tool timeout")
    ):

        result = security_node(make_state())

        assert result["security_issues"] == []

        assert result["completed_agents"] == [
            "security"
        ]

        assert "TimeoutError" in (
            result["errors"]["security"]
        )


def test_node_handles_missing_result():

    with patch(
        "src.orchestration.nodes.security_agent",
        return_value={}
    ):

        result = security_node(make_state())

        assert result["security_issues"] == []

        assert "security" in result["errors"]


def test_node_preserves_agent_error():

    with patch(
        "src.orchestration.nodes.security_agent",
        return_value={
            "security_issues": [],
            "errors": {
                "security": "Semgrep timeout"
            }
        }
    ):

        result = security_node(make_state())

        assert result["errors"] == {
            "security": "Semgrep timeout"
        }


def test_synthesis_node_missing_agents():

    state = make_state()

    state["completed_agents"] = [
        "dependencies",
        "technical_debt"
    ]

    state["use_llm"] = True

    with patch(
        "src.tools.report_tools.generate_llm_response"
    ) as mock_llm:

        result = synthesis_node(state)

        assert result["review_required"] is True

        assert "security" in result["errors"]

        assert "analysis is incomplete" in (
            result["final_report"]
        )

        assert "Mode: FALLBACK" in (
            result["final_report"]
        )

        assert state["errors"] == {}

        mock_llm.assert_not_called()


def test_synthesis_node_complete_analysis():

    state = make_state()

    state["completed_agents"] = [
        "dependencies",
        "technical_debt",
        "security"
    ]

    result = synthesis_node(state)

    assert result["review_required"] is False

    assert result["verification_requests"] == []

    assert result["errors"] == {}

    assert "| Total issues | 0 |" in (
        result["final_report"]
    )

    assert "Mode: LOCAL_ONLY" in (
        result["final_report"]
    )