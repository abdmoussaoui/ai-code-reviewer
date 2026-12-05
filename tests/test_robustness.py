import pytest

from unittest.mock import Mock, patch

from src.models import CodeIssue

from src.orchestration import nodes, workflow

from src.orchestration.nodes import (
    synthesis_node,
    verification_node
)

from src.orchestration.workflow import (
    build_feedback_workflow,
    run_review,
    ReviewPreparationError
)

from src.tools.verification_tools import (
    build_verification_requests
)


def make_issue(line=2):

    return CodeIssue(
        agent="security",
        category="security",
        severity="high",
        file="security.py",
        line=line,
        title="Potentially unsafe eval usage",
        evidence="AST detected SEC001",
        recommendation="Use suitable parsing.",
        rule_id="SEC001",
        confidence="probable"
    )


def make_state(tmp_path, issues=None):

    if issues is None:

        issues = [make_issue()]

    return {
        "head_path": str(tmp_path),
        "dependency_issues": [],
        "quality_issues": [],
        "security_issues": issues,
        "completed_agents": [
            "dependencies",
            "security",
            "technical_debt"
        ],
        "errors": {},
        "iteration_count": 0,
        "verification_history": [],
        "verification_requests":
            build_verification_requests(issues),
        "use_llm": True
    }


def install_fake_agents(monkeypatch):

    def fake_dependencies(state):

        return {
            "dependency_issues": [],
            "errors": {}
        }

    def fake_quality(state):

        return {
            "quality_issues": [],
            "errors": {}
        }

    def fake_security(state):

        return {
            "security_issues": [make_issue()],
            "errors": {}
        }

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


def test_synthesis_unexpected_exception(tmp_path):

    state = make_state(tmp_path)

    with patch(
        "src.orchestration.nodes.synthesis_agent",
        side_effect=RuntimeError("PRIVATE_TEST_DATA")
    ):

        result = synthesis_node(state)

    assert result["review_required"] is True

    assert "synthesis" in result["errors"]

    assert "RuntimeError" in (
        result["errors"]["synthesis"]
    )

    assert "PRIVATE_TEST_DATA" not in str(result)

    assert "Mode: FALLBACK" in (
        result["final_report"]
    )

    assert "SEC001" in result["final_report"]

    assert len(
        result["verification_requests"]
    ) == 1

    assert state["errors"] == {}


def test_synthesis_invalid_output(tmp_path):

    state = make_state(tmp_path)

    with patch(
        "src.orchestration.nodes.synthesis_agent",
        return_value={
            "final_report": None,
            "review_required": "yes"
        }
    ):

        result = synthesis_node(state)

    assert "synthesis" in result["errors"]

    assert result["review_required"] is True

    assert "Mode: FALLBACK" in (
        result["final_report"]
    )


def test_minimal_emergency_report(tmp_path):

    state = make_state(tmp_path)

    with patch(
        "src.orchestration.nodes.synthesis_agent",
        side_effect=RuntimeError("Synthesis failure")
    ):

        with patch(
            "src.tools.recovery_tools."
            "build_deterministic_report",
            side_effect=RuntimeError("Report failure")
        ):

            result = synthesis_node(state)

    assert result["review_required"] is True

    assert "Mode: FALLBACK" in (
        result["final_report"]
    )

    assert "Detailed report generation failed" in (
        result["final_report"]
    )

    assert "Available findings: 1" in (
        result["final_report"]
    )

    assert len(
        result["verification_requests"]
    ) == 1

    assert len(state["security_issues"]) == 1


def test_verification_unexpected_exception(tmp_path):

    state = make_state(tmp_path)

    with patch(
        "src.orchestration.nodes.verify_eval_context",
        side_effect=RuntimeError("PRIVATE_TEST_DATA")
    ):

        result = verification_node(state)

    assert result["iteration_count"] == 1

    assert "verification" in result["errors"]

    assert result["security_issues"][0].confidence == (
        "probable"
    )

    assert result["verification_history"][0][
        "outcome"
    ] == "error"

    assert "PRIVATE_TEST_DATA" not in str(result)


def test_partial_verification_failure(tmp_path):

    state = make_state(
        tmp_path,
        issues=[
            make_issue(line=2),
            make_issue(line=4)
        ]
    )

    with patch(
        "src.orchestration.nodes.verify_eval_context",
        side_effect=[
            (
                "confirmed",
                "Additional static evidence."
            ),
            RuntimeError("Verification failure")
        ]
    ):

        result = verification_node(state)

    assert len(result["security_issues"]) == 2

    assert result["security_issues"][0].confidence == (
        "confirmed"
    )

    assert result["security_issues"][1].confidence == (
        "probable"
    )

    assert "verification" in result["errors"]

    assert [
        record["outcome"]
        for record in result["verification_history"]
    ] == [
        "confirmed",
        "error"
    ]

    # Original findings remain unchanged

    assert all(
        issue.confidence == "probable"
        for issue in state["security_issues"]
    )


