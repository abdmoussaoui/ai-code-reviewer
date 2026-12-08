from threading import Barrier

import json
import pytest

from pathlib import Path
from unittest.mock import patch

from src.models import CodeIssue

from src.orchestration import nodes

from src.orchestration.workflow import (
    build_sequential_workflow,
    run_review
)




from src.orchestration.workflow import (
    build_sequential_workflow,
    build_parallel_workflow,
    build_conditional_workflow,
    run_review
)
PROJECT_ROOT = Path(__file__).resolve().parents[1]


def make_state():

    return {
        "dependency_issues": [],
        "quality_issues": [],
        "security_issues": [],
        "completed_agents": [],
        "errors": {},
        "use_llm": False,
        "iteration_count": 0
    }


def make_issue():

    return CodeIssue(
        agent="security",
        category="security",
        severity="high",
        file="security.py",
        line=6,
        title="Potentially unsafe eval usage",
        evidence="AST detected SEC001",
        recommendation="Use safer parsing.",
        rule_id="SEC001",
        confidence="probable"
    )


@pytest.fixture
def mock_agents(monkeypatch):

    calls = []

    def fake_dependencies(state):

        calls.append("dependencies")

        return {
            "dependency_issues": [],
            "errors": {}
        }

    def fake_quality(state):

        calls.append("technical_debt")

        return {
            "quality_issues": [],
            "errors": {}
        }

    def fake_security(state):

        calls.append("security")

        return {
            "security_issues": [make_issue()],
            "errors": {}
        }

    original_synthesis = nodes.synthesis_agent

    def tracked_synthesis(state):

        calls.append("synthesis")

        return original_synthesis(state)

    monkeypatch.setattr(
        nodes,
        "dependency_agent",
        fake_dependencies
    )

    monkeypatch.setattr(
        nodes,
        "technical_debt_agent",
        fake_quality
    )

    monkeypatch.setattr(
        nodes,
        "security_agent",
        fake_security
    )

    monkeypatch.setattr(
        nodes,
        "synthesis_agent",
        tracked_synthesis
    )

    return calls


def test_sequential_execution_order(mock_agents):

    graph = build_sequential_workflow()

    graph.invoke(make_state())

    assert mock_agents == [
        "dependencies",
        "technical_debt",
        "security",
        "synthesis"
    ]


def test_workflow_final_state(mock_agents):

    graph = build_sequential_workflow()

    result = graph.invoke(make_state())

    assert result["completed_agents"] == [
        "dependencies",
        "security",
        "technical_debt"
    ]

    assert result["errors"] == {}

    assert len(result["security_issues"]) == 1

    assert result["review_required"] is True

    assert "SEC001" in result["final_report"]

    assert "Mode: LOCAL_ONLY" in (
        result["final_report"]
    )

    requests = result["verification_requests"]

    assert len(requests) == 1

    assert requests[0]["rule_id"] == "SEC001"

    assert result["iteration_count"] == 0


def test_workflow_error_propagation(
    mock_agents,
    monkeypatch
):

    def failing_dependencies(state):

        raise SyntaxError("Simulated failure")

    def failing_security(state):

        raise TimeoutError("Simulated failure")

    monkeypatch.setattr(
        nodes,
        "dependency_agent",
        failing_dependencies
    )

    monkeypatch.setattr(
        nodes,
        "security_agent",
        failing_security
    )

    state = make_state()

    state["use_llm"] = True

    with patch(
        "src.tools.report_tools.generate_llm_response"
    ) as mock_llm:

        graph = build_sequential_workflow()

        result = graph.invoke(state)

        assert "dependencies" in result["errors"]

        assert "security" in result["errors"]

        assert len(result["completed_agents"]) == 3

        assert result["review_required"] is True

        assert "analysis is incomplete" in (
            result["final_report"]
        )

        assert "Mode: FALLBACK" in (
            result["final_report"]
        )

        assert "synthesis" in mock_agents

        mock_llm.assert_not_called()