def test_feedback_provisional_synthesis_failure(
    tmp_path,
    monkeypatch
):

    install_fake_agents(monkeypatch)

    state = make_state(
        tmp_path,
        issues=[]
    )

    state["completed_agents"] = []

    with patch(
        "src.orchestration.nodes.synthesis_agent",
        side_effect=RuntimeError("Synthesis failure")
    ) as mock_synthesis:

        with patch(
            "src.tools.report_tools.generate_llm_response"
        ) as mock_llm:

            graph = build_feedback_workflow()

            result = graph.invoke(state)

            assert result["routing_status"] == (
                "analysis_incomplete"
            )

            assert result["iteration_count"] == 0

            assert result["review_required"] is True

            assert "synthesis" in result["errors"]

            assert len(result["security_issues"]) == 1

            assert len(
                result["verification_requests"]
            ) == 1

            assert "Mode: FALLBACK" in (
                result["final_report"]
            )

            # No repeated synthesis attempt

            mock_synthesis.assert_called_once()

            mock_llm.assert_not_called()


def test_feedback_final_synthesis_failure(
    tmp_path,
    monkeypatch
):

    source = tmp_path / "security.py"

    source.write_text(
        "def process(value):\n"
        "    return eval(value)\n",
        encoding="utf-8"
    )

    install_fake_agents(monkeypatch)

    original_synthesis = nodes.synthesis_agent

    def failing_final_synthesis(state):

        if state.get("use_llm"):

            raise RuntimeError(
                "Final synthesis failure"
            )

        return original_synthesis(state)

    monkeypatch.setattr(
        nodes,
        "synthesis_agent",
        failing_final_synthesis
    )

    state = make_state(
        tmp_path,
        issues=[]
    )

    state["completed_agents"] = []

    graph = build_feedback_workflow()

    result = graph.invoke(state)

    assert result["iteration_count"] == 1

    assert result["routing_status"] == (
        "analysis_incomplete"
    )

    assert "synthesis" in result["errors"]

    assert result["review_required"] is True

    assert result["security_issues"][0].confidence == (
        "confirmed"
    )

    assert len(
        result["verification_history"]
    ) == 1

    assert "Mode: FALLBACK" in (
        result["final_report"]
    )


def test_missing_review_directory(
    tmp_path,
    monkeypatch
):

    fake_graph = Mock()

    monkeypatch.setattr(
        workflow,
        "build_feedback_workflow",
        lambda: fake_graph
    )

    with pytest.raises(
        ReviewPreparationError,
        match="Review input preparation failed"
    ):

        run_review(
            str(tmp_path / "missing"),
            str(tmp_path),
            execution_mode="feedback"
        )

    fake_graph.invoke.assert_not_called()


def test_review_preparation_failure(
    tmp_path,
    monkeypatch
):

    fake_graph = Mock()

    monkeypatch.setattr(
        workflow,
        "build_feedback_workflow",
        lambda: fake_graph
    )

    with patch(
        "src.orchestration.workflow.prepare_review",
        side_effect=OSError("PRIVATE_TEST_DATA")
    ):

        with pytest.raises(
            ReviewPreparationError
        ) as caught:

            run_review(
                str(tmp_path),
                str(tmp_path),
                execution_mode="feedback"
            )

    assert "OSError" in str(caught.value)

    assert "PRIVATE_TEST_DATA" not in str(
        caught.value
    )

    fake_graph.invoke.assert_not_called()


def test_invalid_architecture_rules(
    tmp_path,
    monkeypatch
):

    rules_dir = tmp_path / "rules"

    rules_dir.mkdir()

    rules_file = rules_dir / "architecture.json"

    rules_file.write_text(
        "{invalid JSON",
        encoding="utf-8"
    )

    monkeypatch.setattr(
        workflow,
        "PROJECT_ROOT",
        tmp_path
    )

    fake_graph = Mock()

    monkeypatch.setattr(
        workflow,
        "build_feedback_workflow",
        lambda: fake_graph
    )

    with patch(
        "src.orchestration.workflow.prepare_review",
        return_value=make_state(tmp_path)
    ):

        with pytest.raises(
            ReviewPreparationError,
            match="Architecture rule loading failed"
        ):

            run_review(
                str(tmp_path),
                str(tmp_path),
                execution_mode="feedback"
            )

    fake_graph.invoke.assert_not_called()