def test_run_review_loads_architecture_rules(
    mock_agents
):

    expected_rules = json.loads(
        (
            PROJECT_ROOT
            / "rules"
            / "architecture.json"
        ).read_text(encoding="utf-8")
    )

    with patch(
        "src.orchestration.workflow.prepare_review",
        return_value=make_state()
    ) as mock_prepare:

        result = run_review(
            "examples/before",
            "examples/after"
        )

        assert result["architecture_rules"] == (
            expected_rules
        )

        assert result["use_llm"] is False

        mock_prepare.assert_called_once_with(
            "examples/before",
            "examples/after"
        )


def test_run_review_cloud_authorization(
    mock_agents
):

    summary = """
## Executive Summary
A potential security concern was reported.

## Main Risks
Potentially unsafe evaluation.

## Recommended Actions
Use a suitable parser.

## Limitations
Exploitability has not been established.
""".strip()

    with patch(
        "src.orchestration.workflow.prepare_review",
        return_value=make_state()
    ):

        with patch(
            "src.tools.report_tools.generate_llm_response",
            return_value=summary
        ) as mock_llm:

            result = run_review(
                "examples/before",
                "examples/after",
                use_llm=True
            )

            assert result["use_llm"] is True

            assert "Mode: HYBRID" in (
                result["final_report"]
            )

            mock_llm.assert_called_once()



def test_parallel_final_state(mock_agents):

    graph = build_parallel_workflow()

    result = graph.invoke(make_state())

    assert result["completed_agents"] == [
        "dependencies",
        "security",
        "technical_debt"
    ]

    assert result["errors"] == {}

    assert len(result["security_issues"]) == 1

    assert result["review_required"] is True

    assert len(
        result["verification_requests"]
    ) == 1

    assert result["verification_requests"][0][
        "rule_id"
    ] == "SEC001"

    assert mock_agents[-1] == "synthesis"

    assert mock_agents.count("synthesis") == 1


def test_parallel_concurrent_execution(
    mock_agents,
    monkeypatch
):

    barrier = Barrier(3, timeout=10)

    def concurrent_dependencies(state):

        barrier.wait()

        return {
            "dependency_issues": [],
            "errors": {}
        }

    def concurrent_quality(state):

        barrier.wait()

        return {
            "quality_issues": [],
            "errors": {}
        }

    def concurrent_security(state):

        barrier.wait()

        return {
            "security_issues": [make_issue()],
            "errors": {}
        }

    monkeypatch.setattr(
        nodes,
        "dependency_agent",
        concurrent_dependencies
    )

    monkeypatch.setattr(
        nodes,
        "technical_debt_agent",
        concurrent_quality
    )

    monkeypatch.setattr(
        nodes,
        "security_agent",
        concurrent_security
    )

    graph = build_parallel_workflow()

    result = graph.invoke(
        make_state(),
        config={"max_concurrency": 3}
    )

    assert result["errors"] == {}

    assert len(result["completed_agents"]) == 3

    assert len(result["security_issues"]) == 1

    assert mock_agents.count("synthesis") == 1


def test_sequential_parallel_equivalence(
    mock_agents
):

    sequential = build_sequential_workflow()

    parallel = build_parallel_workflow()

    sequential_result = sequential.invoke(
        make_state()
    )

    parallel_result = parallel.invoke(
        make_state()
    )

    keys = [
        "dependency_issues",
        "quality_issues",
        "security_issues",
        "completed_agents",
        "errors",
        "review_required",
        "verification_requests",
        "final_report",
        "iteration_count"
    ]

    for key in keys:

        assert sequential_result[key] == (
            parallel_result[key]
        )


def test_parallel_error_merging(
    mock_agents,
    monkeypatch
):

    def failing_dependencies(state):

        raise SyntaxError("Simulated error")

    def failing_security(state):

        raise TimeoutError("Simulated error")

    monkeypatch.setattr(
        nodes,
        "dependency_agent",
        failing_dependencies
    )

    monkeypatch.setattr(
        nodes,
        "security_agent",
        failing_security
    )

    graph = build_parallel_workflow()

    result = graph.invoke(make_state())

    assert set(result["errors"]) == {
        "dependencies",
        "security"
    }

    assert len(result["completed_agents"]) == 3

    assert result["review_required"] is True

    assert "analysis is incomplete" in (
        result["final_report"]
    )

    assert mock_agents.count("synthesis") == 1


def test_run_review_parallel_mode(mock_agents):

    with patch(
        "src.orchestration.workflow.prepare_review",
        return_value=make_state()
    ):

        with patch(
            "src.orchestration.workflow."
            "build_parallel_workflow",
            wraps=build_parallel_workflow
        ) as mock_builder:

            result = run_review(
                "examples/before",
                "examples/after",
                execution_mode="parallel"
            )

            mock_builder.assert_called_once()

            assert len(
                result["completed_agents"]
            ) == 3

            assert result["errors"] == {}

            assert result["review_required"] is True


def test_conditional_verification_pending(
    mock_agents
):

    with patch(
        "src.orchestration.workflow.prepare_review",
        return_value=make_state()
    ):

        result = run_review(
            "examples/before",
            "examples/after",
            execution_mode="conditional"
        )

    assert result["routing_status"] == (
        "verification_pending"
    )

    assert len(
        result["verification_requests"]
    ) == 1

    assert result["iteration_count"] == 0

    assert result["review_required"] is True

    assert result["errors"] == {}

    assert "## 8. Workflow Decision" in (
        result["final_report"]
    )

    assert "Verification has not yet been executed" in (
        result["final_report"]
    )

    assert mock_agents.count("synthesis") == 1


def test_conditional_no_verification(
    mock_agents,
    monkeypatch
):

    def confirmed_security(state):

        issue = make_issue().model_copy(
            update={
                "confidence": "confirmed"
            }
        )

        return {
            "security_issues": [issue],
            "errors": {}
        }

    monkeypatch.setattr(
        nodes,
        "security_agent",
        confirmed_security
    )

    graph = build_conditional_workflow()

    result = graph.invoke(make_state())

    assert result["routing_status"] == (
        "no_verification_needed"
    )

    assert result["verification_requests"] == []

    # Human review remains necessary

    assert result["review_required"] is True

    assert result["iteration_count"] == 0

    assert mock_agents.count("synthesis") == 1


def test_conditional_iteration_limit(
    mock_agents
):

    state = make_state()

    state["iteration_count"] = 2

    graph = build_conditional_workflow()

    result = graph.invoke(state)

    assert result["routing_status"] == (
        "iteration_limit_reached"
    )

    assert result["iteration_count"] == 2

    # Unresolved findings are preserved

    assert len(
        result["verification_requests"]
    ) == 1

    assert result["review_required"] is True

    assert mock_agents.count("synthesis") == 1


def test_conditional_analysis_error(
    mock_agents,
    monkeypatch
):

    def failing_dependencies(state):

        raise SyntaxError(
            "Simulated analysis failure"
        )

    monkeypatch.setattr(
        nodes,
        "dependency_agent",
        failing_dependencies
    )

    state = make_state()

    state["use_llm"] = True

    with patch(
        "src.tools.report_tools.generate_llm_response"
    ) as mock_llm:

        graph = build_conditional_workflow()

        result = graph.invoke(state)

        assert result["routing_status"] == (
            "analysis_incomplete"
        )

        assert "dependencies" in result["errors"]

        assert result["review_required"] is True

        assert len(
            result["verification_requests"]
        ) == 1

        assert "Mode: FALLBACK" in (
            result["final_report"]
        )

        assert mock_agents.count("synthesis") == 1

        mock_llm.assert_not_called()